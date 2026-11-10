---
doc_type: dsa
pattern: intervals
topic_tags: [sorting, greedy, arrays]
source_url: https://www.techinterviewhandbook.org/algorithms/study-cheatsheet/
contributor: 'PlacementPilot (original summary; further reading Tech Interview Handbook, MIT licence, and Open Data Structures, CC BY)'
---

# DSA pattern: intervals

## When to use
- list of [start, end] ranges
- merge overlaps
- meeting rooms
- insert an interval

## Core idea
Sort intervals by start (or end) so overlaps become adjacent; then sweep once, merging or counting. For 'minimum rooms', sort start and end times separately or use a min-heap of end times.

## Template (Python)
```python
def merge(intervals):
    intervals.sort(key=lambda iv: iv[0])
    merged = []
    for start, end in intervals:
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return merged
```

## Complexity
O(n log n) for sorting, O(n) sweep.

## Common mistakes
- Deciding whether touching intervals ([1,2] and [2,3]) overlap; read the problem.
- Sorting by end when the problem needs start (or vice versa).

## Well-known practice problems
- Merge Intervals
- Insert Interval
- Non-overlapping Intervals
- Meeting Rooms II
- Minimum Number of Arrows to Burst Balloons
- Interval List Intersections

## Interview questions
- Q: Why sort by end time for activity selection? A: Picking the interval that finishes first leaves the most room for the rest; this greedy choice is provably optimal.
- Q: How many meeting rooms are needed? A: The maximum number of overlapping meetings: sweep sorted starts and ends, or keep a min-heap of end times.
