---
doc_type: cs_notes
subject: os
topic_tags: [os, scheduling, synchronization, deadlock, concurrency]
source_url: https://pages.cs.wisc.edu/~remzi/OSTEP/
contributor: 'PlacementPilot (original summary; further reading OSTEP, free online textbook)'
---

# OS: CPU scheduling, synchronisation and deadlock

## CPU scheduling
- Q: Define the scheduling metrics. A: Turnaround time = completion − arrival. Waiting time = turnaround − burst. Response time = first run − arrival. Throughput = processes finished per unit time.
- Q: Explain FCFS. A: First come, first served; non-preemptive and simple. It suffers from the convoy effect: short jobs wait behind a long one.
- Q: Explain SJF and SRTF. A: Shortest Job First runs the job with the smallest burst and gives the minimum average waiting time, but needs burst estimates and can starve long jobs. SRTF is its preemptive version.
- Q: Explain Round Robin. A: Each process gets a fixed time quantum in turn. Good response time for interactive systems. A very small quantum causes too many context switches; a very large one behaves like FCFS.
- Q: What is priority scheduling and its problem? A: The highest-priority process runs first. Low-priority processes can starve; ageing (raising priority with waiting time) fixes it.
- Q: What is a multilevel feedback queue? A: Several queues with different priorities and quanta. Jobs that use their whole quantum move down; interactive jobs stay high. It approximates SJF without knowing burst times.
- Q: Preemptive vs non-preemptive scheduling? A: Preemptive scheduling can take the CPU away from a running process (on a timer or a higher-priority arrival); non-preemptive waits until it blocks or finishes.

## Synchronisation
- Q: What is a race condition? A: When the result depends on the timing of threads accessing shared data, e.g. two threads doing count++ can lose an update because read-modify-write is not atomic.
- Q: What is a critical section and its requirements? A: Code that accesses shared data. A solution needs mutual exclusion, progress (no needless blocking) and bounded waiting (no starvation).
- Q: Mutex vs semaphore? A: A mutex is a lock with ownership: only the thread that locked it unlocks it, and it allows one thread in. A semaphore is an integer counter with wait (P) and signal (V); a counting semaphore can allow N threads, and any thread can signal it.
- Q: What is a binary semaphore? A: A semaphore with values 0 and 1. It works like a lock but has no ownership, so it is also used for signalling between threads.
- Q: What is a spinlock? A: A lock where the waiting thread loops checking the lock instead of sleeping. Good for very short critical sections on multicore machines, wasteful otherwise.
- Q: What is a monitor? A: A language-level construct (e.g. Java synchronized methods) where only one thread runs inside at a time, with condition variables for waiting and signalling.
- Q: Explain the producer–consumer problem. A: Producers add to a bounded buffer and consumers remove. Use a mutex for the buffer plus two counting semaphores: empty (free slots) and full (filled slots).
- Q: Explain the readers–writers problem. A: Many readers may read together, but a writer needs exclusive access. Simple solutions can starve writers, so fair versions queue arrivals in order.
- Q: Explain the dining philosophers problem. A: Five philosophers share five forks; if each picks up the left fork first, all can deadlock. Fixes: pick forks in a global order, allow only four to sit, or pick both forks atomically.

## Deadlock
- Q: What is a deadlock? A: A set of processes each waiting for a resource held by another in the set, so none can proceed.
- Q: What are the four necessary (Coffman) conditions? A: Mutual exclusion, hold and wait, no preemption and circular wait. All four must hold for a deadlock.
- Q: How do you prevent deadlock? A: Break one condition: request all resources at once (no hold and wait), allow preemption, or impose a global ordering on resource acquisition (no circular wait). Lock ordering is the most practical.
- Q: What is the Banker's algorithm? A: A deadlock-avoidance algorithm. Before granting a request it checks whether the system stays in a safe state, i.e. some order exists in which every process can finish with the remaining resources.
- Q: How is deadlock detected and recovered? A: Build a wait-for graph and look for a cycle (single-instance resources) or run a detection algorithm. Recover by killing processes or preempting resources and rolling back.
- Q: Deadlock vs starvation vs livelock? A: Deadlock: nobody progresses because of circular waiting. Starvation: one process waits indefinitely while others proceed. Livelock: processes keep changing state in response to each other but make no progress.
