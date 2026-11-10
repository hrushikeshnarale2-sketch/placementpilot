---
doc_type: dsa
pattern: binary search tree
topic_tags: [bst, trees, binary search]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: binary search tree

## When to use
- sorted data with inserts
- kth smallest
- validate a BST
- floor/ceiling queries

## Core idea
Every node's left subtree has smaller keys and right subtree larger keys, so search, insert and delete follow one path. In-order traversal visits keys in sorted order.

## Template (Python)
```python
def is_valid_bst(node, lo=float('-inf'), hi=float('inf')):
    if not node:
        return True
    if not (lo < node.val < hi):
        return False
    return (is_valid_bst(node.left, lo, node.val) and
            is_valid_bst(node.right, node.val, hi))
```

## Complexity
O(h) per operation: O(log n) if balanced, O(n) if skewed.

## Common mistakes
- Validating only against the immediate parent instead of the full range.
- Forgetting the three delete cases (leaf, one child, two children).

## Well-known practice problems
- Validate Binary Search Tree
- Kth Smallest Element in a BST
- Lowest Common Ancestor of a BST
- Insert into a BST
- Delete Node in a BST
- Convert Sorted Array to BST
- Two Sum IV – Input is a BST

## Interview questions
- Q: How do you delete a node with two children? A: Replace its value with its in-order successor (smallest in the right subtree) and delete that successor.
- Q: What are self-balancing BSTs? A: AVL and red-black trees rotate after inserts/deletes to keep height O(log n); Java's TreeMap and C++'s std::map use red-black trees.
