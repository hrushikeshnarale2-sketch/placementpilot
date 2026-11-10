---
doc_type: dsa
pattern: two pointers
topic_tags: [two pointers, arrays, strings, sorting]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: two pointers

## When to use
- sorted array or string
- find a pair/triplet with a target sum
- remove duplicates in place
- compare from both ends (palindromes)

## Core idea
Keep two indices and move them towards each other (or in the same direction at different speeds) so each step discards candidates that cannot be the answer. This turns an O(n^2) pair search into O(n).

## Template (Python)
```python
def pair_with_sum(nums, target):      # nums sorted
    lo, hi = 0, len(nums) - 1
    while lo < hi:
        s = nums[lo] + nums[hi]
        if s == target:
            return lo, hi
        if s < target:
            lo += 1      # need a bigger sum
        else:
            hi -= 1      # need a smaller sum
    return None
```

## Complexity
O(n) time, O(1) extra space (plus O(n log n) if you must sort first).

## Common mistakes
- Forgetting to sort first when the pattern needs sorted input.
- Skipping duplicates incorrectly in 3Sum, which gives repeated triplets.

## Well-known practice problems
- Two Sum II (sorted input)
- 3Sum
- Container With Most Water
- Valid Palindrome
- Remove Duplicates from Sorted Array
- Trapping Rain Water
- Sort Colors (Dutch national flag)

## Interview questions
- Q: Why does two pointers work on a sorted array? A: If the sum is too small, the left element cannot pair with anything smaller than the right element to reach the target, so moving left forward safely discards it (and symmetrically for the right).
- Q: How do you solve 3Sum? A: Sort, fix each element i, then run two pointers on the rest for target −nums[i], skipping duplicate values. O(n^2).
