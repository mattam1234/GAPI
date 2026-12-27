"""get_app_friends(_with_platforms) must not run one query per friend (THU-477)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import database
from database import User, UserFriendship


class AppFriendsQueryCountTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            'sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool
        )
        database.Base.metadata.create_all(bind=self.engine)
        self.db = sessionmaker(bind=self.engine)()
        me = User(username='me', password='x')
        others = [User(username=f'f{i}', password='x', steam_id=f'S{i}') for i in range(30)]
        self.db.add_all([me, *others])
        self.db.flush()
        for i, o in enumerate(others):
            if i % 3 == 0:    # accepted, I asked
                self.db.add(UserFriendship(requester_id=me.id, addressee_id=o.id, status='accepted'))
            elif i % 3 == 1:  # pending, I asked
                self.db.add(UserFriendship(requester_id=me.id, addressee_id=o.id, status='pending'))
            else:             # pending, they asked
                self.db.add(UserFriendship(requester_id=o.id, addressee_id=me.id, status='pending'))
        self.db.commit()
        self.db.expunge_all()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_constant_query_count_and_same_output(self):
        statements = []
        event.listen(self.engine, 'before_cursor_execute',
                     lambda *a, **k: statements.append(a[2]))
        result = database.get_app_friends_with_platforms(self.db, 'me')

        self.assertLessEqual(len(statements), 4, statements)
        self.assertEqual(len(result['friends']), 10)
        self.assertEqual(len(result['sent']), 10)
        self.assertEqual(len(result['received']), 10)
        f0 = next(f for f in result['friends'] if f['username'] == 'f0')
        self.assertEqual(f0['steam_id'], 'S0')
        self.assertFalse(f0['is_online'])
        self.assertEqual(result['received'][0]['requester'], result['received'][0]['username'])


if __name__ == '__main__':
    unittest.main()
