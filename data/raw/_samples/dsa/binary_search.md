---
doc_type: dsa
pattern: binary search
topic_tags: [binary search, arrays]
source_url: synthetic
---

# Pattern: binary search (SYNTHETIC SAMPLE)

## When to use
Sorted data, or a monotonic yes/no condition over an answer range.

## Template
Keep lo/hi; check mid; discard the half that cannot contain the answer. O(log n).

## Well-known problems
- Search in rotated sorted array
- Koko eating bananas
- Allocate minimum pages
