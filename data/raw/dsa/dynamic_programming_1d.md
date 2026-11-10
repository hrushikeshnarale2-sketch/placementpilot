---
doc_type: dsa
pattern: dynamic programming 1D
topic_tags: [dynamic programming, recursion/backtracking]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: dynamic programming 1D

## When to use
- count the ways
- min/max cost to reach a step
- the choice at i depends on a few previous answers
- overlapping subproblems in a recursion

## Core idea
Define dp[i] as the answer for the first i items (or ending at i), write the recurrence from smaller states, set base cases and fill in order. Start from a memoised recursion if the table is not obvious.

## Template (Python)
```python
def rob(houses):                    # House Robber
    prev2 = prev1 = 0                 # dp[i-2], dp[i-1]
    for money in houses:
        prev2, prev1 = prev1, max(prev1, prev2 + money)
    return prev1
```

## Complexity
Usually O(n) time; O(n) table or O(1) if only the last few states are needed.

## Common mistakes
- Not defining exactly what dp[i] means before coding.
- Wrong base cases (e.g. dp[0] for empty input).

## Well-known practice problems
- Climbing Stairs
- House Robber
- House Robber II
- Min Cost Climbing Stairs
- Decode Ways
- Coin Change
- Longest Increasing Subsequence
- Word Break
- Maximum Subarray (Kadane)

## Interview questions
- Q: Memoisation vs tabulation? A: Memoisation is top-down recursion with a cache (computes only needed states). Tabulation is bottom-up filling of a table (no recursion overhead).
- Q: How does Kadane's algorithm work? A: Keep the best subarray sum ending here: cur = max(x, cur + x); the answer is the max cur seen.
