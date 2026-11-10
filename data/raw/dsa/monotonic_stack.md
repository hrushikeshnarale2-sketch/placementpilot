---
doc_type: dsa
pattern: monotonic stack
topic_tags: [stack/queue, arrays]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: monotonic stack

## When to use
- next greater / smaller element
- span problems (stock span)
- largest rectangle in histogram
- remove digits to make the smallest number

## Core idea
Keep a stack whose values are always increasing (or decreasing). When a new element breaks the order, pop elements; each popped element has just found its next greater/smaller element.

## Template (Python)
```python
def next_greater(nums):
    result = [-1] * len(nums)
    stack = []                      # indices, values decreasing
    for i, x in enumerate(nums):
        while stack and nums[stack[-1]] < x:
            result[stack.pop()] = x
        stack.append(i)
    return result
```

## Complexity
O(n) time: each index is pushed and popped once. O(n) space.

## Common mistakes
- Storing values instead of indices when you need distances.
- Choosing strict vs non-strict comparison incorrectly with duplicates.

## Well-known practice problems
- Next Greater Element I/II
- Daily Temperatures
- Online Stock Span
- Largest Rectangle in Histogram
- Trapping Rain Water
- Remove K Digits
- Sum of Subarray Minimums

## Interview questions
- Q: Why is a monotonic stack O(n) despite the inner while loop? A: Amortised: every element is pushed once and popped at most once, so total work is 2n.
- Q: Monotonic queue? A: A deque kept in decreasing order gives the sliding window maximum in O(n).
