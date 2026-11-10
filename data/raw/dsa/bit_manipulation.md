---
doc_type: dsa
pattern: bit manipulation
topic_tags: [bit manipulation, math]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: bit manipulation

## When to use
- find the single number among pairs
- count set bits
- subsets as bitmasks
- power of two checks

## Core idea
Use XOR (a ^ a = 0), AND masks and shifts to test, set or clear bits. x & (x − 1) clears the lowest set bit; x & −x isolates it.

## Template (Python)
```python
def single_number(nums):
    result = 0
    for x in nums:
        result ^= x        # pairs cancel out
    return result

def count_bits(x):
    count = 0
    while x:
        x &= x - 1         # drop the lowest set bit
        count += 1
    return count
```

## Complexity
O(n) or O(number of bits).

## Common mistakes
- Operator precedence: in C/Java/Python, & binds looser than ==, so add brackets.
- Negative numbers and sign bits differ between languages.

## Well-known practice problems
- Single Number
- Number of 1 Bits
- Counting Bits
- Power of Two
- Missing Number
- Reverse Bits
- Sum of Two Integers
- Subsets (bitmask)

## Interview questions
- Q: How do you check if n is a power of two? A: n > 0 and n & (n − 1) == 0.
- Q: How do you swap two numbers without a temporary? A: a ^= b; b ^= a; a ^= b (works for integers, not for the same variable).
