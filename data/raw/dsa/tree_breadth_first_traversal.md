---
doc_type: dsa
pattern: tree breadth-first traversal
topic_tags: [trees, bfs/dfs, stack/queue]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: tree breadth-first traversal

## When to use
- level order output
- right side view
- minimum depth
- connect nodes on the same level

## Core idea
Use a queue; process the tree one level at a time by looping over the current queue size.

## Template (Python)
```python
from collections import deque

def level_order(root):
    if not root:
        return []
    levels, queue = [], deque([root])
    while queue:
        level = []
        for _ in range(len(queue)):
            node = queue.popleft()
            level.append(node.val)
            if node.left: queue.append(node.left)
            if node.right: queue.append(node.right)
        levels.append(level)
    return levels
```

## Complexity
O(n) time, O(w) space where w is the maximum width.

## Common mistakes
- Not snapshotting the level size before the inner loop.
- Using a list with pop(0), which is O(n); use deque.

## Well-known practice problems
- Binary Tree Level Order Traversal
- Binary Tree Zigzag Level Order Traversal
- Binary Tree Right Side View
- Minimum Depth of Binary Tree
- Average of Levels in Binary Tree
- Populating Next Right Pointers in Each Node

## Interview questions
- Q: When is BFS better than DFS on trees? A: When the answer is near the root (minimum depth) or the output is by level.
- Q: How do you print the left view? A: Take the first node of each level in BFS, or the first node seen at each depth in DFS.
