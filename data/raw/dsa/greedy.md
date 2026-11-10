---
doc_type: dsa
pattern: greedy
topic_tags: [greedy, sorting, arrays]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: greedy

## When to use
- a locally best choice never hurts later
- scheduling, jumps, gas stations
- minimum number of coins with standard denominations
- assign items to minimise or maximise a total

## Core idea
Make the choice that looks best right now and never revisit it. It only works when you can argue (exchange argument) that some optimal answer starts with the greedy choice.

## Template (Python)
```python
def can_jump(nums):
    reach = 0
    for i, step in enumerate(nums):
        if i > reach:
            return False
        reach = max(reach, i + step)
    return True
```

## Complexity
Often O(n) or O(n log n) with sorting.

## Common mistakes
- Applying greedy where it fails (coin change with arbitrary coins needs DP).
- Not proving or at least testing the greedy rule on counter-examples.

## Well-known practice problems
- Jump Game
- Jump Game II
- Gas Station
- Assign Cookies
- Partition Labels
- Minimum Number of Platforms
- Candy
- Fractional Knapsack
- Job Sequencing with Deadlines

## Interview questions
- Q: How do you know greedy works? A: Use an exchange argument: show that swapping any optimal solution's first choice for the greedy one does not make it worse.
- Q: Greedy vs DP? A: DP considers all choices via subproblems; greedy commits to one. Greedy is faster but only correct for problems with the greedy-choice property.
