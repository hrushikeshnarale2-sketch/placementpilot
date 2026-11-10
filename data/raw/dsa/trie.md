---
doc_type: dsa
pattern: trie
topic_tags: [tries, strings]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: trie

## When to use
- prefix search / autocomplete
- dictionary of words with wildcard search
- longest common prefix
- word search over many words

## Core idea
A tree where each edge is a character and each node marks whether a word ends there. Insert and search take time proportional to word length, independent of how many words are stored.

## Template (Python)
```python
class Trie:
    def __init__(self):
        self.root = {}
    def insert(self, word):
        node = self.root
        for ch in word:
            node = node.setdefault(ch, {})
        node['$'] = True               # end of word
    def starts_with(self, prefix):
        node = self.root
        for ch in prefix:
            if ch not in node:
                return False
            node = node[ch]
        return True
```

## Complexity
O(L) per insert/search for word length L; O(total characters) space.

## Common mistakes
- Forgetting the end-of-word marker, so prefixes are treated as words.
- Using a trie where a hash set would do (no prefix queries).

## Well-known practice problems
- Implement Trie (Prefix Tree)
- Design Add and Search Words Data Structure
- Word Search II
- Longest Common Prefix
- Replace Words
- Maximum XOR of Two Numbers in an Array

## Interview questions
- Q: Trie vs hash set? A: A hash set answers exact lookups; a trie also answers prefix queries and lists words with a prefix.
- Q: How does a trie help in Word Search II? A: It lets you prune the grid DFS as soon as the current path is not a prefix of any word.
