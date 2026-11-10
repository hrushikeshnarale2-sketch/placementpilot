---
doc_type: dsa
pattern: sliding window
topic_tags: [sliding window, arrays, strings, hashing]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: sliding window

## When to use
- contiguous subarray or substring
- longest/shortest window satisfying a condition
- at most K distinct / sum at most K
- fixed window of size k

## Core idea
Grow the window by moving the right end; when the window breaks the condition, shrink it from the left until it is valid again. Each element enters and leaves once.

## Template (Python)
```python
def longest_unique_substring(s):
    seen = {}            # char -> last index
    left = best = 0
    for right, ch in enumerate(s):
        if ch in seen and seen[ch] >= left:
            left = seen[ch] + 1          # shrink past the repeat
        seen[ch] = right
        best = max(best, right - left + 1)
    return best
```

## Complexity
O(n) time; O(k) space for the window's counts.

## Common mistakes
- Using sliding window when the array has negative numbers and the condition is a sum (use prefix sums instead).
- Updating the answer before the window is valid again.

## Well-known practice problems
- Longest Substring Without Repeating Characters
- Minimum Window Substring
- Maximum Sum Subarray of Size K
- Longest Repeating Character Replacement
- Permutation in String
- Fruit Into Baskets
- Sliding Window Maximum

## Interview questions
- Q: Fixed vs variable window? A: A fixed window adds the new element and removes the one k steps behind. A variable window expands and shrinks based on a condition.
- Q: Why can't sliding window handle negative numbers for sum targets? A: Shrinking the window no longer guarantees the sum decreases, so the monotonic property breaks.
