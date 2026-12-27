"""DM conversation list and platform filter options use batched queries (THU-477)."""
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import database
import gapi_gui
from database import DirectMessage, GameLibraryCache, User


class _DbCase(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            'sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool
        )
        database.Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        self.statements = []

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def count_queries(self):
        event.listen(self.engine, 'before_cursor_execute',
                     lambda *a, **k: self.statements.append(a[2]))


class DmConversationsTest(_DbCase):
    def test_constant_query_count(self):
        me = User(username='me', password='x')
        others = [User(username=f'p{i}', password='x') for i in range(20)]
        self.db.add_all([me, *others])
        self.db.flush()
        for i, o in enumerate(others):
            self.db.add(DirectMessage(sender_id=me.id, recipient_id=o.id, message=f'hi {i}'))
            self.db.add(DirectMessage(sender_id=o.id, recipient_id=me.id, message=f'yo {i}'))
        self.db.commit()
        self.db.expunge_all()

        self.count_queries()
        convs = database.get_dm_conversations(self.db, 'me')
        self.assertEqual(len(convs), 20)
        self.assertEqual({c['username'] for c in convs}, {f'p{i}' for i in range(20)})
        self.assertLessEqual(len(self.statements), 3, self.statements)


class PlatformOptionsTest(_DbCase):
    def test_only_requested_users_and_distinct_platforms(self):
        alice = User(username='alice', password='x', steam_id='S1')
        bob = User(username='bob', password='x', gog_id='G1')
        carol = User(username='carol', password='x', epic_id='E1')  # not requested
        self.db.add_all([alice, bob, carol])
        self.db.flush()
        for i in range(50):
            self.db.add(GameLibraryCache(user_id=alice.id, app_id=str(i), platform='Steam'))
        self.db.add(GameLibraryCache(user_id=bob.id, app_id='x', platform='switch'))
        self.db.add(GameLibraryCache(user_id=carol.id, app_id='y', platform='xbox'))
        self.db.commit()

        self.count_queries()
        with patch.object(gapi_gui, 'DB_AVAILABLE', True), \
             patch.object(gapi_gui, 'ensure_db_available', return_value=True), \
             patch.object(gapi_gui.database, 'SessionLocal', self.Session):
            result = gapi_gui._collect_available_platforms(['alice', 'bob', 'nobody'])
        self.assertEqual(result, ['steam', 'gog', 'switch'])
        self.assertLessEqual(len(self.statements), 2, self.statements)


if __name__ == '__main__':
    unittest.main()
