Lottery Scheduler in xv6-riscv

This is an xv6-riscv source tree extended with a proportional-share lottery scheduler.
Lottery is the default scheduler. Round robin is the original xv6 policy.
The ticket range (1 to 100), default (10), inheritance, and xorshift32
random number generator are supported. getticks(pid) returns timer ticks.


Build and run on Ubuntu with the RISC-V GNU toolchain and QEMU >= 7.2:
  cd xv6-riscv
  make clean
  make qemu CPUS=1

Inside xv6:
  lotterytest 100                       original core tests, improved accounting
  lotterybench lottery 100 5 unequal    short lottery experiment
  lotterybench lottery 600 5 equal      long equal-ticket experiment
  lotterybench rr 100 5 unequal         short round robin experiment
  lotterybench lottery 300 5 inherit    inheritance experiment
  lotterybench all                      full 70-run experiment plan
  usertests                             normal xv6 regression check
  Exit QEMU with Ctrl-A then X.

The full plan runs 60 equal/unequal tests (2 schedulers, 3 durations,
2 ticket configurations, 5 repetitions), plus 10 inheritance tests at
300 ticks (5 for each scheduler). All experiments use one CPU, no other
background commands, and the same worker code. Do not reboot between runs.
The benchmark restores the previous scheduler at the end. All modes are
system-wide and intended for this single-CPU teaching experiment.

Automated host workflow (not inside xv6):
  sudo apt install python3-pexpect python3-matplotlib
  python3 scripts/run_experiments.py --quick
  python3 scripts/run_experiments.py
  python3 scripts/test_analysis.py     # optional math self-test (artificial input)
The quick run is a smoke test only. The full run saves the console log,
checks the original tests, runs usertests, runs all 70 measurements, then
creates results.csv, summary.csv and plots in results/. The QEMU run may take
substantial time because each repetition is measured in real clock ticks.
Use --skip-usertests only if you run and record the regression check separately.

Manual log capture if preferred:
  script -q -c 'make qemu CPUS=1' results/session.log
  (inside xv6) lotterytest 100
  (inside xv6) usertests
  (inside xv6) lotterybench all
  (exit QEMU using Ctrl-A then X)
  python3 scripts/analyze.py results/session.log --require-full
Use a fresh log for each full run; duplicate run numbers are rejected.

Output row: BENCH,scheduler,duration,configuration,run,process,tickets,cpu_ticks,elapsed_ticks
CPU share is a worker's ticks divided by total worker ticks. The actual elapsed
interval is recorded separately. The parent can wake on timer interrupts,
so not every elapsed tick must belong to a worker. Start/end snapshots are
consistent on one CPU, and subtract setup ticks. The gate releases workers
after all have set their tickets. A few gate/measurement ticks can still occur.

Statistics: per-worker mean share, sample standard deviation, range,
error of mean, mean absolute error, and error from the weighted ideal.
The policy ideal is ticket-proportional for lottery and equal for round robin.
The plots include both schedulers, ticket ideals and standard-deviation bars.

