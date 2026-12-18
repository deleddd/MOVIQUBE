CREATE TABLE users (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 username text UNIQUE NOT NULL,
 password_hash text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE sessions (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 digest bytea UNIQUE NOT NULL,
 user_id uuid NOT NULL REFERENCES users,
 expires_at timestamptz NOT NULL DEFAULT now() + interval '12 hours'
);
CREATE TABLE projects (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 owner_id uuid NOT NULL REFERENCES users,
 name text NOT NULL,
 move_date date,
 timezone text NOT NULL,
 version int NOT NULL DEFAULT 1,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 deleted_at timestamptz
);
CREATE INDEX projects_owner ON projects(owner_id,created_at);
CREATE TABLE homes (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 project_id uuid NOT NULL REFERENCES projects,
 name text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX homes_project ON homes(project_id);
CREATE TABLE rooms (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 home_id uuid NOT NULL REFERENCES homes,
 name text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX rooms_home ON rooms(home_id);
