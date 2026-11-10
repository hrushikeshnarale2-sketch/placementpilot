---
doc_type: dsa
pattern: stack and queue basics
topic_tags: [stack/queue, strings]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: stack and queue basics

## When to use
- matching brackets
- evaluate expressions
- undo/back navigation
- process in order of arrival (BFS)

## Core idea
A stack (LIFO) remembers the most recent unfinished item; a queue (FIFO) processes items in arrival order. Many parsing problems push on an opening symbol and pop on its closing one.

## Template (Python)
```python
def is_valid(s):
    pairs = {')': '(', ']': '[', '}': '{'}
    stack = []
    for ch in s:
        if ch in pairs:
            if not stack or stack.pop() != pairs[ch]:
                return False
        else:
            stack.append(ch)
    return not stack
```

## Complexity
O(n) time, O(n) space.

## Common mistakes
- Forgetting to check the stack is empty at the end.
- Popping from an empty stack.

## Well-known practice problems
- Valid Parentheses
- Min Stack
- Evaluate Reverse Polish Notation
- Implement Queue using Stacks
- Decode String
- Basic Calculator II
- Simplify Path

## Interview questions
- Q: How do you implement a queue using two stacks? A: Push to an input stack; when popping, if the output stack is empty move everything from input to output. Amortised O(1) per operation.
- Q: How does Min Stack get the minimum in O(1)? A: Store (value, current minimum) pairs, or keep a second stack of minimums.
