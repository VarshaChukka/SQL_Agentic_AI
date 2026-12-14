CREATE SCHEMA IF NOT EXISTS account;
REVOKE ALL ON SCHEMA account FROM PUBLIC;

CREATE TABLE IF NOT EXISTS account.users (
    id uuid PRIMARY KEY, name text NOT NULL, password_hash text,
    status text NOT NULL DEFAULT 'active' CHECK (status IN ('active','disabled')),
    created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS account.identities (
    kind text NOT NULL CHECK (kind IN ('email','phone','google')), value text NOT NULL,
    user_id uuid NOT NULL REFERENCES account.users ON DELETE CASCADE,
    verified_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(kind,value), UNIQUE(user_id,kind)
);
CREATE TABLE IF NOT EXISTS account.sessions (
    id uuid PRIMARY KEY, user_id uuid REFERENCES account.users ON DELETE CASCADE,
    access_hash bytea UNIQUE NOT NULL, access_until timestamptz NOT NULL,
    expires timestamptz NOT NULL, persistent boolean NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(), refreshed_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS sessions_user ON account.sessions(user_id);
CREATE INDEX IF NOT EXISTS sessions_expiry ON account.sessions(expires);
CREATE TABLE IF NOT EXISTS account.refresh_tokens (
    digest bytea PRIMARY KEY, session_id uuid NOT NULL REFERENCES account.sessions ON DELETE CASCADE,
    spent boolean NOT NULL DEFAULT false
);
CREATE INDEX IF NOT EXISTS refresh_family ON account.refresh_tokens(session_id);
CREATE TABLE IF NOT EXISTS account.challenges (
    id uuid PRIMARY KEY, purpose text NOT NULL, kind text NOT NULL, destination text NOT NULL,
    user_id uuid REFERENCES account.users ON DELETE CASCADE, session_id uuid REFERENCES account.sessions ON DELETE CASCADE,
    name text, pending_hash text, digest bytea NOT NULL, attempts int NOT NULL DEFAULT 0,
    expires timestamptz NOT NULL, sent_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS challenge_owner ON account.challenges(user_id);
CREATE INDEX IF NOT EXISTS challenge_session ON account.challenges(session_id);
CREATE INDEX IF NOT EXISTS challenge_expiry ON account.challenges(expires);
CREATE TABLE IF NOT EXISTS account.buckets (
    key bytea PRIMARY KEY, hits int NOT NULL, expires timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS bucket_expiry ON account.buckets(expires);
CREATE TABLE IF NOT EXISTS account.google_nonces (
    digest bytea PRIMARY KEY, expires timestamptz NOT NULL
);
