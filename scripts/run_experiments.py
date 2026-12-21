#!/usr/bin/env python3
"""boot xv6 and save a real console log for analysis"""
import argparse
from pathlib import Path
import subprocess
import sys
import pexpect


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--quick', action='store_true', help='short smoke test only')
    parser.add_argument('--skip-usertests', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    folder = root / ('results/quick' if args.quick else 'results')
    folder.mkdir(parents=True, exist_ok=True)
    log = folder / 'session.log'
    subprocess.run(['make', 'clean'], cwd=root, check=True)
    with log.open('w') as f:
        child = pexpect.spawn('make', ['qemu', 'CPUS=1'], cwd=str(root),
                              encoding='utf-8', codec_errors='replace', timeout=7200)
        child.logfile_read = f
        try:
            child.expect_exact('init: starting sh')
            child.expect_exact('$ ')
            child.sendline('lotterytest 20' if args.quick else 'lotterytest 100')
            child.expect_exact(['CORE CALLS AND WORKER CHECKS PASSED', 'CORE CHECKS FAILED'])
            if child.after != 'CORE CALLS AND WORKER CHECKS PASSED':
                raise RuntimeError('core tests failed')
            child.expect_exact('$ ')
            if not args.skip_usertests and not args.quick:
                child.sendline('usertests')
                child.expect_exact('ALL TESTS PASSED')
                child.expect_exact('$ ')
            if args.quick:
                commands = ['lotterybench lottery 20 2 unequal', 'lotterybench rr 20 2 unequal']
            else:
                commands = ['lotterybench all']
            for command in commands:
                print('running:', command, flush=True)
                child.sendline(command)
                child.expect_exact(['BENCH DONE', 'BENCH FAILED'])
                if child.after != 'BENCH DONE':
                    raise RuntimeError('benchmark failed')
                child.expect_exact('$ ')
        finally:
            if child.isalive():
                child.sendcontrol('a')
                child.send('x')
                try:
                    child.expect(pexpect.EOF, timeout=10)
                except pexpect.TIMEOUT:
                    child.close(force=True)
    command = [sys.executable, str(root / 'scripts/analyze.py'), str(log), '--out', str(folder)]
    if not args.quick:
        command.append('--require-full')
    subprocess.run(command, cwd=root, check=True)


if __name__ == '__main__':
    main()
