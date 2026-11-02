"""Canonical topic list and mappings from LeetCode / Codeforces tag names.

Everything that compares topics (weak-topic formula, RAG topic filters, plan
allocation) uses these canonical names, so "Depth-First Search" on LeetCode and
"dfs and similar" on Codeforces both count as "bfs/dfs".
"""

import re

CANONICAL_TOPICS: list[str] = [
    "arrays", "strings", "hashing", "two pointers", "sliding window", "stack/queue",
    "linked list", "trees", "bst", "heaps", "graphs", "bfs/dfs", "shortest path",
    "union find", "greedy", "binary search", "recursion/backtracking",
    "dynamic programming", "bit manipulation", "math", "sorting", "tries",
    "segment tree", "sql", "oops", "os", "dbms", "cn",
]

# Non-DSA tags used in interview experiences (HR rounds, aptitude etc.).
EXTRA_TAGS: list[str] = [
    "behavioural", "hr", "aptitude", "system design", "projects", "puzzles",
    "machine learning", "programming basics", "debugging", "concurrency",
]

ALL_TAGS: set[str] = set(CANONICAL_TOPICS) | set(EXTRA_TAGS)

# LeetCode tagName (lower-cased) -> canonical topic.
LEETCODE_TAG_MAP: dict[str, str] = {
    "array": "arrays", "matrix": "arrays", "prefix sum": "arrays", "simulation": "arrays",
    "string": "strings", "string matching": "strings",
    "hash table": "hashing", "counting": "hashing",
    "two pointers": "two pointers",
    "sliding window": "sliding window",
    "stack": "stack/queue", "queue": "stack/queue", "monotonic stack": "stack/queue",
    "monotonic queue": "stack/queue",
    "linked list": "linked list", "doubly-linked list": "linked list",
    "tree": "trees", "binary tree": "trees",
    "binary search tree": "bst",
    "heap (priority queue)": "heaps",
    "graph": "graphs", "topological sort": "graphs",
    "depth-first search": "bfs/dfs", "breadth-first search": "bfs/dfs",
    "shortest path": "shortest path",
    "union find": "union find",
    "greedy": "greedy",
    "binary search": "binary search",
    "recursion": "recursion/backtracking", "backtracking": "recursion/backtracking",
    "divide and conquer": "recursion/backtracking",
    "dynamic programming": "dynamic programming", "memoization": "dynamic programming",
    "bit manipulation": "bit manipulation", "bitmask": "bit manipulation",
    "math": "math", "number theory": "math", "combinatorics": "math", "geometry": "math",
    "sorting": "sorting", "merge sort": "sorting", "counting sort": "sorting",
    "trie": "tries",
    "segment tree": "segment tree", "binary indexed tree": "segment tree",
    "database": "sql",
}

# Codeforces problem tag -> canonical topic.
CODEFORCES_TAG_MAP: dict[str, str] = {
    "implementation": "arrays", "brute force": "arrays",
    "strings": "strings", "hashing": "hashing",
    "two pointers": "two pointers",
    "data structures": "stack/queue",
    "trees": "trees",
    "graphs": "graphs", "dfs and similar": "bfs/dfs",
    "shortest paths": "shortest path",
    "dsu": "union find",
    "greedy": "greedy",
    "binary search": "binary search",
    "divide and conquer": "recursion/backtracking",
    "dp": "dynamic programming",
    "bitmasks": "bit manipulation",
    "math": "math", "number theory": "math", "combinatorics": "math", "geometry": "math",
    "probabilities": "math",
    "sortings": "sorting",
}

# Free-text aliases (used for front-matter tags and user queries).
TOPIC_ALIASES: dict[str, str] = {
    "array": "arrays", "string": "strings", "hashmap": "hashing", "hash map": "hashing",
    "stack": "stack/queue", "queue": "stack/queue", "stacks": "stack/queue",
    "linked lists": "linked list", "tree": "trees", "binary tree": "trees",
    "binary search tree": "bst", "heap": "heaps", "priority queue": "heaps",
    "graph": "graphs", "bfs": "bfs/dfs", "dfs": "bfs/dfs", "dijkstra": "shortest path",
    "dsu": "union find", "disjoint set": "union find", "recursion": "recursion/backtracking",
    "backtracking": "recursion/backtracking", "dp": "dynamic programming",
    "bits": "bit manipulation", "trie": "tries", "oop": "oops", "oops concepts": "oops",
    "operating systems": "os", "operating system": "os", "computer networks": "cn",
    "networks": "cn", "networking": "cn", "behavioral": "behavioural",
}


def normalize_topic(tag: str) -> str | None:
    """Map any tag spelling to a known tag, or None if it is not recognised."""
    t = re.sub(r"\s+", " ", tag.strip().lower())
    if t in ALL_TAGS:
        return t
    for mapping in (TOPIC_ALIASES, LEETCODE_TAG_MAP, CODEFORCES_TAG_MAP):
        if t in mapping:
            return mapping[t]
    return None


def map_tag_counts(counts: dict[str, int], source: str) -> dict[str, int]:
    """Convert platform tag counts ({"Hash Table": 12}) to canonical topic counts.

    Several platform tags can map to one topic; their counts are summed. This
    over-counts problems with two mapped tags, which is fine for a rough signal.
    """
    mapping = LEETCODE_TAG_MAP if source == "leetcode" else CODEFORCES_TAG_MAP
    out: dict[str, int] = {}
    for tag, n in counts.items():
        topic = mapping.get(tag.strip().lower())
        if topic:
            out[topic] = out.get(topic, 0) + n
    return out
