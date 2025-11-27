from fastapi.testclient import TestClient
import backend_test
from backend import server as server_mod
import sys
import os
from pymongo import MongoClient

# Replace the async Motor DB with a lightweight async shim backed by pymongo
sync_client = MongoClient(os.environ.get('MONGO_URL', 'mongodb://localhost:27017'))
sync_db = sync_client[os.environ.get('DB_NAME', 'skincare_cycle_db')]

class CursorShim:
    def __init__(self, cursor):
        self.cursor = cursor
    def sort(self, *args, **kwargs):
        self.cursor = self.cursor.sort(*args, **kwargs)
        return self
    def limit(self, n):
        self.cursor = self.cursor.limit(n)
        return self
    async def to_list(self, length):
        return list(self.cursor)

class AsyncCollectionShim:
    def __init__(self, coll):
        self.coll = coll
    async def find_one(self, *args, **kwargs):
        return self.coll.find_one(*args, **kwargs)
    async def insert_one(self, doc):
        return self.coll.insert_one(doc)
    async def update_one(self, *args, **kwargs):
        return self.coll.update_one(*args, **kwargs)
    def find(self, *args, **kwargs):
        return CursorShim(self.coll.find(*args, **kwargs))

class AsyncDBShim:
    def __init__(self, db):
        self._db = db
    def __getattr__(self, name):
        return AsyncCollectionShim(self._db[name])

# Apply shim so server endpoints use pymongo underneath (async wrappers)
server_mod.db = AsyncDBShim(sync_db)

client = TestClient(server_mod.app)

class _Resp:
    def __init__(self, r):
        self.status_code = r.status_code
        try:
            self._json = r.json()
        except Exception:
            self._json = None
        self.text = r.text
    def json(self):
        return self._json

def _make_path(url: str) -> str:
    # backend_test uses full URLs with a base like 'http://testserver'.
    # Strip any scheme/host so TestClient gets the path.
    if url.startswith('http://') or url.startswith('https://'):
        # remove scheme://host part
        parts = url.split('/', 3)
        if len(parts) >= 4:
            return '/' + parts[3]
        return '/'
    return url

def _get(url, headers=None, timeout=10):
    path = _make_path(url)
    r = client.get(path, headers=headers)
    return _Resp(r)

def _post(url, json=None, headers=None, timeout=10):
    path = _make_path(url)
    r = client.post(path, json=json, headers=headers)
    return _Resp(r)

def _put(url, json=None, headers=None, timeout=10):
    path = _make_path(url)
    r = client.put(path, json=json, headers=headers)
    return _Resp(r)

# Monkeypatch the requests used in backend_test to route through TestClient
backend_test.requests.get = _get
backend_test.requests.post = _post
backend_test.requests.put = _put

def main():
    tester = backend_test.SkincareAPITester(base_url='http://testserver')
    return tester.run_all_tests()

if __name__ == '__main__':
    sys.exit(main())
