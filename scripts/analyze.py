#!/usr/bin/env python3
"""read xv6 serial output, calculate statistics and create plots"""
import argparse
import csv
from collections import defaultdict
from pathlib import Path
from statistics import mean, stdev

FIELDS = ['scheduler', 'duration', 'configuration', 'run', 'process',
          'tickets', 'cpu_ticks', 'elapsed_ticks']
TICKETS = {'unequal': [10, 20, 30], 'equal': [10, 10, 10],
           'inherit': [30, 10]}


def read_runs(log):
    # group the worker records by experiment and repetition
    runs = defaultdict(list)
    for line in log.read_text(errors='replace').splitlines():
        if not line.startswith('BENCH,'):
            continue
        values = line.split(',')[1:]
        if len(values) != len(FIELDS):
            raise ValueError('malformed benchmark row: ' + line)
        mode, duration, config, run, process, tickets, ticks, elapsed = values
        duration, run, process, tickets, ticks, elapsed = map(
            int, [duration, run, process, tickets, ticks, elapsed])
        if mode not in ('lottery', 'rr') or config not in TICKETS:
            raise ValueError('unknown scheduler or configuration')
        if duration < 1 or run < 1 or ticks < 0 or elapsed < duration:
            raise ValueError('invalid timing or run number: ' + line)
        key = (mode, duration, config, run)
        runs[key].append((process, tickets, ticks, elapsed))
    if not runs:
        raise ValueError('no benchmark rows found')
    return runs


def calculate(runs):
    raw = []
    groups = defaultdict(list)
    for (mode, duration, config, run), workers in sorted(runs.items()):
        workers.sort()
        expected = TICKETS[config]
        if [w[0] for w in workers] != list(range(1, len(expected) + 1)):
            raise ValueError(f'incomplete or duplicate workers: {mode} {duration} {config} run {run}')
        if [w[1] for w in workers] != expected:
            raise ValueError('incorrect worker ticket values')
        total = sum(w[2] for w in workers)
        elapsed = workers[0][3]
        if total <= 0 or total > elapsed or any(w[3] != elapsed for w in workers):
            raise ValueError('inconsistent worker counts or elapsed time')
        for process, tickets, ticks, elapsed in workers:
            weighted = 100 * tickets / sum(expected)
            ideal = weighted if mode == 'lottery' else 100 / len(expected)
            share = 100 * ticks / total
            row = dict(zip(FIELDS, (mode, duration, config, run, process,
                                    tickets, ticks, elapsed)))
            row.update(worker_total=total, share=share, ideal=ideal,
                       ticket_ideal=weighted, error=abs(share - ideal),
                       ticket_error=abs(share - weighted))
            raw.append(row)
            groups[(mode, duration, config, process)].append(row)

    summary = []
    for (mode, duration, config, process), rows in sorted(groups.items()):
        shares = [r['share'] for r in rows]
        ideal = rows[0]['ideal']
        avg = mean(shares)
        summary.append(dict(scheduler=mode, duration=duration,
                            configuration=config, process=process,
                            tickets=rows[0]['tickets'], repetitions=len(rows),
                            ideal=ideal, ticket_ideal=rows[0]['ticket_ideal'],
                            mean_share=avg,
                            std_dev=stdev(shares) if len(shares) > 1 else None,
                            spread=max(shares) - min(shares),
                            error_of_mean=abs(avg - ideal),
                            mean_abs_error=mean(r['error'] for r in rows),
                            weighted_mae=mean(r['ticket_error'] for r in rows),
                            mean_elapsed=mean(r['elapsed_ticks'] for r in rows),
                            mean_worker_ticks=mean(r['worker_total'] for r in rows)))
    return raw, summary


def save_csv(path, rows):
    # keep full precision in the calculations and six decimals in the files
    with path.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: round(v, 6) if isinstance(v, float) else v
                             for k, v in row.items()})


def check_full(runs):
    expected = set()
    for mode in ('lottery', 'rr'):
        for duration in (100, 300, 600):
            for config in ('unequal', 'equal'):
                for run in range(1, 6):
                    expected.add((mode, duration, config, run))
        for run in range(1, 6):
            expected.add((mode, 300, 'inherit', run))
    missing = expected - set(runs)
    if missing:
        raise ValueError(f'{len(missing)} required runs missing; first missing: {sorted(missing)[0]}')


