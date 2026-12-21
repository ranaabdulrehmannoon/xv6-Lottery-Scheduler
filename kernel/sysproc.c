#include "types.h"
#include "riscv.h"
#include "defs.h"
#include "param.h"
#include "memlayout.h"
#include "spinlock.h"
#include "proc.h"
#include "vm.h"

uint64
sys_exit(void)
{
  int n;
  argint(0, &n);
  kexit(n);
  return 0; // not reached
}

uint64
sys_getpid(void)
{
  return myproc()->pid;
}

uint64
sys_fork(void)
{
  return kfork();
}

uint64
sys_wait(void)
{
  uint64 p;
  argaddr(0, &p);
  return kwait(p);
}

uint64
sys_sbrk(void)
{
  uint64 addr;
  int t;
  int n;

  argint(0, &n);
  argint(1, &t);
  addr = myproc()->sz;

  if (t == SBRK_EAGER || n < 0) {
    if (growproc(n) < 0) {
      return -1;
    }
  } else {
    // Lazily allocate memory for this process: increase its memory
    // size but don't allocate memory. If the processes uses the
    // memory, vmfault() will allocate it.
    if (addr + n < addr)
      return -1;
    if (addr + n > TRAPFRAME)
      return -1;
    myproc()->sz += n;
  }
  return addr;
}

uint64
sys_pause(void)
{
  int n;
  uint ticks0;

  argint(0, &n);
  if (n < 0)
    n = 0;
  acquire(&tickslock);
  ticks0 = ticks;
  while (ticks - ticks0 < n) {
    if (killed(myproc())) {
      release(&tickslock);
      return -1;
    }
    sleep_prepare(&ticks);
    release(&tickslock);
    sleep();
    acquire(&tickslock);
  }
  release(&tickslock);
  return 0;
}

uint64
sys_kill(void)
{
  int pid;

  argint(0, &pid);
  return kkill(pid);
}

// return how many clock tick interrupts have occurred
// since start.
uint64
sys_uptime(void)
{
  uint xticks;

  acquire(&tickslock);
  xticks = ticks;
  release(&tickslock);
  return xticks;
}

// set the tickets of the calling process and  returns 0 on success and -1 othertwise
uint64
sys_settickets(void)
{
  int n;

  // read the first argument and save it in interger n
  argint(0, &n);

  // reject values outside the range and keep the old value
  if (n < MIN_TICKETS || n > MAX_TICKETS)
    return -1;

  struct proc *p = myproc();
  acquire(&p->lock);
  p->tickets = n;
  release(&p->lock);
  return 0;
}

// read the runticks of a process by pid
uint64
sys_getticks(void)
{
  int pid;

  argint(0, &pid);
  return getticks(pid);
}

// change the scheduler and return the old mode
uint64
sys_setscheduler(void)
{
  int mode;
  argint(0, &mode);
  return setscheduler(mode);
}

// read worker counters at one point in time on one cpu
uint64
sys_sampleticks(void)
{
  uint64 pidaddr, countaddr;
  int n, i, now;
  int pids[3], counts[3];
  struct proc *p = myproc();

  argaddr(0, &pidaddr);
  argint(1, &n);
  argaddr(2, &countaddr);
  if(n < 1 || n > 3)
    return -1;
  if(copyin(p->pagetable, p->sz, (char *)pids, pidaddr,
            n * sizeof(int)) < 0)
    return -1;

  // prevent a timer interrupt between the readings
  push_off();
  acquire(&tickslock);
  now = ticks;
  release(&tickslock);
  for(i = 0; i < n; i++){
    counts[i] = getticks(pids[i]);
    if(counts[i] < 0){
      pop_off();
      return -1;
    }
  }
  pop_off();

  if(copyout(p->pagetable, p->sz, countaddr, (char *)counts,
             n * sizeof(int)) < 0)
    return -1;
  return now;
}
