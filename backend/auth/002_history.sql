CREATE TABLE IF NOT EXISTS account.libraries (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid UNIQUE REFERENCES account.users ON DELETE CASCADE,
    guest_session uuid UNIQUE REFERENCES account.sessions ON DELETE CASCADE,
    expires timestamptz,
    CHECK ((user_id IS NULL) <> (guest_session IS NULL)),
    CHECK ((expires IS NULL) = (guest_session IS NULL))
);
CREATE INDEX IF NOT EXISTS libraries_expiry ON account.libraries(expires);
CREATE TABLE IF NOT EXISTS account.query_history (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    library_id uuid NOT NULL REFERENCES account.libraries ON DELETE CASCADE,
    request_id uuid NOT NULL, mode text NOT NULL CHECK(mode IN ('query','debug','optimize','explain','nl_to_sql','auto')),
    original_sql text NOT NULL, user_input text NOT NULL, final_sql text NOT NULL DEFAULT '',
    status text NOT NULL CHECK(status IN ('running','success','error','blocked')),
    created_at timestamptz NOT NULL DEFAULT now(), elapsed_ms double precision,
    snapshot jsonb NOT NULL DEFAULT '{}', UNIQUE(library_id,request_id)
);
CREATE INDEX IF NOT EXISTS history_owner_time ON account.query_history(library_id,created_at DESC,id DESC);
CREATE INDEX IF NOT EXISTS history_mode_time ON account.query_history(library_id,mode,created_at DESC);
CREATE INDEX IF NOT EXISTS history_text ON account.query_history USING gin
    (to_tsvector('simple',original_sql || ' ' || user_input || ' ' || final_sql));

CREATE TABLE IF NOT EXISTS account.conversations (
    id uuid PRIMARY KEY, library_id uuid NOT NULL REFERENCES account.libraries ON DELETE CASCADE,
    title text NOT NULL, created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
    revision int NOT NULL DEFAULT 1, pending uuid, pending_at timestamptz
);
CREATE INDEX IF NOT EXISTS conversations_owner_time ON account.conversations(library_id,updated_at DESC,id DESC);
CREATE INDEX IF NOT EXISTS conversation_title ON account.conversations USING gin(to_tsvector('simple',title));
CREATE TABLE IF NOT EXISTS account.messages (
    seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    conversation_id uuid NOT NULL REFERENCES account.conversations ON DELETE CASCADE,
    request_id uuid NOT NULL, role text NOT NULL CHECK(role IN ('user','assistant')),
    content text NOT NULL, context_sql text NOT NULL DEFAULT '', is_error boolean NOT NULL DEFAULT false,
    shortened boolean NOT NULL DEFAULT false, created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(conversation_id,request_id,role)
);
CREATE INDEX IF NOT EXISTS messages_thread_seq ON account.messages(conversation_id,seq);
CREATE INDEX IF NOT EXISTS messages_text ON account.messages USING gin(to_tsvector('simple',content));
