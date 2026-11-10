---
doc_type: dsa
pattern: tree depth-first traversal
topic_tags: [trees, recursion/backtracking, bfs/dfs]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: tree depth-first traversal

## When to use
- height, diameter, path sums
- validate structure
- lowest common ancestor
- anything solved by combining answers from subtrees

## Core idea
Solve the problem for the left and right subtrees recursively, then combine at the current node. Pre-order acts before children, in-order between them, post-order after them.

## Template (Python)
```python
def max_depth(root):
    if root is None:
        return 0
    return 1 + max(max_depth(root.left), max_depth(root.right))

def diameter(root):
    best = 0
    def height(node):
        nonlocal best
        if not node:
            return 0
        l, r = height(node.left), height(node.right)
        best = max(best, l + r)
        return 1 + max(l, r)
    height(root)
    return best
```

## Complexity
O(n) time, O(h) recursion stack (h = height, up to n for a skewed tree).

## Common mistakes
- Confusing the value returned to the parent with the global answer (diameter, max path sum).
- Stack overflow on very deep trees; use an explicit stack if needed.

## Well-known practice problems
- Maximum Depth of Binary Tree
- Diameter of Binary Tree
- Same Tree
- Invert Binary Tree
- Path Sum
- Binary Tree Maximum Path Sum
- Lowest Common Ancestor of a Binary Tree
- Construct Binary Tree from Preorder and Inorder Traversal

## Interview questions
- Q: What do the three DFS orders give you? A: Pre-order copies/serialises a tree, in-order gives sorted order for a BST, post-order is used to delete trees or compute subtree results.
- Q: How do you find the LCA of two nodes? A: Recurse; if a node is p or q return it; if both subtrees return non-null, the current node is the LCA.
