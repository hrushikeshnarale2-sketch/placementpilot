---
doc_type: dsa
pattern: topological sort
topic_tags: [graphs, bfs/dfs]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: topological sort

## When to use
- tasks with prerequisites
- order of compilation/build steps
- detect a cycle in a directed graph
- course schedule

## Core idea
In a directed acyclic graph, repeatedly take nodes with in-degree 0 (Kahn's algorithm). If you cannot process all nodes, the graph has a cycle.

## Template (Python)
```python
from collections import deque

def topo_order(n, edges):          # edges: (u, v) means u before v
    graph = [[] for _ in range(n)]
    indeg = [0] * n
    for u, v in edges:
        graph[u].append(v); indeg[v] += 1
    queue = deque(i for i in range(n) if indeg[i] == 0)
    order = []
    while queue:
        u = queue.popleft(); order.append(u)
        for v in graph[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                queue.append(v)
    return order if len(order) == n else []   # [] means a cycle
```

## Complexity
O(V + E) time and space.

## Common mistakes
- Edge direction reversed (prerequisite → course).
- Using undirected cycle detection logic on a directed graph.

## Well-known practice problems
- Course Schedule
- Course Schedule II
- Alien Dictionary
- Minimum Height Trees
- Parallel Courses
- Find Eventual Safe States

## Interview questions
- Q: How do you detect a cycle with DFS in a directed graph? A: Use three colours: unvisited, in the current path, done. Meeting an in-path node means a back edge, i.e. a cycle.
- Q: Is the topological order unique? A: Only if at every step exactly one node has in-degree 0.
