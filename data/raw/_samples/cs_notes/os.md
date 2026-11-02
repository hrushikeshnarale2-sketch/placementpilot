---
doc_type: cs_notes
subject: os
topic_tags: [os, processes, threads, deadlock, memory management, scheduling]
source_url: synthetic
---

# OS notes (SYNTHETIC SAMPLE)

## Processes and threads
A process is a program in execution with its own address space. A thread is a unit of execution inside a
process; threads share code, data and open files but have their own stack and registers. Context switching
between threads is cheaper than between processes.

## CPU scheduling
FCFS, SJF (optimal average waiting time, needs burst prediction), Round Robin (time quantum, good response
time) and priority scheduling (risk of starvation, fixed with ageing).

## Deadlock
Four necessary conditions: mutual exclusion, hold and wait, no preemption, circular wait. Prevention breaks
one condition; avoidance uses the Banker's algorithm; detection uses a wait-for graph.

## Memory management
Paging splits memory into fixed-size frames, removing external fragmentation. Virtual memory lets a process
use more memory than physically available; page replacement policies include FIFO, LRU and Optimal.
Thrashing happens when the system spends more time paging than executing.

## Synchronisation
A mutex allows one thread into a critical section and is released by its owner. A semaphore is a counter
that can allow several threads; binary semaphores behave like locks but have no ownership.

## Common interview questions
- Q: Process vs thread? A: Separate vs shared address space; threads are lighter to create and switch.
- Q: What is a race condition? A: Output depends on the timing of concurrent access to shared data.
- Q: What is thrashing? A: Excessive paging that drops CPU utilisation.
