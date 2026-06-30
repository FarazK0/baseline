import pytest
from cache import LRUCache


def test_get_missing_key_returns_minus_one():
    cache = LRUCache(2)
    assert cache.get(1) == -1


def test_put_and_get():
    cache = LRUCache(2)
    cache.put(1, 10)
    assert cache.get(1) == 10


def test_update_existing_key():
    cache = LRUCache(2)
    cache.put(1, 10)
    cache.put(1, 99)
    assert cache.get(1) == 99


def test_capacity_evicts_lru():
    cache = LRUCache(2)
    cache.put(1, 10)
    cache.put(2, 20)
    cache.put(3, 30)   # should evict key 1 (least recently used)
    assert cache.get(1) == -1
    assert cache.get(2) == 20
    assert cache.get(3) == 30


def test_get_updates_recency():
    cache = LRUCache(2)
    cache.put(1, 10)
    cache.put(2, 20)
    cache.get(1)       # 1 is now most recently used
    cache.put(3, 30)   # should evict key 2, not key 1
    assert cache.get(1) == 10
    assert cache.get(2) == -1
    assert cache.get(3) == 30


def test_capacity_one():
    cache = LRUCache(1)
    cache.put(1, 10)
    cache.put(2, 20)
    assert cache.get(1) == -1
    assert cache.get(2) == 20
