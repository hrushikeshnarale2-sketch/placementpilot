---
doc_type: dsa
pattern: linked list manipulation
topic_tags: [linked list]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: linked list manipulation

## When to use
- reverse a list or part of it
- merge sorted lists
- remove the nth node from the end
- reorder nodes

## Core idea
Rewire next pointers carefully with a few temporary variables. A dummy head node removes special cases for the first element.

## Template (Python)
```python
def reverse(head):
    prev = None
    while head:
        nxt = head.next
        head.next = prev
        prev, head = head, nxt
    return prev
```

## Complexity
O(n) time, O(1) space for iterative versions.

## Common mistakes
- Losing the rest of the list by overwriting next before saving it.
- Not handling empty or single-node lists.

## Well-known practice problems
- Reverse Linked List
- Reverse Linked List II
- Merge Two Sorted Lists
- Remove Nth Node From End of List
- Reorder List
- Add Two Numbers
- Reverse Nodes in k-Group
- LRU Cache

## Interview questions
- Q: Remove the nth node from the end in one pass? A: Move a lead pointer n steps ahead, then move both until the lead reaches the end; the trailing pointer is just before the target.
- Q: How is an LRU cache built? A: A hash map from key to node plus a doubly linked list ordered by recent use; both get and put are O(1).
