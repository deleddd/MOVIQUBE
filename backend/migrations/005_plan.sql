CREATE TABLE move_tasks (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 project_id uuid NOT NULL REFERENCES projects,
 title text NOT NULL,
 inspection_room_id uuid REFERENCES rooms,
 due_date date,
 depends_on uuid,
 completed_at timestamptz,
 deleted_at timestamptz,
 created_at timestamptz NOT NULL DEFAULT now(),
 version integer NOT NULL DEFAULT 1,
 UNIQUE(project_id,id),
 FOREIGN KEY (project_id,depends_on) REFERENCES move_tasks(project_id,id),
 CHECK (depends_on <> id)
);
CREATE INDEX tasks_due ON move_tasks(project_id,due_date) WHERE deleted_at IS NULL;
CREATE TABLE task_history (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 task_id uuid NOT NULL REFERENCES move_tasks,
 actor_id uuid NOT NULL REFERENCES users,
 recorded_at timestamptz NOT NULL DEFAULT now(),
 version integer NOT NULL,
 snapshot jsonb NOT NULL,
 UNIQUE(task_id,version)
);
CREATE UNIQUE INDEX one_inspection ON move_tasks(project_id,inspection_room_id) WHERE deleted_at IS NULL;
