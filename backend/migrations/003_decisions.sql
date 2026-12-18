ALTER TABLE items
 ADD COLUMN decision text CHECK (decision IN ('KEEP','SELL','DONATE','DISCARD')),
 ADD COLUMN packing_status text NOT NULL DEFAULT 'NOT_PACKED',
 ADD COLUMN eligible_for_packing boolean GENERATED ALWAYS AS
 (decision IS NOT DISTINCT FROM 'KEEP' AND packing_status='NOT_PACKED' AND deleted_at IS NULL) STORED;

CREATE TABLE item_actions (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 item_id uuid NOT NULL REFERENCES items,
 kind text NOT NULL CHECK (kind IN ('SELL','DONATE','DISCARD')),
 listing_status text,
 donation_status text,
 disposal_status text,
 details text,
 scheduled_on date,
 archived_at timestamptz,
 created_at timestamptz NOT NULL DEFAULT now(),
 CHECK (num_nonnulls(listing_status,donation_status,disposal_status)=1),
 CHECK ((kind='SELL')=(listing_status IS NOT NULL)),
 CHECK ((kind='DONATE')=(donation_status IS NOT NULL)),
 CHECK ((kind='DISCARD')=(disposal_status IS NOT NULL))
);
CREATE UNIQUE INDEX current_action ON item_actions(item_id) WHERE archived_at IS NULL;
CREATE TABLE decision_events (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 item_id uuid NOT NULL REFERENCES items,
 actor_id uuid NOT NULL REFERENCES users,
 version integer NOT NULL,
 old_decision text,
 new_decision text NOT NULL,
 reason text NOT NULL,
 action_snapshot jsonb,
 recorded_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(item_id,version)
);
