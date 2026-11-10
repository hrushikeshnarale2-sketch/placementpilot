---
doc_type: dsa
pattern: k-way merge
topic_tags: [heaps, linked list, sorting]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: k-way merge

## When to use
- merge k sorted lists or arrays
- smallest range covering k lists
- kth smallest in a sorted matrix

## Core idea
Push the first element of each list into a min-heap; repeatedly pop the smallest and push the next element from the same list.

## Template (Python)
```python
import heapq

def merge_k_sorted(lists):
    heap = [(lst[0], i, 0) for i, lst in enumerate(lists) if lst]
    heapq.heapify(heap)
    out = []
    while heap:
        val, i, j = heapq.heappop(heap)
        out.append(val)
        if j + 1 < len(lists[i]):
            heapq.heappush(heap, (lists[i][j + 1], i, j + 1))
    return out
```

## Complexity
O(N log k) for N total elements and k lists.

## Common mistakes
- Pushing node objects that cannot be compared; include an index as a tie-breaker.
- Merging lists pairwise one by one, which is O(Nk).

## Well-known practice problems
- Merge k Sorted Lists
- Kth Smallest Element in a Sorted Matrix
- Find K Pairs with Smallest Sums
- Smallest Range Covering Elements from K Lists

## Interview questions
- Q: Alternative to the heap? A: Divide and conquer: merge lists in pairs, halving the count each round, also O(N log k).
- Q: Why the index in the tuple? A: If two values are equal, Python compares the next field; an integer index avoids comparing list nodes.
