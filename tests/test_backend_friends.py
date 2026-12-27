#!/usr/bin/env python3
"""
Tests for the migrated friends domain (backend/routers/friends.py).

Run with:
    python -m pytest tests/test_backend_friends.py
"""
import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient

import gapi
import gapi_gui
from backend.main import app


def _session_cookie(username):
    serializer = gapi_gui.app.session_interface.get_signing_serializer(gapi_gui.app)
    return serializer.dumps({'username': username})


class BackendFriendsTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.client.cookies.set('session', _session_cookie('alice'))

    def test_requires_login(self):
        self.assertEqual(TestClient(app).get('/api/friends').status_code, 401)

    # --- Steam GET -------------------------------------------------------

    def test_no_steam_id_503(self):
        with patch.object(gapi_gui.user_manager, 'get_user_ids', return_value={}):
            resp = self.client.get('/api/friends')
        self.assertEqual(resp.status_code, 503)
        self.assertIn('Steam ID', resp.json()['error'])

    def test_no_steam_client_503(self):
        with patch.object(gapi_gui.user_manager, 'get_user_ids',
                          return_value={'steam_id': '765'}), \
             patch.object(gapi, 'is_placeholder_value', return_value=False), \
             patch.object(gapi_gui, 'ensure_picker_initialized',
                          return_value=SimpleNamespace(steam_client=None)):
            resp = self.client.get('/api/friends')
        self.assertEqual(resp.status_code, 503)

    def test_recently_played_fetched_in_parallel_and_cached(self):
        import time as _time
        from backend.routers import friends as friends_router
        friends_router._RECENT_CACHE.clear()
        calls = []

        def slow_recent(fid, count=5):
            calls.append(fid)
            _time.sleep(0.05)  # simulated Steam latency
            return [{'appid': int(fid), 'name': f'G{fid}'}]

        steam = gapi.SteamAPIClient.__new__(gapi.SteamAPIClient)
        ids = [str(i) for i in range(40)]
        steam.get_friend_list = lambda sid: [{'steamid': i} for i in ids]
        steam.get_player_summaries = lambda fids: []
        steam.get_recently_played = slow_recent
        picker = SimpleNamespace(steam_client=steam)
        with patch.object(gapi_gui.user_manager, 'get_user_ids',
                          return_value={'steam_id': '765'}), \
             patch.object(gapi, 'is_placeholder_value', return_value=False), \
             patch.object(gapi_gui, 'ensure_picker_initialized', return_value=picker):
            start = _time.monotonic()
            first = self.client.get('/api/friends').json()['friends']
            elapsed = _time.monotonic() - start
            second = self.client.get('/api/friends').json()['friends']
        friends_router._RECENT_CACHE.clear()

        self.assertLess(elapsed, 40 * 0.05 / 2)  # sequential would be >= 2.0 s
        self.assertEqual(len(calls), 40)  # second request served from cache
        by_id = {f['steamid']: f for f in first}
        self.assertEqual(by_id['7']['recently_played'][0]['name'], 'G7')
        self.assertEqual(first, second)

    def test_friends_list_sorted(self):
        steam = gapi.SteamAPIClient.__new__(gapi.SteamAPIClient)
        steam.get_friend_list = lambda sid: [{'steamid': '1'}, {'steamid': '2'}]
        steam.get_player_summaries = lambda ids: [
            {'steamid': '1', 'personaname': 'Offline', 'personastate': 0},
            {'steamid': '2', 'personaname': 'InGame', 'personastate': 1,
             'gameextrainfo': 'Portal 2', 'gameid': '620'},
        ]
        steam.get_recently_played = lambda fid, count=5: []
        picker = SimpleNamespace(steam_client=steam)
        with patch.object(gapi_gui.user_manager, 'get_user_ids',
                          return_value={'steam_id': '765'}), \
             patch.object(gapi, 'is_placeholder_value', return_value=False), \
             patch.object(gapi_gui, 'ensure_picker_initialized', return_value=picker):
            resp = self.client.get('/api/friends')
        self.assertEqual(resp.status_code, 200)
        friends = resp.json()['friends']
        # in-game sorts first
        self.assertEqual(friends[0]['personaname'], 'InGame')
        self.assertEqual(friends[0]['current_game'], 'Portal 2')

    # --- placeholder add/remove/follow ----------------------------------

    def test_add_requires_username(self):
        resp = self.client.post('/api/friends/add', json={})
        self.assertEqual(resp.status_code, 400)

    def test_add_self_rejected(self):
        resp = self.client.post('/api/friends/add', json={'username': 'alice'})
        self.assertEqual(resp.status_code, 400)

    def test_add_success(self):
        resp = self.client.post('/api/friends/add', json={'username': 'bob'})
        self.assertEqual(resp.status_code, 200)
        self.assertIn('bob', resp.json()['message'])

    def test_remove(self):
        resp = self.client.delete('/api/friends/bob')
        self.assertEqual(resp.status_code, 200)
        self.assertIn('Removed bob', resp.json()['message'])

    def test_unfollow(self):
        resp = self.client.delete('/api/friends/follow/bob')
        self.assertEqual(resp.status_code, 200)
        self.assertIn('Unfollowed bob', resp.json()['message'])


if __name__ == '__main__':
    unittest.main()
