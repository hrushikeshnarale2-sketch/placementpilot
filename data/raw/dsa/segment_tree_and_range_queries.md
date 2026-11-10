---
doc_type: dsa
pattern: segment tree and range queries
topic_tags: [segment tree, arrays]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: segment tree and range queries

## When to use
- many range queries with point updates
- range minimum/sum with updates
- count inversions (Fenwick tree)

## Core idea
A segment tree stores an aggregate (sum, min, max) for each segment, splitting in halves. Queries and updates touch O(log n) nodes. A Fenwick (binary indexed) tree is a simpler option for prefix sums.

## Template (Python)
```python
class Fenwick:
    def __init__(self, n):
        self.tree = [0] * (n + 1)
    def update(self, i, delta):        # 1-indexed
        while i < len(self.tree):
            self.tree[i] += delta
            i += i & -i
    def prefix(self, i):
        total = 0
        while i > 0:
            total += self.tree[i]
            i -= i & -i
        return total
```

## Complexity
O(n) build, O(log n) per query and update.

## Common mistakes
- Mixing 0-indexed and 1-indexed positions.
- Using a segment tree when a prefix sum array suffices (no updates).

## Well-known practice problems
- Range Sum Query – Mutable
- Count of Smaller Numbers After Self
- Range Minimum Query
- Count Inversions
- My Calendar I

## Interview questions
- Q: Segment tree vs prefix sums? A: Prefix sums are O(1) per query but O(n) per update; a segment tree is O(log n) for both.
- Q: What is lazy propagation? A: Delaying range updates in a segment tree until a node is visited, keeping range updates O(log n).
