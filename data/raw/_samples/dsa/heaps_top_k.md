---
doc_type: dsa
pattern: heaps top k
topic_tags: [heaps, sorting, hashing]
source_url: synthetic
---

# Pattern: heaps top k (SYNTHETIC SAMPLE)

## When to use
k-th largest/smallest, top-k frequent, merging sorted streams.

## Template
Keep a heap of size k; push each item and pop when the size exceeds k. O(n log k).

## Well-known problems
- Kth largest element
- Top k frequent elements
- Merge k sorted lists
