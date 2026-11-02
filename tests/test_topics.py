"""Tests for canonical topic mapping."""

from app.core.topics import CANONICAL_TOPICS, map_tag_counts, normalize_topic


def test_normalize_aliases():
    assert normalize_topic("DP") == "dynamic programming"
    assert normalize_topic("Depth-First Search") == "bfs/dfs"
    assert normalize_topic(" dfs and similar ") == "bfs/dfs"
    assert normalize_topic("behavioral") == "behavioural"
    assert normalize_topic("unknown thing") is None


def test_map_leetcode_counts_sums_duplicates():
    counts = {"Stack": 5, "Monotonic Stack": 2, "Array": 10, "Weird Tag": 3}
    assert map_tag_counts(counts, "leetcode") == {"stack/queue": 7, "arrays": 10}


def test_map_codeforces_counts():
    assert map_tag_counts({"dp": 4, "dsu": 1}, "codeforces") == {"dynamic programming": 4, "union find": 1}


def test_all_mapped_targets_are_canonical():
    from app.core import topics

    for m in (topics.LEETCODE_TAG_MAP, topics.CODEFORCES_TAG_MAP, topics.TOPIC_ALIASES):
        assert set(m.values()) <= topics.ALL_TAGS
    assert len(CANONICAL_TOPICS) == 28
