"""Weak-topic formula (Part A9):

    company_freq(t) = share of the company's retrieved questions tagged with t   (0..1)
    solved_norm(t)  = min(solved(t) / BENCHMARK, 1)                               BENCHMARK = 30
    weakness(t)     = company_freq(t) * (1 - solved_norm(t))

A topic is weak when the company asks it often and the student has solved few problems in it.
Only topics that LeetCode/Codeforces can measure are scored; CS theory topics (OS, DBMS, CN, OOPs)
have no solved count, so scoring them would always mark them "weak". They are reported separately.
"""

from app.core.schemas import CodingReport, WeakTopic
from app.core.topics import CANONICAL_TOPICS

BENCHMARK = 30
THEORY_TOPICS = {"oops", "os", "dbms", "cn"}
MEASURABLE_TOPICS = [t for t in CANONICAL_TOPICS if t not in THEORY_TOPICS]

# Well-known problem names (titles only, no statements) to suggest per topic.
PRACTICE: dict[str, list[str]] = {
    "arrays": ["Two Sum", "Best Time to Buy and Sell Stock", "Product of Array Except Self"],
    "strings": ["Longest Palindromic Substring", "Valid Anagram", "String to Integer (atoi)"],
    "hashing": ["Group Anagrams", "Longest Consecutive Sequence", "Subarray Sum Equals K"],
    "two pointers": ["3Sum", "Container With Most Water", "Trapping Rain Water"],
    "sliding window": ["Longest Substring Without Repeating Characters", "Minimum Window Substring", "Sliding Window Maximum"],
    "stack/queue": ["Valid Parentheses", "Next Greater Element I", "Largest Rectangle in Histogram"],
    "linked list": ["Reverse Linked List", "Linked List Cycle", "Merge k Sorted Lists"],
    "trees": ["Binary Tree Level Order Traversal", "Lowest Common Ancestor of a Binary Tree", "Diameter of Binary Tree"],
    "bst": ["Validate Binary Search Tree", "Kth Smallest Element in a BST", "Delete Node in a BST"],
    "heaps": ["Kth Largest Element in an Array", "Top K Frequent Elements", "Find Median from Data Stream"],
    "graphs": ["Course Schedule", "Clone Graph", "Number of Provinces"],
    "bfs/dfs": ["Number of Islands", "Rotting Oranges", "Word Ladder"],
    "shortest path": ["Network Delay Time", "Cheapest Flights Within K Stops", "Path With Minimum Effort"],
    "union find": ["Redundant Connection", "Accounts Merge", "Number of Operations to Make Network Connected"],
    "greedy": ["Jump Game", "Gas Station", "Non-overlapping Intervals"],
    "binary search": ["Search in Rotated Sorted Array", "Koko Eating Bananas", "Median of Two Sorted Arrays"],
    "recursion/backtracking": ["Subsets", "Permutations", "N-Queens"],
    "dynamic programming": ["Climbing Stairs", "Longest Increasing Subsequence", "Coin Change"],
    "bit manipulation": ["Single Number", "Counting Bits", "Sum of Two Integers"],
    "math": ["Pow(x, n)", "Count Primes", "Excel Sheet Column Number"],
    "sorting": ["Merge Intervals", "Sort Colors", "Largest Number"],
    "tries": ["Implement Trie (Prefix Tree)", "Word Search II", "Design Add and Search Words Data Structure"],
    "segment tree": ["Range Sum Query - Mutable", "Count of Smaller Numbers After Self", "My Calendar III"],
    "sql": ["Second Highest Salary", "Department Top Three Salaries", "Rank Scores"],
}


def solved_counts(leetcode: dict | None, codeforces: dict | None) -> dict[str, int]:
    """Canonical topic -> problems solved, summed over both platforms."""
    out: dict[str, int] = {}
    for stats in (leetcode, codeforces):
        if stats and "error" not in stats:
            for topic, n in (stats.get("by_topic") or {}).items():
                out[topic] = out.get(topic, 0) + int(n)
    return out


def company_frequency(questions: list[dict]) -> dict[str, float]:
    """Share of questions that carry each topic tag."""
    if not questions:
        return {}
    counts: dict[str, int] = {}
    for q in questions:
        for t in set(q.get("topic_tags") or []):
            counts[t] = counts.get(t, 0) + 1
    return {t: n / len(questions) for t, n in counts.items()}


def compute_weak_topics(company_questions: list[dict], leetcode: dict | None = None, codeforces: dict | None = None,
                        target_company: str | None = None, benchmark: int = BENCHMARK, top_n: int = 5) -> CodingReport:
    """Apply the formula and build the CodingReport."""
    freq = company_frequency(company_questions)
    solved = solved_counts(leetcode, codeforces)
    weak: list[WeakTopic] = []
    for t in MEASURABLE_TOPICS:
        f = freq.get(t, 0.0)
        if f == 0:
            continue
        s = solved.get(t, 0)
        w = f * (1 - min(s / benchmark, 1))
        if w > 0:
            weak.append(WeakTopic(topic=t, company_freq=round(f, 3), solved=s, weakness=round(w, 3),
                                  reason=f"{target_company or 'The company'} tags {f:.0%} of its questions with {t}, "
                                         f"and you have solved {s} of the {benchmark}-problem benchmark."))
    weak.sort(key=lambda w: (-w.weakness, w.topic))
    strong = sorted((t for t, n in solved.items() if n >= benchmark), key=lambda t: -solved[t])
    theory = sorted((t for t in THEORY_TOPICS if freq.get(t)), key=lambda t: -freq[t])
    recs = [f"{w.topic}: practise " + ", ".join(PRACTICE.get(w.topic, [])) for w in weak[:top_n]]
    if theory:
        recs.append("Revise CS theory the company asks: " + ", ".join(f"{t} ({freq[t]:.0%})" for t in theory) + ".")
    return CodingReport(leetcode=leetcode, codeforces=codeforces, weak_topics=weak[:top_n], strong_topics=strong,
                        target_company=target_company, recommendations=recs)
