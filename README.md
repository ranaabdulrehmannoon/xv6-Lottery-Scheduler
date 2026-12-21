# Lottery Scheduler in xv6-riscv

![Architecture](https://img.shields.io/badge/Architecture-RISC--V%2064--bit-blue)
![Language](https://img.shields.io/badge/Language-C%20%7C%20Python-brightgreen)
![Base OS](https://img.shields.io/badge/Base%20OS-MIT%20xv6--riscv-orange)
![License](https://img.shields.io/badge/License-MIT-lightgrey)

A proportional-share **Lottery Scheduler** implemented in **MIT's xv6-riscv** operating system, complete with runtime policy switching against xv6's original Round-Robin scheduler, timer-interrupt CPU tick accounting, synchronized user-space benchmarking, and an automated Python evaluation and plotting pipeline.

---

## Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [System Calls](#system-calls)
- [Architecture & Modified Files](#architecture--modified-files)
- [Getting Started](#getting-started)
  - [Prerequisites](#prerequisites)
  - [Building & Running](#building--running)
- [Running Tests & Benchmarks](#running-tests--benchmarks)
  - [Inside xv6](#inside-xv6)
  - [Automated Host Workflow](#automated-host-workflow)
  - [Manual Log Capture & Analysis](#manual-log-capture--analysis)
- [Experimental Results](#experimental-results)
- [Project Structure](#project-structure)
- [Acknowledgments & License](#acknowledgments--license)

---

## Overview

In the default xv6-riscv kernel, processes are scheduled using a simple Round-Robin (RR) policy that gives every runnable process an equal share of CPU time regardless of priority. This project replaces the default policy with a **Lottery Scheduler**—a probabilistic, proportional-share scheduling algorithm where each process holds a number of tickets (`1` to `100`, default `10`) and receives CPU time proportional to its share of the total tickets among runnable processes.

To enable rigorous, apples-to-apples comparison without rebooting the kernel, the implementation retains the original Round-Robin scheduler and exposes a system call to switch scheduling policies at runtime.

---

## Key Features

- **Proportional-Share Lottery Scheduling:** Uses a lock-protected `xorshift32` PRNG (`krand()`) in `kernel/proc.c` to draw a winning ticket across all `RUNNABLE` processes.
- **Ticket Management & Inheritance:**
  - Configurable ticket bounds: `MIN_TICKETS = 1`, `MAX_TICKETS = 100`, `DEFAULT_TICKETS = 10`.
  - Child processes automatically inherit their parent's ticket count on `fork()`.
  - Invalid ticket assignments are rejected while preserving the existing ticket count.
- **Runtime Scheduler Switching:** Dynamically switch between **Lottery (`1`)** and **Round-Robin (`0`)** policies via `setscheduler(mode)`.
- **Accurate Timer-Tick Accounting:** Tracks per-process CPU execution ticks (`p->runticks`) on timer interrupts in `kernel/trap.c`.
- **Synchronized Benchmarking Harness:**
  - Pipe-based ready/gate barriers (`user/lotterywork.h`) ensure all worker processes finish setting tickets before measurement begins.
  - Atomic single-CPU tick snapshots (`sampleticks()`) subtract setup overhead for clean measurements.
- **Automated Evaluation Pipeline:** Python scripts (`scripts/run_experiments.py` and `scripts/analyze.py`) automate QEMU execution, validate `lotterytest` and `usertests`, execute a 70-run benchmark matrix, compute summary statistics, and generate publication-ready plots.

---

## System Calls

| Syscall | Number | Signature | Description |
| :--- | :---: | :--- | :--- |
| `settickets` | `23` | `int settickets(int n)` | Sets the calling process's ticket count (`1 <= n <= 100`). Returns `0` on success, `-1` on invalid input (leaving tickets unchanged). |
| `getticks` | `24` | `int getticks(int pid)` | Returns the accumulated CPU timer ticks (`runticks`) for the process with the given `pid`, or `-1` if not found. |
| `setscheduler` | `25` | `int setscheduler(int mode)` | Sets the system-wide scheduler (`0` = Round-Robin, `1` = Lottery) and returns the previous mode, or `-1` on invalid input. |
| `sampleticks` | `26` | `int sampleticks(int *pids, int n, int *counts)` | Atomically samples the current `runticks` of up to 3 worker processes on a single CPU and returns the current kernel `ticks`. |

---

## Architecture & Modified Files

### Kernel Space
| File | Changes |
| :--- | :--- |
| `kernel/param.h` | Defined `DEFAULT_TICKETS` (`10`), `MIN_TICKETS` (`1`), and `MAX_TICKETS` (`100`). |
| `kernel/proc.h` | Added `tickets` and `runticks` fields to `struct proc`. |
| `kernel/proc.c` | Implemented `xorshift32` PRNG (`krand()`), `setscheduler()`, `getticks()`, ticket initialization/inheritance in `allocproc()`/`kfork()`, shared `runproc()` helper, and dual-mode `scheduler()`. |
| `kernel/trap.c` | Incremented `p->runticks` for the currently `RUNNING` process on timer interrupts. |
| `kernel/syscall.h` / `kernel/syscall.c` | Registered `SYS_settickets`, `SYS_getticks`, `SYS_setscheduler`, and `SYS_sampleticks`. |
| `kernel/sysproc.c` / `kernel/defs.h` | Implemented syscall handlers (`sys_settickets`, `sys_getticks`, `sys_setscheduler`, `sys_sampleticks`) and kernel prototypes. |

### User Space
| File | Changes |
| :--- | :--- |
| `user/user.h` / `user/usys.pl` | Declared user-space prototypes and syscall stubs for the 4 new system calls. |
| `user/lotterywork.h` | Shared worker harness implementing pipe-gated synchronization and start/end `sampleticks` deltas. |
| `user/lotterytest.c` | Core functional test suite verifying unequal shares, equal shares, syscall validation, and ticket inheritance. |
| `user/lotterybench.c` | Configurable benchmark runner outputting structured CSV rows (`BENCH,...`) for single workloads or the full 70-run matrix. |
| `Makefile` | Added `_lotterytest` and `_lotterybench` to `UPROGS`. |

### Automation & Analysis
| File | Purpose |
| :--- | :--- |
| `scripts/run_experiments.py` | Automates building, booting QEMU (`CPUS=1`), running `lotterytest`, `usertests`, and `lotterybench`, and invoking analysis. |
| `scripts/analyze.py` | Parses console logs, validates completeness/integrity, computes statistics, writes `results.csv` & `summary.csv`, and generates plots. |
| `scripts/test_analysis.py` | Unit self-test verifying statistical calculations and duplicate/incomplete log rejection. |

---

## Getting Started

### Prerequisites

- **Linux (Ubuntu recommended)** or WSL2
- **RISC-V 64-bit GNU Toolchain** (`gcc-riscv64-linux-gnu`)
- **QEMU for RISC-V** (`qemu-system-riscv`, version >= 7.2)
- **Python 3** with `pexpect` and `matplotlib` *(optional, for automated experiments and plotting)*

```bash
# Ubuntu / Debian
sudo apt update
sudo apt install -y build-essential gcc-riscv64-linux-gnu qemu-system-riscv python3-pexpect python3-matplotlib
```

### Building & Running

Always run experiments with `CPUS=1` so single-CPU scheduling behavior and tick snapshots remain deterministic and reproducible:

```bash
make clean
make qemu CPUS=1
```

> **Tip:** Press `Ctrl-A` then `X` to exit QEMU.

---

## Running Tests & Benchmarks

### Inside xv6

Once booted into the xv6 shell (`$`), you can run individual tests or the full benchmark plan:

```bash
# Core verification suite (unequal, equal, syscall validation, inheritance)
lotterytest 100

# Standard xv6 regression suite
usertests

# Individual benchmark workloads:
# usage: lotterybench <lottery|rr> <ticks> <repeats> <unequal|equal|inherit>
lotterybench lottery 100 5 unequal
lotterybench lottery 600 5 equal
lotterybench rr 100 5 unequal
lotterybench lottery 300 5 inherit

# Full 70-run experiment matrix (60 equal/unequal + 10 inheritance runs)
lotterybench all
```

### Automated Host Workflow

Run the end-to-end build, QEMU test suite, 70-run benchmark, and plot generation from the host machine:

```bash
# Fast smoke test (saved to results/quick/)
python3 scripts/run_experiments.py --quick

# Full 70-run benchmark + lotterytest + usertests (saved to results/)
python3 scripts/run_experiments.py

# Optional: run analysis math unit tests
python3 scripts/test_analysis.py
```

### Manual Log Capture & Analysis

If you prefer to drive QEMU manually and analyze the captured session log afterward:

```bash
script -q -c 'make qemu CPUS=1' results/session.log
# Inside xv6: run `lotterytest 100`, `usertests`, and `lotterybench all`, then exit QEMU (Ctrl-A, X)
python3 scripts/analyze.py results/session.log --require-full
```

---

## Experimental Results

The full benchmark suite evaluates **Lottery** vs. **Round-Robin** across **70 single-CPU QEMU runs** (5 repetitions per configuration):

- **Unequal tickets:** 3 CPU-bound workers with `10`, `20`, `30` tickets (ideal lottery shares: `16.67%`, `33.33%`, `50.00%`) at `100`, `300`, and `600` ticks.
- **Equal tickets:** 3 CPU-bound workers with `10`, `10`, `10` tickets (ideal share: `33.33%` each) at `100`, `300`, and `600` ticks.
- **Ticket inheritance:** 2 workers where Process 1 inherits `30` tickets from its parent and Process 2 sets `10` tickets (ideal lottery shares: `75.00%`, `25.00%`) at `300` ticks.

### Summary of Measured CPU Shares (Mean ± Std Dev across 5 Runs)

| Workload | Duration (ticks) | Process (Tickets) | Ticket Ideal | Lottery Mean ± SD | Round-Robin Mean ± SD |
| :--- | :---: | :--- | :---: | :---: | :---: |
| **Unequal** | 100 | P1 (10) / P2 (20) / P3 (30) | 16.67% / 33.33% / 50.00% | 16.91 ± 2.55% / 36.04 ± 5.14% / 47.06 ± 4.10% | 33.33 ± 0.00% each |
| **Unequal** | 300 | P1 (10) / P2 (20) / P3 (30) | 16.67% / 33.33% / 50.00% | 16.23 ± 1.29% / 33.20 ± 4.32% / 50.56 ± 4.71% | 33.33 ± 0.00% each |
| **Unequal** | 600 | P1 (10) / P2 (20) / P3 (30) | 16.67% / 33.33% / 50.00% | 16.27 ± 1.96% / 32.75 ± 1.27% / 50.98 ± 2.15% | 33.33 ± 0.00% each |
| **Equal** | 600 | P1 (10) / P2 (10) / P3 (10) | 33.33% / 33.33% / 33.33% | 33.87 ± 1.69% / 32.65 ± 1.32% / 33.48 ± 1.22% | 33.33 ± 0.00% each |
| **Inherit** | 300 | P1 (30) / P2 (10) | 75.00% / 25.00% | 76.07 ± 2.51% / 23.93 ± 2.51% | 50.00 ± 0.00% each |

### Key Takeaways

1. **Proportional Allocation:** Under Lottery scheduling, CPU shares closely track each process's ticket ratio (`1:2:3` for unequal, `1:1:1` for equal, and `3:1` for inherited tickets), whereas Round-Robin ignores ticket weights and enforces an equal split.
2. **Convergence with Duration:** As run duration increases from `100` to `600` ticks, both the mean absolute error (MAE) and sample standard deviation of the probabilistic Lottery scheduler decrease markedly, approaching the theoretical ideal.

### Plots

| Unequal Tickets (`10 : 20 : 30`) | Equal Tickets (`10 : 10 : 10`) |
| :---: | :---: |
| ![Unequal Shares](results/plots/shares_unequal.png) | ![Equal Shares](results/plots/shares_equal.png) |

| Ticket Inheritance (`30 : 10`) | Error vs. Duration |
| :---: | :---: |
| ![Inheritance Shares](results/plots/shares_inherit.png) | ![Error vs Duration](results/plots/error_vs_duration.png) |

<p align="center">
  <img src="results/plots/spread_vs_duration.png" alt="Standard Deviation vs Duration" width="70%">
</p>

Full raw data and summary tables are available in [`results/results.csv`](results/results.csv) and [`results/summary.csv`](results/summary.csv).

---

## Project Structure

```text
xv6-riscv/
├── kernel/                 # xv6 kernel sources (modified scheduler, trap accounting, syscalls)
├── user/                   # xv6 user programs (including lotterytest.c, lotterybench.c, lotterywork.h)
├── mkfs/                   # xv6 filesystem image builder
├── scripts/
│   ├── run_experiments.py  # Automated QEMU benchmark runner
│   ├── analyze.py          # Log parser, statistics calculator, and matplotlib plotter
│   └── test_analysis.py    # Unit tests for analysis metrics and validation
├── results/
│   ├── session.log         # Captured QEMU console output from the full 70-run benchmark
│   ├── results.csv         # Per-run raw worker tick counts and shares (200 records)
│   ├── summary.csv         # Aggregated statistics per scheduler, duration, and configuration
│   └── plots/              # Generated comparison charts
├── Makefile                # Build system for kernel, user binaries, and fs.img
├── README.md               # Project documentation
├── README                  # Original MIT xv6-riscv README
└── LICENSE                 # MIT License
```

---

## Acknowledgments & License

This project is built on top of **[MIT's xv6-riscv](https://github.com/mit-pdos/xv6-riscv)** teaching operating system. See the original [`README`](README) and [`LICENSE`](LICENSE) for upstream xv6 attributions and MIT license terms.
