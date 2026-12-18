CREATE TABLE items (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id uuid NOT NULL REFERENCES projects,
    room_id uuid REFERENCES rooms,
    name text NOT NULL CHECK (length(trim(name)) BETWEEN 1 AND 120),
    category text, brand text, model text, condition text, notes text,
    quantity integer NOT NULL CHECK (quantity BETWEEN 1 AND 999999),
    created_source text NOT NULL DEFAULT 'manual',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    deleted_at timestamptz,
    version integer NOT NULL DEFAULT 1
);
CREATE INDEX items_active ON items(project_id,created_at,id) WHERE deleted_at IS NULL;
CREATE INDEX items_room ON items(room_id);
CREATE TABLE item_history (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    item_id uuid NOT NULL REFERENCES items,
    actor_id uuid NOT NULL REFERENCES users,
    version integer NOT NULL,
    snapshot jsonb NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(item_id, version)
);
