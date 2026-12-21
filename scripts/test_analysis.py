#!/usr/bin/env python3
"""check the analysis math using artificial data, not xv6 measurements"""
from pathlib import Path
from tempfile import TemporaryDirectory
from math import isclose
from analyze import read_runs, calculate, check_full


def main():
    with TemporaryDirectory() as folder:
        log = Path(folder) / 'test.log'
        lines = []
        for run, first in enumerate([19, 14, 20, 15, 17], 1):
            counts = [first, 100 - first - 50, 50]
            for i, tickets in enumerate([10, 20, 30]):
                lines.append(f'BENCH,lottery,100,unequal,{run},{i+1},{tickets},{counts[i]},100')
        log.write_text('\n'.join(lines) + '\n')
        runs = read_runs(log)
        raw, summary = calculate(runs)
        assert len(raw) == 15
        assert isclose(summary[0]['mean_share'], 17)
        assert isclose(summary[0]['spread'], 6)
        assert isclose(summary[0]['std_dev'], (26 / 4) ** 0.5)
        assert isclose(summary[0]['ideal'], 100 / 6)
        try:
            check_full(runs)
        except ValueError:
            pass
        else:
            raise AssertionError('incomplete experiment was accepted')
        log.write_text('\n'.join(lines + [lines[0]]) + '\n')
        try:
            calculate(read_runs(log))
        except ValueError:
            pass
        else:
            raise AssertionError('duplicate row was accepted')
    print('analysis checks passed (artificial input only)')


if __name__ == '__main__':
    main()
