-- 校园失物招领系统 · 数据库结构（SQLite）
-- 与 docs/03-架构与工程设计 第 4 节数据契约保持一致

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  student_no    TEXT NOT NULL UNIQUE,
  name          TEXT NOT NULL,
  password_hash TEXT NOT NULL,
  role          TEXT NOT NULL DEFAULT 'student' CHECK (role IN ('student', 'admin')),
  status        TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'banned')),
  created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS items (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id     INTEGER NOT NULL REFERENCES users(id),
  kind        TEXT NOT NULL CHECK (kind IN ('lost', 'found')),
  title       TEXT NOT NULL,
  category    TEXT NOT NULL,
  campus      TEXT NOT NULL,
  place       TEXT NOT NULL,
  happened_at TEXT NOT NULL,
  description TEXT NOT NULL,
  contact     TEXT NOT NULL,
  image_path  TEXT,
  status      TEXT NOT NULL DEFAULT 'open'
              CHECK (status IN ('open', 'reserved', 'returned', 'closed', 'removed')),
  prev_status TEXT,
  created_at  TEXT NOT NULL,
  updated_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_items_feed   ON items(status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_items_filter ON items(kind, category, campus, happened_at);
CREATE INDEX IF NOT EXISTS idx_items_user   ON items(user_id);

CREATE TABLE IF NOT EXISTS claims (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  item_id      INTEGER NOT NULL REFERENCES items(id),
  applicant_id INTEGER NOT NULL REFERENCES users(id),
  message      TEXT NOT NULL,
  contact      TEXT NOT NULL,
  status       TEXT NOT NULL DEFAULT 'pending'
               CHECK (status IN ('pending', 'approved', 'rejected', 'cancelled')),
  created_at   TEXT NOT NULL,
  handled_at   TEXT,
  handler_id   INTEGER REFERENCES users(id),
  handle_note  TEXT
);

CREATE INDEX IF NOT EXISTS idx_claims_item  ON claims(item_id, status);
CREATE INDEX IF NOT EXISTS idx_claims_apply ON claims(applicant_id, status);

CREATE TABLE IF NOT EXISTS reports (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  item_id     INTEGER NOT NULL REFERENCES items(id),
  reporter_id INTEGER NOT NULL REFERENCES users(id),
  reason      TEXT NOT NULL,
  detail      TEXT,
  status      TEXT NOT NULL DEFAULT 'pending'
              CHECK (status IN ('pending', 'removed', 'dismissed')),
  created_at  TEXT NOT NULL,
  handled_at  TEXT,
  handler_id  INTEGER REFERENCES users(id),
  handle_note TEXT
);

CREATE INDEX IF NOT EXISTS idx_reports_status ON reports(status, created_at DESC);

CREATE TABLE IF NOT EXISTS audit_logs (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  actor_id    INTEGER REFERENCES users(id),
  action      TEXT NOT NULL,
  target_type TEXT NOT NULL,
  target_id   INTEGER NOT NULL,
  detail      TEXT,
  created_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_audit_target ON audit_logs(target_type, target_id);
