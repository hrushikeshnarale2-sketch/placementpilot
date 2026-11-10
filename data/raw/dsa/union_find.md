---
doc_type: dsa
pattern: union find
topic_tags: [union find, graphs]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: union find

## When to use
- connected components that merge over time
- detect a cycle in an undirected graph
- Kruskal's minimum spanning tree
- accounts merge / friend circles

## Core idea
Keep a parent array where each set is a tree; find returns the root and union links two roots. Path compression and union by rank make operations almost O(1).

## Template (Python)
```python
class DSU:
    def __init__(self, n):
        self.parent = list(range(n)); self.rank = [0] * n
    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]   # path halving
            x = self.parent[x]
        return x
    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False             # already connected: a cycle edge
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        self.rank[ra] += self.rank[ra] == self.rank[rb]
        return True
```

## Complexity
Nearly O(1) amortised per operation (inverse Ackermann).

## Common mistakes
- Comparing elements instead of their roots.
- Forgetting path compression, which can degrade to O(n).

## Well-known practice problems
- Number of Provinces
- Redundant Connection
- Graph Valid Tree
- Accounts Merge
- Number of Connected Components in an Undirected Graph
- Min Cost to Connect All Points (Kruskal)

## Interview questions
- Q: Kruskal vs Prim for MST? A: Kruskal sorts edges and adds the cheapest that does not form a cycle (using union find), good for sparse graphs. Prim grows one tree with a min-heap, good for dense graphs.
- Q: When do you prefer union find over DFS? A: When edges arrive over time and you repeatedly ask whether two nodes are connected.
