---
doc_type: cs_notes
subject: os
topic_tags: [os, processes, threads, system calls, ipc]
source_url: https://pages.cs.wisc.edu/~remzi/OSTEP/
contributor: 'PlacementPilot (original summary; further reading OSTEP, free online textbook)'
---

# OS: processes, threads and system calls

## Processes
- Q: What is a process? A: A program in execution. It has its own address space (code, data, heap, stack), a program counter, registers and OS resources such as open files. The OS tracks it in a Process Control Block (PCB).
- Q: What does a PCB contain? A: Process id, state, program counter, CPU registers, scheduling info (priority, queue pointers), memory-management info (page table base), accounting info and the list of open files.
- Q: What are the process states? A: New, Ready, Running, Waiting (Blocked) and Terminated. A running process moves to Waiting on I/O, to Ready when preempted, and back to Running when the scheduler dispatches it.
- Q: Program vs process? A: A program is a passive file on disk. A process is an active instance of it with state; one program can have many processes running at once.
- Q: What is a context switch? A: Saving the state (registers, PC, memory map) of the running process into its PCB and loading another's. It is pure overhead, so systems try to keep it rare and cheap.
- Q: What do fork() and exec() do? A: fork() creates a child that is a copy of the parent (returns 0 in the child, the child's pid in the parent). exec() replaces the current process image with a new program. Shells use fork then exec to run commands.
- Q: What is a zombie process? A: A child that has finished but whose parent has not yet called wait() to read its exit status, so its PCB entry stays. An orphan is a child whose parent exited first; it is adopted by init/systemd.

## Threads
- Q: What is a thread? A: The smallest unit of CPU scheduling inside a process. Threads of one process share code, data, heap and open files but each has its own stack, registers and program counter.
- Q: Process vs thread? A: Processes are isolated and heavier to create and switch; threads share memory, so they are cheaper and communicate easily but a bug in one thread can corrupt the others.
- Q: User-level vs kernel-level threads? A: User-level threads are managed by a library, are fast to switch but one blocking call can block all of them. Kernel threads are scheduled by the OS, can run in parallel on multiple cores but switching costs more.
- Q: What is multithreading used for? A: Responsiveness (UI thread stays free), resource sharing, cheaper than processes, and using multiple cores in parallel.

## Kernel and system calls
- Q: What is a kernel? A: The core of the OS that runs in privileged mode and manages CPU, memory, devices and system calls.
- Q: Monolithic vs microkernel? A: A monolithic kernel (Linux) runs most services in kernel space for speed. A microkernel keeps only the essentials in the kernel and runs drivers and file systems as user processes, which is more robust but slower due to message passing.
- Q: What is a system call? A: The controlled way a user program asks the kernel for a service (read, write, fork, open). It switches the CPU from user mode to kernel mode through a trap.
- Q: User mode vs kernel mode? A: In user mode, privileged instructions and direct hardware access are blocked. Kernel mode has full access. The mode bit separates them to protect the system.
- Q: What is an interrupt? A: A signal from hardware or software that makes the CPU pause, run an interrupt handler, then resume. Traps are software interrupts caused by system calls or errors.

## Inter-process communication (IPC)
- Q: What are the IPC mechanisms? A: Pipes, named pipes (FIFOs), message queues, shared memory, sockets and signals. Shared memory is fastest but needs synchronisation; message passing is simpler and safer.
- Q: What is a daemon? A: A background process with no controlling terminal, such as a web server or cron.
- Q: What happens when you boot a computer? A: Firmware (BIOS/UEFI) runs a power-on self-test, finds the bootloader (e.g. GRUB), which loads the kernel into memory; the kernel initialises devices and starts the first user process (init/systemd).
