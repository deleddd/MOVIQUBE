CREATE TABLE captures (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 room_id uuid NOT NULL REFERENCES rooms,
 paused boolean NOT NULL DEFAULT false,
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX captures_room ON captures(room_id);
CREATE TABLE media (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 session_id uuid NOT NULL REFERENCES captures,
 kind text NOT NULL CHECK(kind IN ('photo','video')),
 sha256 text NOT NULL,
 size integer NOT NULL,
 received integer NOT NULL DEFAULT 0,
 state text NOT NULL DEFAULT 'uploading',
 attempts integer NOT NULL DEFAULT 0,
 started_at timestamptz,
 created_at timestamptz NOT NULL DEFAULT now(),
 frames integer,
 warnings text[] NOT NULL DEFAULT '{}',
 UNIQUE(session_id,sha256)
);
CREATE INDEX media_queue ON media(state,created_at);
CREATE TABLE media_chunks (
 media_id uuid NOT NULL REFERENCES media,
 pos integer NOT NULL,
 payload bytea NOT NULL,
 PRIMARY KEY(media_id,pos)
);
CREATE TABLE proposals (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 media_id uuid NOT NULL REFERENCES media,
 name text NOT NULL,
 score real NOT NULL,
 rect integer[] NOT NULL,
 time_ms integer NOT NULL,
 crop text NOT NULL,
 model text NOT NULL DEFAULT 'YOLOX Tiny 0.1.1rc0',
 decision text,
 reviewed_by uuid REFERENCES users,
 reviewed_at timestamptz
);
CREATE INDEX proposals_media ON proposals(media_id);
CREATE TABLE observations (
 proposal_id uuid NOT NULL REFERENCES proposals,
 item_id uuid NOT NULL REFERENCES items,
 PRIMARY KEY(proposal_id,item_id)
);
