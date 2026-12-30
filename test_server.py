import tempfile
import unittest
from fastapi.testclient import TestClient
import server


class Library(unittest.TestCase):
    def test_accounts(self):
        client = TestClient(server.app)
        with tempfile.TemporaryDirectory() as folder:
            original = server.database
            self.addCleanup(setattr, server, 'database', original)
            with server.db() as source:
                server.database = folder + '/test.sqlite'
                with server.db() as target:
                    for sql, in source.execute("SELECT sql FROM sqlite_master WHERE type='table'"):
                        target.execute(sql)
            def account(email):
                data = dict(email=email, password='only-for-tests')
                assert client.post('/v1/register', json=data).is_success
                return {'Authorization': 'Bearer '+client.post('/v1/login', json=data).json()['token']}
            a, b = account('a@example.org'), account('b@example.org')
            path = '/v1/library'
            for title in ['Луна', 'луна']:
                assert client.put(path, headers=a, json={'title': title}).json()['titles'] == ['Луна']
            assert client.get(path, headers=b).json()['titles'] == []
            assert client.get(path, headers=a).json()['titles'] == ['Луна']
            client.post('/v1/logout', headers=a)
            assert client.get(path, headers=a).status_code == 401
