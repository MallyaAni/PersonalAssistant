CREATE TABLE change_proposals (
  id integer PRIMARY KEY AUTOINCREMENT NOT NULL,
  branch text NOT NULL,
  payload text NOT NULL,
  created_at integer NOT NULL,
  updated_at integer NOT NULL
);
