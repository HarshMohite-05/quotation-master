-- Run after backing up the database and resolving any duplicate historical revisions.
-- Compatible with PostgreSQL and SQLite.
CREATE UNIQUE INDEX IF NOT EXISTS uq_quotation_revision
ON quotation_revisions (quotation_id, revision_number);
-- Invalidate legacy plaintext reset tokens during upgrade.
UPDATE password_reset_tokens SET is_used = true WHERE length(token) <> 64;
