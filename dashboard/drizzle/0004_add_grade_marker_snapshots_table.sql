CREATE TABLE `grade_marker_snapshots` (
	`id` integer PRIMARY KEY AUTOINCREMENT NOT NULL,
	`payload` text NOT NULL,
	`generated_at` text,
	`fetched_at` integer NOT NULL
);
