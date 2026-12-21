#include "kernel/types.h"
#include "kernel/stat.h"
#include "user/user.h"
#include "user/lotterywork.h"

// run one core test and print the measured shares
static int
run(int n, int *tix, int inherited, int duration)
{
  int ticks[3], elapsed, total = 0;
  int i, tickets, share;

  if (runworkers(n, tix, duration, ticks, &elapsed) < 0) {
    printf("worker test failed\n");
    return -1;
  }
  for (i = 0; i < n; i++)
    total += ticks[i];
  for (i = 0; i < n; i++) {
    tickets = tix[i] == 0 ? inherited : tix[i];
    share = 10000 * ticks[i] / total;
    printf("  process %d tickets %d ticks %d share %d.%d%d percent\n", i + 1,
           tickets, ticks[i], share / 100, (share / 10) % 10, share % 10);
  }
  printf("  elapsed %d ticks, worker total %d\n", elapsed, total);
  return 0;
}

static int
check(char *name, int got, int expected)
{
  printf("%s returned %d expected %d\n", name, got, expected);
  return got != expected;
}

int
main(int argc, char *argv[])
{
  int duration = 300, failed = 0;
  if (argc > 1)
    duration = atoi(argv[1]);
  if (argc > 2 || duration < 1 || duration > 10000) {
    printf("usage: lotterytest [ticks from 1 to 10000]\n");
    exit(1);
  }
  int old = setscheduler(1);
  if (old < 0)
    exit(1);

  printf("test 1: unequal tickets, ideal 16.67 33.33 50\n");
  int t1[3] = {10, 20, 30};
  failed |= run(3, t1, 10, duration) < 0;

  printf("test 2: equal tickets, ideal 33.33 each\n");
  int t2[3] = {10, 10, 10};
  failed |= run(3, t2, 10, duration) < 0;

  printf("test 3: system call checks\n");
  failed |= check("settickets(0)", settickets(0), -1);
  failed |= check("settickets(-5)", settickets(-5), -1);
  failed |= check("settickets(101)", settickets(101), -1);
  failed |= check("settickets(1)", settickets(1), 0);
  failed |= check("settickets(100)", settickets(100), 0);
  failed |= check("getticks(-1)", getticks(-1), -1);
  failed |= check("setscheduler(2)", setscheduler(2), -1);
  failed |= check("setscheduler(0)", setscheduler(0), 1);
  failed |= check("setscheduler(1)", setscheduler(1), 0);
  int pid = getpid(), count;
  failed |=
    check("sampleticks invalid length", sampleticks(&pid, 0, &count), -1);
  int badpid = -1;
  failed |=
    check("sampleticks invalid pid", sampleticks(&badpid, 1, &count), -1);

  printf("test 4: inheritance, ideal 75 25\n");
  failed |= check("settickets(30)", settickets(30), 0);
  // a rejected value must leave the parent's tickets unchanged
  failed |= check("settickets(101)", settickets(101), -1);
  int t4[2] = {0, 10};
  failed |= run(2, t4, 30, duration) < 0;
  setscheduler(old);
  if (failed)
    printf("CORE CHECKS FAILED\n");
  else
    printf("CORE CALLS AND WORKER CHECKS PASSED\n");
  exit(failed != 0);
}
