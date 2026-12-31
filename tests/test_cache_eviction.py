"""Exercise eviction through public operations, without reading keys to inspect order."""

from collections import OrderedDict
from itertools import product

from boltons.cacheutils import LRI, LRU


def snapshot(cache):
    # Reading each value with cache[key] would refresh LRU entries and count hits.
    return dict(cache.items())


def counters(cache):
    return cache.hit_count, cache.miss_count, cache.soft_miss_count


def test_read_changes_only_lru_eviction():
    for cache_type, survivor in [(LRU, "a"), (LRI, "b")]:
        cache = cache_type(max_size=2)
        cache.update([("a", 1), ("b", 2)])

        assert cache["a"] == 1
        assert cache.get("absent", 0) == 0
        assert "absent" not in cache
        assert counters(cache) == (1, 1, 1)

        cache["c"] = 3
        assert set(cache) == {survivor, "c"}
        assert counters(cache) == (1, 1, 1)


def test_clear_discards_order_but_keeps_statistics():
    for cache_type in (LRU, LRI):
        cache = cache_type(max_size=2)
        cache["a"] = 1
        cache["b"] = 2
        assert cache.get("a") == 1
        assert cache.get("c") is None

        cache.clear()
        assert not cache
        assert counters(cache) == (1, 1, 1)

        cache["b"] = 20
        cache["a"] = 10
        cache["c"] = 30
        assert snapshot(cache) == {"a": 10, "c": 30}
        assert counters(cache) == (1, 1, 1)


def test_on_miss_inserts_once_at_capacity():
    calls = []

    def load(key):
        calls.append(key)
        return key.upper()

    for cache_type in (LRU, LRI):
        calls.clear()
        cache = cache_type(max_size=2, on_miss=load)
        cache["a"] = "A"
        cache["b"] = "B"

        assert cache.get("c") == "C"
        assert cache["c"] == "C"
        assert calls == ["c"]
        assert snapshot(cache) == {"b": "B", "c": "C"}
        assert counters(cache) == (1, 1, 0)


def test_short_eviction_sequences():
    """Compare mixed reads, replacements and removals with an ordered mapping.

    Probing with new keys after each sequence exposes stale eviction order
    even when the cache and reference mapping still have identical items.
    """
    actions = ("read", "overwrite", "remove", "insert", "clear")
    for cache_type, capacity in product((LRU, LRI), (1, 2, 3)):
        for sequence in product(actions, repeat=3):
            cache = cache_type(max_size=capacity)
            expected = OrderedDict()

            def put(key, value):
                cache[key] = value
                expected[key] = value
                expected.move_to_end(key)
                if len(expected) > capacity:
                    expected.popitem(last=False)

            for key in range(capacity):
                put(key, key)

            for i, action in enumerate(sequence):
                if action == "read":
                    assert cache.get(0) == expected.get(0)
                    if cache_type is LRU and 0 in expected:
                        expected.move_to_end(0)
                elif action == "overwrite":
                    put(0, -i - 1)
                elif action == "remove":
                    assert cache.pop(0, None) == expected.pop(0, None)
                elif action == "insert":
                    put(capacity + i, i)
                else:
                    cache.clear()
                    expected.clear()

                assert snapshot(cache) == expected, (cache_type, capacity, sequence, i)

            for probe in range(capacity):
                put(("probe", probe), probe)
                assert snapshot(cache) == expected, (cache_type, capacity, sequence, probe)
