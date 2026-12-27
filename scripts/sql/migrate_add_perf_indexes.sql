-- Migration: add indexes for hot per-user / per-room lookups (THU-477).
-- New installs get these from the models in database.py (create_all);
-- run this once on an existing PostgreSQL database.
--
--   psql "$DATABASE_URL" -f scripts/sql/migrate_add_perf_indexes.sql
--
-- CONCURRENTLY avoids locking writes; it cannot run inside a transaction,
-- so do not wrap this file in BEGIN/COMMIT. Safe to re-run.

-- Library page, pick, stats: WHERE user_id = ?
CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_game_library_cache_user_id
    ON game_library_cache (user_id);

-- Notification bell (polled): WHERE user_id = ? ORDER BY created_at DESC LIMIT 50
CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_notifications_user_id_created_at
    ON notifications (user_id, created_at);

-- Chat history (polled): WHERE room = ? ORDER BY created_at LIMIT n
CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_chat_messages_room_created_at
    ON chat_messages (room, created_at);

-- Friends list: WHERE requester_id = ? OR addressee_id = ?
-- (requester_id is already covered by uq_friendship_pair)
CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_user_friendships_addressee_id
    ON user_friendships (addressee_id);

-- Favorites / ignored lists: WHERE user_id = ?
CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_favorite_games_user_id
    ON favorite_games (user_id);
CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_ignored_games_user_id
    ON ignored_games (user_id);

-- Achievement sync and stats: WHERE user_id = ? AND app_id = ?
CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_achievements_user_id_app_id
    ON achievements (user_id, app_id);

-- Challenges per user: WHERE user_id = ?
CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_challenge_participants_user_id
    ON challenge_participants (user_id);

ANALYZE game_library_cache, notifications, chat_messages, user_friendships,
        favorite_games, ignored_games, achievements, challenge_participants;
