from lru import LRUCache


def test_lru_eviction_order():
    cache = LRUCache(2)
    cache.put(1, 10)
    cache.put(2, 20)
    assert cache.get(1) == 10  # 1 is now most recently used
    cache.put(3, 30)           # should evict key 2
    assert cache.get(2) == -1
    assert cache.get(3) == 30


def test_lru_overwrite():
    cache = LRUCache(2)
    cache.put(1, 1)
    cache.put(1, 100)
    assert cache.get(1) == 100
