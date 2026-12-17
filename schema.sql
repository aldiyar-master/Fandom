-- Fandom: структура PostgreSQL. Повторный запуск не удаляет данные.
BEGIN;
CREATE TABLE IF NOT EXISTS roles (
 id SERIAL PRIMARY KEY, name VARCHAR(30) UNIQUE NOT NULL
);
INSERT INTO roles(name) VALUES ('user'),('creator'),('moderator'),('admin')
ON CONFLICT (name) DO NOTHING;
CREATE TABLE IF NOT EXISTS users (
 id SERIAL PRIMARY KEY, username VARCHAR(50) UNIQUE NOT NULL,
 email VARCHAR(255) UNIQUE NOT NULL, password_hash TEXT NOT NULL,
 role_id INT NOT NULL REFERENCES roles(id), is_banned BOOLEAN NOT NULL DEFAULT FALSE,
 created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 token_version INT NOT NULL DEFAULT 0,
 email_verified BOOLEAN NOT NULL DEFAULT FALSE,
 verify_hash TEXT, verify_until TIMESTAMPTZ, verify_sent_at TIMESTAMPTZ,
 invited BOOLEAN NOT NULL DEFAULT FALSE
);
-- Обновление существующей БД этапа 6: аккаунты нужно подтвердить через /resend.
ALTER TABLE users ADD COLUMN IF NOT EXISTS token_version INT NOT NULL DEFAULT 0;
ALTER TABLE users ADD COLUMN IF NOT EXISTS email_verified BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE users ADD COLUMN IF NOT EXISTS verify_hash TEXT;
ALTER TABLE users ADD COLUMN IF NOT EXISTS verify_until TIMESTAMPTZ;
ALTER TABLE users ADD COLUMN IF NOT EXISTS verify_sent_at TIMESTAMPTZ;
ALTER TABLE users ADD COLUMN IF NOT EXISTS invited BOOLEAN NOT NULL DEFAULT FALSE;
-- FALSE: обычная автоматическая роль. TRUE: решение администратора имеет приоритет.
ALTER TABLE users ADD COLUMN IF NOT EXISTS role_manually_set BOOLEAN NOT NULL DEFAULT FALSE;
CREATE UNIQUE INDEX IF NOT EXISTS users_email_lower_uq ON users(lower(email));
CREATE UNIQUE INDEX IF NOT EXISTS users_username_lower_uq ON users(lower(username));
CREATE UNIQUE INDEX IF NOT EXISTS users_verify_hash_uq ON users(verify_hash) WHERE verify_hash IS NOT NULL;
CREATE TABLE IF NOT EXISTS fandoms (
 id SERIAL PRIMARY KEY, name VARCHAR(100) UNIQUE NOT NULL,
 category VARCHAR(100) NOT NULL, members INT NOT NULL DEFAULT 0 CHECK(members >= 0),
 description TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT now(), image_path TEXT, image_source TEXT
);
ALTER TABLE fandoms ADD COLUMN IF NOT EXISTS image_path TEXT;
ALTER TABLE fandoms ADD COLUMN IF NOT EXISTS image_source TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS fandoms_name_lower_uq ON fandoms(lower(name));
CREATE TABLE IF NOT EXISTS fandom_members (
 id SERIAL PRIMARY KEY, user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 fandom_id INT NOT NULL REFERENCES fandoms(id) ON DELETE CASCADE,
 joined_at TIMESTAMPTZ DEFAULT now() NOT NULL, UNIQUE(user_id,fandom_id)
);
CREATE TABLE IF NOT EXISTS threads (
 id SERIAL PRIMARY KEY, fandom_id INT NOT NULL REFERENCES fandoms(id) ON DELETE CASCADE,
 author_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 title VARCHAR(200) NOT NULL, content TEXT NOT NULL, is_locked BOOLEAN NOT NULL DEFAULT FALSE,
 created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS comments (
 id SERIAL PRIMARY KEY, thread_id INT NOT NULL REFERENCES threads(id) ON DELETE CASCADE,
 author_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE, content TEXT NOT NULL,
 created_at TIMESTAMPTZ NOT NULL DEFAULT now(), is_edited BOOLEAN NOT NULL DEFAULT FALSE
);
CREATE TABLE IF NOT EXISTS artworks (
 id SERIAL PRIMARY KEY, author_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 fandom_id INT NOT NULL REFERENCES fandoms(id) ON DELETE CASCADE,
 title VARCHAR(150) NOT NULL, description TEXT, image_path TEXT NOT NULL,
 created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS chat_messages (
 id SERIAL PRIMARY KEY, fandom_id INT NOT NULL REFERENCES fandoms(id) ON DELETE CASCADE,
 author_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 artwork_id INT REFERENCES artworks(id) ON DELETE SET NULL, content TEXT,
 created_at TIMESTAMPTZ NOT NULL DEFAULT now(), is_edited BOOLEAN NOT NULL DEFAULT FALSE,
 CHECK ((content IS NOT NULL AND trim(content) <> '') OR artwork_id IS NOT NULL)
);
CREATE TABLE IF NOT EXISTS likes (
 id SERIAL PRIMARY KEY, user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 thread_id INT REFERENCES threads(id) ON DELETE CASCADE, comment_id INT REFERENCES comments(id) ON DELETE CASCADE,
 artwork_id INT REFERENCES artworks(id) ON DELETE CASCADE,
 created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 CHECK(num_nonnulls(thread_id,comment_id,artwork_id)=1),
 UNIQUE(user_id,thread_id), UNIQUE(user_id,comment_id), UNIQUE(user_id,artwork_id)
);
CREATE TABLE IF NOT EXISTS reports (
 id SERIAL PRIMARY KEY, reporter_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 reported_user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 thread_id INT REFERENCES threads(id) ON DELETE SET NULL,
 comment_id INT REFERENCES comments(id) ON DELETE SET NULL,
 artwork_id INT REFERENCES artworks(id) ON DELETE SET NULL,
 message_id INT REFERENCES chat_messages(id) ON DELETE SET NULL,
 reason TEXT NOT NULL, status VARCHAR(20) NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','resolved','rejected')),
 reviewed_by INT REFERENCES users(id) ON DELETE SET NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 reviewed_at TIMESTAMPTZ, CHECK(num_nonnulls(thread_id,comment_id,artwork_id,message_id)<=1)
);
CREATE TABLE IF NOT EXISTS bans (
 id SERIAL PRIMARY KEY, user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 banned_by INT REFERENCES users(id) ON DELETE SET NULL, reason TEXT NOT NULL,
 created_at TIMESTAMPTZ NOT NULL DEFAULT now(), expires_at TIMESTAMPTZ,
 is_active BOOLEAN NOT NULL DEFAULT TRUE, CHECK(expires_at IS NULL OR expires_at>created_at)
);
CREATE INDEX IF NOT EXISTS threads_fandom_idx ON threads(fandom_id);
CREATE INDEX IF NOT EXISTS comments_thread_idx ON comments(thread_id);
CREATE INDEX IF NOT EXISTS messages_fandom_idx ON chat_messages(fandom_id,id);
CREATE INDEX IF NOT EXISTS artworks_fandom_idx ON artworks(fandom_id);
COMMIT;
