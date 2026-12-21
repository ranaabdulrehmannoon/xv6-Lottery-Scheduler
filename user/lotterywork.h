#ifndef LOTTERYWORK_H
#define LOTTERYWORK_H

// close a pipe end and mark it as closed
static void
closeend(int *fd)
{
  if (*fd >= 0) {
    close(*fd);
    *fd = -1;
  }
}

// start workers and measure their cpu ticks
static int
runworkers(int n, int *tix, int duration, int *counts, int *elapsed)
{
  int ready[2] = {-1, -1};
  int gate[2] = {-1, -1};
  int pids[3], before[3], after[3];
  int made = 0, result = -1;
  int start, end, i, pid, total = 0;
  char ch;

  if (n < 1 || n > 3 || duration < 1)
    return -1;
  if (pipe(ready) < 0)
    return -1;
  if (pipe(gate) < 0) {
    close(ready[0]);
    close(ready[1]);
    return -1;
  }

  // create all workers before starting the test
  for (i = 0; i < n; i++) {
    pid = fork();
    if (pid < 0)
      goto done;
    if (pid == 0) {
      close(ready[0]);
      close(gate[1]);
      ch = 'r';
      if (tix[i] > 0 && settickets(tix[i]) < 0)
        ch = 'e';
      if (write(ready[1], &ch, 1) != 1 || ch == 'e')
        exit(1);
      close(ready[1]);
      if (read(gate[0], &ch, 1) != 0)
        exit(1);
      close(gate[0]);

      // keep the cpu busy
      volatile unsigned long x = 0;
      for (;;) {
        x++;
        (void)x; // read x so newer gcc does not flag it as set-but-unused
      }
    }
    pids[made++] = pid;
  }

  closeend(&ready[1]);
  closeend(&gate[0]);
  for (i = 0; i < n; i++) {
    if (read(ready[0], &ch, 1) != 1 || ch != 'r')
      goto done;
  }
  closeend(&ready[0]);

  // open the gate and take the starting snapshot
  closeend(&gate[1]);
  start = sampleticks(pids, n, before);
  if (start < 0 || pause(duration) < 0)
    goto done;
  end = sampleticks(pids, n, after);
  if (end < start || end - start < duration)
    goto done;

  // subtract the setup ticks from the final counts
  *elapsed = end - start;
  for (i = 0; i < n; i++) {
    counts[i] = after[i] - before[i];
    if (counts[i] < 0)
      goto done;
    total += counts[i];
  }
  if (total > 0 && total <= *elapsed)
    result = 0;

done:
  // stop and collect every child even on failure
  for (i = 0; i < made; i++)
    kill(pids[i]);
  closeend(&ready[0]);
  closeend(&ready[1]);
  closeend(&gate[0]);
  closeend(&gate[1]);
  for (i = 0; i < made; i++)
    wait(0);
  return result;
}

#endif
