---
doc_type: dsa
pattern: prefix sum
topic_tags: [arrays, hashing, math]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: prefix sum

## When to use
- many range-sum queries
- count subarrays with sum = K
- subarray sum divisible by K
- 2D matrix region sums

## Core idea
Precompute prefix[i] = sum of the first i elements; then sum(l..r) = prefix[r+1] − prefix[l]. With a hash map of prefix counts you can count subarrays with a given sum in one pass, even with negative numbers.

## Template (Python)
```python
def count_subarrays_with_sum(nums, k):
    count, running = 0, 0
    freq = {0: 1}                     # empty prefix
    for x in nums:
        running += x
        count += freq.get(running - k, 0)
        freq[running] = freq.get(running, 0) + 1
    return count
```

## Complexity
O(n) to build, O(1) per range query; O(n) space.

## Common mistakes
- Off-by-one errors: use a prefix array of length n+1.
- Forgetting to seed the map with {0: 1}.

## Well-known practice problems
- Range Sum Query – Immutable
- Subarray Sum Equals K
- Continuous Subarray Sum
- Product of Array Except Self
- Range Sum Query 2D
- Maximum Size Subarray Sum Equals k

## Interview questions
- Q: How do you find the sum of a submatrix quickly? A: Build a 2D prefix sum P; sum = P[r2][c2] − P[r1−1][c2] − P[r2][c1−1] + P[r1−1][c1−1].
- Q: What is a difference array? A: The inverse idea: add v to diff[l] and subtract v at diff[r+1] for range updates, then take a prefix sum to get final values.
