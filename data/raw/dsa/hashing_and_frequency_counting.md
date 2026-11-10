---
doc_type: dsa
pattern: hashing and frequency counting
topic_tags: [hashing, arrays, strings]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: hashing and frequency counting

## When to use
- check if seen before
- count occurrences
- group items by a key (anagrams)
- need O(1) lookup instead of nested loops

## Core idea
Store elements, counts or indices in a hash map / set so each lookup is O(1) on average. Choose the key carefully (sorted string for anagrams, complement for two-sum).

## Template (Python)
```python
def two_sum(nums, target):
    index = {}                    # value -> index
    for i, x in enumerate(nums):
        if target - x in index:
            return index[target - x], i
        index[x] = i
    return None
```

## Complexity
O(n) average time, O(n) space.

## Common mistakes
- Assuming hash maps keep order or are O(1) in the worst case (collisions can make them O(n)).
- Using a mutable list as a dict key in Python.

## Well-known practice problems
- Two Sum
- Valid Anagram
- Group Anagrams
- Contains Duplicate
- Longest Consecutive Sequence
- Top K Frequent Elements
- First Unique Character in a String

## Interview questions
- Q: How does a hash map handle collisions? A: Chaining (each bucket holds a list or tree) or open addressing (probe for the next free slot). It resizes when the load factor gets high.
- Q: Longest consecutive sequence in O(n)? A: Put all numbers in a set; start counting only from numbers whose predecessor is not in the set.
