---
doc_type: dsa
pattern: binary search
topic_tags: [binary search, arrays, sorting]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: binary search

## When to use
- sorted array
- find first/last position
- rotated sorted array
- O(log n) required

## Core idea
Keep a range [lo, hi] that must contain the answer and halve it each step by checking the middle. Write the loop so the invariant is clear and the range always shrinks.

## Template (Python)
```python
def lower_bound(nums, target):        # first index with nums[i] >= target
    lo, hi = 0, len(nums)
    while lo < hi:
        mid = (lo + hi) // 2
        if nums[mid] < target:
            lo = mid + 1
        else:
            hi = mid
    return lo
```

## Complexity
O(log n) time, O(1) space.

## Common mistakes
- Infinite loops from lo = mid when the range has two elements.
- Overflow from (lo + hi) in C++/Java: use lo + (hi − lo) / 2.

## Well-known practice problems
- Binary Search
- Search Insert Position
- Find First and Last Position of Element in Sorted Array
- Search in Rotated Sorted Array
- Find Minimum in Rotated Sorted Array
- Find Peak Element
- Median of Two Sorted Arrays

## Interview questions
- Q: How do you search a rotated sorted array? A: At each mid, one half is sorted. Check whether the target lies in the sorted half's range; if yes search there, else search the other half.
- Q: Why lower_bound instead of plain search? A: It answers first occurrence, insertion position and counts (upper − lower) with one template.
