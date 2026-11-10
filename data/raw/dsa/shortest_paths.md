---
doc_type: dsa
pattern: shortest paths
topic_tags: [shortest path, graphs, heaps]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: shortest paths

## When to use
- weighted graph
- minimum cost/time to reach a node
- network delay
- cheapest flights with k stops

## Core idea
Dijkstra's algorithm repeatedly settles the closest unsettled node using a min-heap; it needs non-negative weights. Bellman-Ford relaxes all edges V−1 times and handles negative weights. BFS works when all weights are equal.

## Template (Python)
```python
import heapq

def dijkstra(n, adj, src):          # adj[u] = [(v, w), ...]
    dist = [float('inf')] * n
    dist[src] = 0
    heap = [(0, src)]
    while heap:
        d, u = heapq.heappop(heap)
        if d > dist[u]:
            continue                 # stale entry
        for v, w in adj[u]:
            if d + w < dist[v]:
                dist[v] = d + w
                heapq.heappush(heap, (dist[v], v))
    return dist
```

## Complexity
Dijkstra O((V + E) log V); Bellman-Ford O(VE); Floyd–Warshall (all pairs) O(V^3).

## Common mistakes
- Using Dijkstra with negative edges.
- Not skipping stale heap entries, which slows it down.

## Well-known practice problems
- Network Delay Time
- Path With Minimum Effort
- Cheapest Flights Within K Stops
- Find the City With the Smallest Number of Neighbors at a Threshold Distance
- Swim in Rising Water
- Shortest Path in Binary Matrix

## Interview questions
- Q: Why does Dijkstra fail with negative edges? A: It assumes a settled node's distance can never improve; a later negative edge can break that.
- Q: How does Bellman-Ford detect a negative cycle? A: If any edge can still be relaxed after V−1 rounds, a negative cycle exists.
