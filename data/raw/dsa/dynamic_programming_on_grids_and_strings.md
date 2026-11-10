---
doc_type: dsa
pattern: dynamic programming on grids and strings
topic_tags: [dynamic programming, strings, arrays]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: dynamic programming on grids and strings

## When to use
- two strings compared character by character
- paths in a grid
- edit/convert one string to another
- longest common/palindromic subsequence

## Core idea
Use a 2D table where dp[i][j] is the answer for prefixes s[:i] and t[:j] (or for cell (i, j)). Each cell depends on its neighbours above, left and diagonal.

## Template (Python)
```python
def lcs(a, b):
    m, n = len(a), len(b)
    dp = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            if a[i - 1] == b[j - 1]:
                dp[i][j] = dp[i - 1][j - 1] + 1
            else:
                dp[i][j] = max(dp[i - 1][j], dp[i][j - 1])
    return dp[m][n]
```

## Complexity
O(mn) time; O(mn) space, often reducible to O(n) with rolling rows.

## Common mistakes
- Off-by-one between string index and table index.
- Filling the table in an order where dependencies are not ready yet.

## Well-known practice problems
- Unique Paths
- Minimum Path Sum
- Longest Common Subsequence
- Edit Distance
- Longest Palindromic Subsequence
- Longest Palindromic Substring
- Distinct Subsequences
- Maximal Square

## Interview questions
- Q: Edit distance recurrence? A: If characters match dp[i][j] = dp[i−1][j−1]; else 1 + min(insert dp[i][j−1], delete dp[i−1][j], replace dp[i−1][j−1]).
- Q: Subsequence vs substring? A: A substring is contiguous; a subsequence keeps order but can skip characters.
