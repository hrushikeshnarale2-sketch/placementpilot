---
doc_type: dsa
pattern: sliding window
topic_tags: [sliding window, arrays, strings]
source_url: synthetic
---

# Pattern: sliding window (SYNTHETIC SAMPLE)

## When to use
Contiguous subarray or substring problems asking for a max, min or count under a constraint.

## Template
Expand the right end; while the window breaks the constraint, shrink from the left; update the answer.

## Well-known problems
- Longest substring without repeating characters
- Minimum window substring
- Maximum sum subarray of size k
