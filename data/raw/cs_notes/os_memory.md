---
doc_type: cs_notes
subject: os
topic_tags: [os, memory management, paging, virtual memory, file systems]
source_url: https://pages.cs.wisc.edu/~remzi/OSTEP/
contributor: 'PlacementPilot (original summary; further reading OSTEP, free online textbook)'
---

# OS: memory management, virtual memory and storage

## Memory allocation
- Q: Internal vs external fragmentation? A: Internal fragmentation is unused space inside an allocated block (e.g. a 4 KB page holding 1 KB). External fragmentation is free memory split into small non-contiguous holes too small to use.
- Q: First fit, best fit, worst fit? A: First fit takes the first hole big enough (fast). Best fit takes the smallest hole that fits (leaves tiny holes). Worst fit takes the largest hole. First fit is usually good enough in practice.
- Q: What is compaction? A: Moving allocated blocks together to merge free holes. It fixes external fragmentation but is expensive and needs relocatable addresses.

## Paging and segmentation
- Q: What is paging? A: Logical memory is split into fixed-size pages and physical memory into frames of the same size. A page table maps pages to frames. It removes external fragmentation.
- Q: How is a logical address translated? A: It is split into page number and offset. The page number indexes the page table to get the frame number; physical address = frame number × page size + offset.
- Q: What is a TLB? A: The Translation Lookaside Buffer, a small fast cache of recent page-to-frame mappings. A TLB hit avoids a memory access to the page table.
- Q: What is segmentation? A: Memory divided into variable-size logical segments (code, stack, heap) with base and limit. It matches the programmer's view but causes external fragmentation. Many systems combine segmentation with paging.
- Q: Why multi-level page tables? A: A single flat page table for a 64-bit address space would be huge. Multi-level tables only allocate the parts that are used.

## Virtual memory
- Q: What is virtual memory? A: An abstraction that gives each process a large private address space, backed partly by RAM and partly by disk. It allows programs larger than RAM and isolates processes.
- Q: What is demand paging and a page fault? A: Pages are loaded only when first accessed. Accessing a page not in RAM raises a page fault; the OS loads it from disk, updates the page table and restarts the instruction.
- Q: Name page replacement algorithms. A: FIFO (simple, suffers from Belady's anomaly), Optimal (replace the page used farthest in future; a benchmark, not implementable), LRU (replace the least recently used; good in practice), and Clock/second chance (cheap LRU approximation).
- Q: What is Belady's anomaly? A: With FIFO, adding more frames can increase page faults for some reference strings. LRU and Optimal do not have it.
- Q: What is thrashing? A: When processes do not have enough frames for their working sets, the system spends most time paging instead of executing. Fix by reducing multiprogramming or using working-set based allocation.
- Q: What is copy-on-write? A: After fork(), parent and child share pages marked read-only; a page is copied only when one of them writes to it. This makes fork cheap.

## Storage and file systems
- Q: What is an inode? A: A Unix structure that stores a file's metadata (size, owner, permissions, timestamps) and pointers to its data blocks. The file name lives in the directory entry, not the inode.
- Q: Hard link vs soft link? A: A hard link is another directory entry pointing to the same inode; deleting the original does not delete the data. A soft (symbolic) link stores a path and breaks if the target is removed.
- Q: Name disk scheduling algorithms. A: FCFS, SSTF (shortest seek first, can starve), SCAN (elevator), C-SCAN (one direction, more uniform wait) and LOOK/C-LOOK (only go as far as the last request).
- Q: What is RAID? A: Combining disks for speed or redundancy. RAID 0 stripes (fast, no redundancy), RAID 1 mirrors, RAID 5 stripes with distributed parity (survives one disk failure), RAID 10 mirrors then stripes.
- Q: What is spooling? A: Buffering output for a slow device (like a printer) on disk so processes can continue without waiting for the device.
