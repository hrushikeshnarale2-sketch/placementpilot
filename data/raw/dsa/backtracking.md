---
doc_type: dsa
pattern: backtracking
topic_tags: [recursion/backtracking]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: backtracking

## When to use
- generate all subsets, permutations, combinations
- place items under constraints (N-Queens, Sudoku)
- word search in a grid

## Core idea
Build a solution step by step; at each step try every valid choice, recurse, then undo the choice. Prune branches that cannot lead to a valid answer.

## Template (Python)
```python
def subsets(nums):
    result, path = [], []
    def backtrack(start):
        result.append(path[:])
        for i in range(start, len(nums)):
            path.append(nums[i])      # choose
            backtrack(i + 1)          # explore
            path.pop()                # un-choose
    backtrack(0)
    return result
```

## Complexity
Exponential: O(2^n) subsets, O(n!) permutations, times the cost of copying each answer.

## Common mistakes
- Appending path itself instead of a copy.
- Not sorting and skipping duplicates when the input has repeated values.

## Well-known practice problems
- Subsets
- Subsets II
- Permutations
- Combination Sum
- Letter Combinations of a Phone Number
- Palindrome Partitioning
- Word Search
- N-Queens
- Sudoku Solver

## Interview questions
- Q: Recursion vs backtracking? A: Backtracking is recursion that explores choices and explicitly undoes them, abandoning paths early when constraints fail.
- Q: How do you avoid duplicate subsets? A: Sort the input and skip nums[i] when i > start and nums[i] == nums[i−1].
