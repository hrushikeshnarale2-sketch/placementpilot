---
doc_type: dsa
pattern: graph traversal BFS and DFS
topic_tags: [graphs, bfs/dfs]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: graph traversal BFS and DFS

## When to use
- grid of cells (islands, flood fill)
- connected components
- shortest path in an unweighted graph
- clone a graph

## Core idea
Represent the graph as an adjacency list (or treat a grid's 4 neighbours as edges) and visit nodes with DFS (stack/recursion) or BFS (queue), marking visited nodes so each is processed once.

## Template (Python)
```python
from collections import deque

def num_islands(grid):
    rows, cols, count = len(grid), len(grid[0]), 0
    for r in range(rows):
        for c in range(cols):
            if grid[r][c] == '1':
                count += 1
                queue = deque([(r, c)]); grid[r][c] = '0'
                while queue:
                    x, y = queue.popleft()
                    for dx, dy in ((1,0),(-1,0),(0,1),(0,-1)):
                        nx, ny = x + dx, y + dy
                        if 0 <= nx < rows and 0 <= ny < cols and grid[nx][ny] == '1':
                            grid[nx][ny] = '0'; queue.append((nx, ny))
    return count
```

## Complexity
O(V + E) time; for an m×n grid, O(mn). O(V) space for visited/queue.

## Common mistakes
- Marking visited when popping instead of when pushing, which adds duplicates to the queue.
- Recursion depth limits on large grids in Python.

## Well-known practice problems
- Number of Islands
- Flood Fill
- Rotting Oranges
- Clone Graph
- Pacific Atlantic Water Flow
- Surrounded Regions
- Word Ladder
- 01 Matrix

## Interview questions
- Q: BFS vs DFS for shortest path? A: BFS finds shortest paths in unweighted graphs because it explores by distance; DFS does not.
- Q: What is multi-source BFS? A: Start the queue with all sources at distance 0, e.g. all rotten oranges, to compute distance to the nearest source in one pass.
