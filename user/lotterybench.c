#include "kernel/types.h"
#include "kernel/stat.h"
#include "user/user.h"
#include "user/lotterywork.h"

// repeat one workload with one scheduling policy
static int
experiment(int mode, int duration, int repeats, char *config)
{
  int tix[3] = {10, 20, 30};
  int n = 3, counts[3], elapsed, run, i, tickets;
  char *name = mode == 1 ? "lottery" : "rr";

  if (strcmp(config, "equal") == 0) {
    tix[1] = 10;
    tix[2] = 10;
  } else if (strcmp(config, "inherit") == 0) {
    n = 2;
    tix[0] = 0;
    tix[1] = 10;
  } else if (strcmp(config, "unequal") != 0) {
    return -1;
  }

  if (setscheduler(mode) < 0 || settickets(n == 2 ? 30 : 10) < 0)
    return -1;

  for (run = 1; run <= repeats; run++) {
    if (runworkers(n, tix, duration, counts, &elapsed) < 0) {
      printf("benchmark failed: %s %s run %d\n", name, config, run);
      return -1;
    }
    // print raw data for the host analysis script
    for (i = 0; i < n; i++) {
      tickets = tix[i] == 0 ? 30 : tix[i];
      printf("BENCH,%s,%d,%s,%d,%d,%d,%d,%d\n", name, duration, config, run,
             i + 1, tickets, counts[i], elapsed);
    }
  }
  return 0;
}

// run all required comparisons without rebooting
static int
all(void)
{
  int times[3] = {100, 300, 600};
  int mode, i;
  for (mode = 1; mode >= 0; mode--) {
    for (i = 0; i < 3; i++) {
      if (experiment(mode, times[i], 5, "unequal") < 0)
        return -1;
      if (experiment(mode, times[i], 5, "equal") < 0)
        return -1;
    }
    if (experiment(mode, 300, 5, "inherit") < 0)
      return -1;
  }
  return 0;
}

int
main(int argc, char *argv[])
{
  int mode, duration, repeats, result;
  int old = setscheduler(1);
  if (old < 0)
    exit(1);

  if (argc == 2 && strcmp(argv[1], "all") == 0) {
    result = all();
  } else if (argc == 5) {
    if (strcmp(argv[1], "lottery") == 0)
      mode = 1;
    else if (strcmp(argv[1], "rr") == 0)
      mode = 0;
    else
      mode = -1;
    duration = atoi(argv[2]);
    repeats = atoi(argv[3]);
    if (mode < 0 || duration < 1 || duration > 10000 || repeats < 1 ||
        repeats > 100)
      result = -1;
    else
      result = experiment(mode, duration, repeats, argv[4]);
  } else {
    result = -1;
  }
  setscheduler(old);
  if (result < 0) {
    printf("usage: lotterybench all\n");
    printf("or: lotterybench lottery|rr ticks repeats unequal|equal|inherit\n");
    printf("BENCH FAILED\n");
    exit(1);
  }
  printf("BENCH DONE\n");
  exit(0);
}