def make_plots(summary, out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    plotdir = out / 'plots'
    plotdir.mkdir(exist_ok=True)
    # compare the mean shares with ideal shares for each workload
    for config in TICKETS:
        available = [r for r in summary if r['configuration'] == config]
        if not available:
            continue
        durations = sorted({r['duration'] for r in available})
        fig, axes = plt.subplots(len(durations), 1, figsize=(8, 3.5 * len(durations)), squeeze=False)
        for duration, axisrow in zip(durations, axes):
            ax = axisrow[0]
            x = list(range(len(TICKETS[config])))
            for mode, offset in [('lottery', -0.2), ('rr', 0.2)]:
                rows = [r for r in available if r['duration'] == duration and r['scheduler'] == mode]
                rows.sort(key=lambda r: r['process'])
                if not rows:
                    continue
                ax.bar([i + offset for i in x], [r['mean_share'] for r in rows],
                       width=0.36, label=mode, yerr=[r['std_dev'] or 0 for r in rows], capsize=3)
            ax.scatter(x, [100*t/sum(TICKETS[config]) for t in TICKETS[config]],
                       marker='D', label='ticket ideal', zorder=4)
            ax.axhline(100 / len(x), linestyle='--', linewidth=1, label='equal share ideal')
            ax.set_xticks(x, [f'p{i+1} ({t} tickets)' for i, t in enumerate(TICKETS[config])])
            ax.set_ylabel('cpu share (%)')
            ax.set_ylim(bottom=0)
            ax.set_title(f'{config}: {duration} requested ticks')
            ax.legend(fontsize=8, ncol=2)
        fig.tight_layout()
        fig.savefig(plotdir / f'shares_{config}.png', dpi=180)
        plt.close(fig)

    # show how accuracy and variation change with run length
    for metric, ylabel, filename in [('mean_abs_error', 'mean absolute error (pp)', 'error_vs_duration.png'),
                                     ('std_dev', 'mean sample standard deviation (pp)', 'spread_vs_duration.png')]:
        fig, ax = plt.subplots(figsize=(8, 4.5))
        for mode in ('lottery', 'rr'):
            for config in ('unequal', 'equal'):
                rows = [r for r in summary if r['scheduler'] == mode and r['configuration'] == config]
                durations = sorted({r['duration'] for r in rows})
                x, y = [], []
                for duration in durations:
                    values = [r[metric] for r in rows if r['duration'] == duration and r[metric] is not None]
                    if values:
                        x.append(duration)
                        y.append(mean(values))
                if x:
                    ax.plot(x, y, marker='o', label=f'{mode} {config}')
        ax.set_xlabel('requested duration (ticks)')
        ax.set_ylabel(ylabel)
        ax.set_ylim(bottom=0)
        if ax.lines:
            ax.legend()
        ax.grid(alpha=0.2)
        fig.tight_layout()
        fig.savefig(plotdir / filename, dpi=180)
        plt.close(fig)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('log', type=Path)
    parser.add_argument('--out', type=Path, default=Path('results'))
    parser.add_argument('--require-full', action='store_true')
    args = parser.parse_args()
    try:
        runs = read_runs(args.log)
        if args.require_full:
            check_full(runs)
        raw, summary = calculate(runs)
        args.out.mkdir(parents=True, exist_ok=True)
        save_csv(args.out / 'results.csv', raw)
        save_csv(args.out / 'summary.csv', summary)
        make_plots(summary, args.out)
    except (ValueError, OSError) as e:
        parser.exit(1, f'error: {e}\n')
    print(f'processed {len(runs)} runs and {len(raw)} worker records')
    print('scheduler duration config process n ideal mean sd range mae weighted_mae')
    for r in summary:
        sd = 'n/a' if r['std_dev'] is None else f"{r['std_dev']:.2f}"
        print(f"{r['scheduler']:7} {r['duration']:4} {r['configuration']:7} "
              f"p{r['process']} {r['repetitions']:2} {r['ideal']:6.2f} "
              f"{r['mean_share']:6.2f} {sd:>6} {r['spread']:6.2f} "
              f"{r['mean_abs_error']:6.2f} {r['weighted_mae']:6.2f}")
        if r['repetitions'] < 5:
            print('  warning: fewer than five repetitions')


if __name__ == '__main__':
    main()
