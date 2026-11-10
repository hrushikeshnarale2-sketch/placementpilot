---
doc_type: dsa
pattern: binary search on the answer
topic_tags: [binary search, greedy]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: binary search on the answer

## When to use
- minimise the maximum / maximise the minimum
- answer lies in a numeric range
- a feasibility check is easy and monotonic

## Core idea
Instead of searching an array, binary search over possible answers. If answer x is feasible then every larger (or smaller) x is too, so find the boundary with a greedy check.

## Template (Python)
```python
def min_eating_speed(piles, hours):     # Koko eating bananas
    def feasible(speed):
        return sum((p + speed - 1) // speed for p in piles) <= hours
    lo, hi = 1, max(piles)
    while lo < hi:
        mid = (lo + hi) // 2
        if feasible(mid):
            hi = mid
        else:
            lo = mid + 1
    return lo
```

## Complexity
O(n log R) where R is the size of the answer range.

## Common mistakes
- Choosing wrong bounds (lo must be feasible-or-not consistently).
- A feasibility check that is not monotonic, which breaks binary search.

## Well-known practice problems
- Koko Eating Bananas
- Capacity To Ship Packages Within D Days
- Split Array Largest Sum
- Aggressive Cows
- Allocate Minimum Number of Pages
- Minimum Number of Days to Make m Bouquets

## Interview questions
- Q: How do you recognise this pattern? A: Phrases like 'minimum possible maximum' or 'largest minimum distance', plus a check function that is easy to write greedily.
- Q: What is the complexity of Allocate Pages? A: O(n log(sum of pages)): each check is a linear greedy pass.
