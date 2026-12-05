-- one-click Approve / Ask for tweaks from the preview email (owner, 30 Nov 2026)
ALTER TABLE change_requests ADD COLUMN approve_token TEXT;
