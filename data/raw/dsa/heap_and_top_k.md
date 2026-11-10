---
doc_type: dsa
pattern: heap and top k
topic_tags: [heaps, sorting]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: heap and top k

## When to use
- k largest/smallest
- k most frequent
- repeatedly take the min or max
- running median

## Core idea
A heap gives the min (or max) in O(1) and inserts/removes in O(log n). For the k largest, keep a min-heap of size k and pop whenever it grows past k.

## Template (Python)
```python
import heapq

def k_largest(nums, k):
    heap = []
    for x in nums:
        heapq.heappush(heap, x)
        if len(heap) > k:
            heapq.heappop(heap)      # drop the smallest
    return sorted(heap, reverse=True)
```

## Complexity
O(n log k) time, O(k) space. Building a heap from n items is O(n).

## Common mistakes
- Using a max-heap of all n items when a size-k min-heap is enough.
- Python's heapq is a min-heap; push negatives for a max-heap.

## Well-known practice problems
- Kth Largest Element in an Array
- Top K Frequent Elements
- K Closest Points to Origin
- Last Stone Weight
- Task Scheduler
- Find Median from Data Stream
- Reorganize String

## Interview questions
- Q: How do you find a running median? A: Two heaps: a max-heap for the lower half and a min-heap for the upper half, kept balanced in size.
- Q: Heap vs sorting for top k? A: Sorting is O(n log n); a size-k heap is O(n log k), and quickselect is O(n) on average.
