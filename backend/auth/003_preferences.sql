ALTER TABLE account.libraries ADD COLUMN IF NOT EXISTS preferences jsonb NOT NULL DEFAULT '{}';
ALTER TABLE account.libraries ADD COLUMN IF NOT EXISTS revision bigint NOT NULL DEFAULT 0;
ALTER TABLE account.libraries ADD COLUMN IF NOT EXISTS avatar bytea;
ALTER TABLE account.sessions ADD COLUMN IF NOT EXISTS client_info text NOT NULL DEFAULT '';
ALTER TABLE account.sessions ADD COLUMN IF NOT EXISTS last_active timestamptz;
CREATE TABLE IF NOT EXISTS account.notifications (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 library_id uuid NOT NULL REFERENCES account.libraries ON DELETE CASCADE,
 event_key uuid NOT NULL, kind text NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
 seen boolean NOT NULL DEFAULT false, UNIQUE(library_id,event_key)
);
CREATE INDEX IF NOT EXISTS notifications_owner ON account.notifications(library_id,id DESC);

ALTER TABLE account.notifications ADD COLUMN IF NOT EXISTS email_pending boolean NOT NULL DEFAULT false;

CREATE TABLE IF NOT EXISTS account.private_request_keys (
    library_id uuid NOT NULL REFERENCES account.libraries ON DELETE CASCADE,
    request_id uuid NOT NULL,
    expires timestamptz NOT NULL DEFAULT now()+interval '1 hour',
    PRIMARY KEY(library_id,request_id)
);
CREATE INDEX IF NOT EXISTS private_request_expiry ON account.private_request_keys(expires);
