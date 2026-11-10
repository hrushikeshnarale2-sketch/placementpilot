---
doc_type: dsa
pattern: fast and slow pointers
topic_tags: [linked list, two pointers]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: fast and slow pointers

## When to use
- detect a cycle
- find the middle of a linked list
- find the start of a cycle
- happy number / cycle in a sequence

## Core idea
Move one pointer one step and another two steps. If there is a cycle they meet; when the fast pointer reaches the end, the slow one is at the middle.

## Template (Python)
```python
def has_cycle(head):
    slow = fast = head
    while fast and fast.next:
        slow, fast = slow.next, fast.next.next
        if slow is fast:
            return True
    return False
```

## Complexity
O(n) time, O(1) space.

## Common mistakes
- Not checking fast.next before fast.next.next.
- For the cycle start, forgetting to reset one pointer to head after they meet.

## Well-known practice problems
- Linked List Cycle
- Linked List Cycle II
- Middle of the Linked List
- Happy Number
- Find the Duplicate Number
- Palindrome Linked List

## Interview questions
- Q: How do you find where the cycle starts? A: After the pointers meet, move one to head; advance both one step at a time; they meet at the cycle start (Floyd's algorithm).
- Q: Why use this over a hash set? A: It needs O(1) memory instead of O(n).
