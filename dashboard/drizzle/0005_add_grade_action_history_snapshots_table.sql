CREATE TABLE `grade_action_history_snapshots` (
	`id` integer PRIMARY KEY AUTOINCREMENT NOT NULL,
	`payload` text NOT NULL,
	`generated_at` text,
	`fetched_at` integer NOT NULL
);
