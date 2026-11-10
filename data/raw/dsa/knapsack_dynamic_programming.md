---
doc_type: dsa
pattern: knapsack dynamic programming
topic_tags: [dynamic programming, arrays]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: knapsack dynamic programming

## When to use
- choose items under a capacity
- partition into equal sums
- target sum with + and − signs
- coin change counts

## Core idea
dp[c] = best value (or number of ways) using capacity c. In 0/1 knapsack each item is used once, so iterate capacity downwards; in unbounded knapsack iterate upwards so items can repeat.

## Template (Python)
```python
def can_partition(nums):            # 0/1 knapsack on sums
    total = sum(nums)
    if total % 2:
        return False
    target = total // 2
    dp = [True] + [False] * target
    for x in nums:
        for c in range(target, x - 1, -1):     # downwards: each item once
            dp[c] = dp[c] or dp[c - x]
    return dp[target]
```

## Complexity
O(n × capacity) time, O(capacity) space (pseudo-polynomial).

## Common mistakes
- Iterating capacity in the wrong direction, which mixes 0/1 and unbounded.
- Counting permutations instead of combinations in coin change (loop items outside capacities for combinations).

## Well-known practice problems
- 0/1 Knapsack
- Partition Equal Subset Sum
- Target Sum
- Coin Change
- Coin Change II
- Last Stone Weight II
- Ones and Zeroes
- Rod Cutting

## Interview questions
- Q: Why is knapsack 'pseudo-polynomial'? A: The running time depends on the numeric value of the capacity, not just the number of items.
- Q: Fractional knapsack? A: When items can be split, greedy by value/weight ratio is optimal; DP is only needed for 0/1.
