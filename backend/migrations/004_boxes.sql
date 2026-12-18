CREATE TABLE boxes (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 project_id uuid NOT NULL REFERENCES projects,
 code text NOT NULL,
 destination_room_id uuid REFERENCES rooms,
 fragile boolean NOT NULL,
 notes text,
 status text NOT NULL DEFAULT 'EMPTY' CHECK(status IN ('EMPTY','IN_PROGRESS','PACKED','LOADED','DELIVERED','UNPACKED')),
 version integer NOT NULL DEFAULT 1,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 deleted_at timestamptz,
 UNIQUE(project_id,code)
);
CREATE TABLE box_items (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 box_id uuid NOT NULL REFERENCES boxes,
 item_id uuid NOT NULL REFERENCES items,
 assigned_by uuid NOT NULL REFERENCES users,
 assigned_at timestamptz NOT NULL DEFAULT now(),
 removed_by uuid REFERENCES users,
 removed_at timestamptz
);
CREATE UNIQUE INDEX one_active_box ON box_items(item_id) WHERE removed_at IS NULL;
CREATE INDEX box_contents ON box_items(box_id);
CREATE TABLE box_events (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 box_id uuid NOT NULL REFERENCES boxes,
 actor_id uuid NOT NULL REFERENCES users,
 version integer NOT NULL,
 event text NOT NULL,
 item_id uuid REFERENCES items,
 recorded_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(box_id,version)
);
