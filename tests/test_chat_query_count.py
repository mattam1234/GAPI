"""get_chat_messages must not run one query per message (THU-477)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import database
from database import ChatMessage, ChatMessageReaction, User


class ChatMessagesQueryCountTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            'sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool
        )
        database.Base.metadata.create_all(bind=self.engine)
        self.db = sessionmaker(bind=self.engine)()
        users = [User(username=f'u{i}', password='x') for i in range(5)]
        self.db.add_all(users)
        self.db.flush()
        msgs = []
        for i in range(50):
            m = ChatMessage(sender_id=users[i % 5].id, room='general', message=f'm{i}')
            if msgs:
                m.reply_to_id = msgs[-1].id
            self.db.add(m)
            self.db.flush()
            msgs.append(m)
            self.db.add(ChatMessageReaction(message_id=m.id, user_id=users[(i + 1) % 5].id, emoji='👍'))
        self.db.commit()
        self.db.expunge_all()  # start with a cold identity map, like a fresh request

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_constant_query_count_and_same_output(self):
        statements = []
        event.listen(self.engine, 'before_cursor_execute',
                     lambda *a, **k: statements.append(a[2]))
        result = database.get_chat_messages(self.db, room='general', limit=50)

        self.assertEqual(len(result), 50)
        self.assertLessEqual(len(statements), 6, statements)

        second = result[1]
        self.assertEqual(second['sender'], 'u1')
        self.assertEqual(second['reply_to']['sender'], 'u0')
        self.assertEqual(second['reactions'], {'👍': [{
            'username': 'u2', 'created_at': second['reactions']['👍'][0]['created_at']}]})
        self.assertEqual(database.get_message_reactions(self.db, second['id']), second['reactions'])


if __name__ == '__main__':
    unittest.main()
