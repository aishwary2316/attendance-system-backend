import time

class TTLCache:
    def __init__(self):
        self._data = {}

    def set(self, key, value, ttl_seconds: int):
        self._data[key] = {"value": value, "expires_at": time.time() + ttl_seconds}

    def get(self, key):
        item = self._data.get(key)
        if not item:
            return None
        if time.time() > item["expires_at"]:
            self._data.pop(key, None)
            return None
        return item["value"]

    def invalidate(self, key=None):
        if key is None:
            self._data.clear()
        else:
            self._data.pop(key, None)

embedding_cache = TTLCache()
group_cache = TTLCache()
session_cache = TTLCache()
permissions_cache = TTLCache()
