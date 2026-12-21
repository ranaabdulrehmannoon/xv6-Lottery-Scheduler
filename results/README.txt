These results come from real QEMU runs of this source tree
(make qemu CPUS=1, one boot, no other programs running).
session.log   full console log (lotterytest, usertests, lotterybench all)
results.csv   raw ticks and share of every worker in every run (70 runs, 200 records)
summary.csv   mean, standard deviation, range and error for every case
plots/        the five graphs used in the report
quick/        a short smoke test only, not used as a result
