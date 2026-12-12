CREATE TABLE `desk_snapshots` (
	`id` integer PRIMARY KEY AUTOINCREMENT NOT NULL,
	`payload` text NOT NULL,
	`fetched_at` integer NOT NULL
);
--> statement-breakpoint
ALTER TABLE `ticker_settings` ADD `note` text;
--> statement-breakpoint
ALTER TABLE `ticker_settings` ADD `note_until` text;
