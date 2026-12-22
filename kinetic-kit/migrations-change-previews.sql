-- Change requests: done within 2 hours, a preview first, live once the client approves (owner, 30 Nov 2026:
-- "any changes you want we will be able to make the changes for you within 2 hours ... the preview will be sent to
-- you so you can confirm you're happy with the changes; once you've agreed, the changes go live").
-- status: received -> in progress -> preview -> approved -> done (live); 'revise' when the client asks for more.
ALTER TABLE change_requests ADD COLUMN due_at INTEGER;        -- when the preview is promised (2 hours after asking)
ALTER TABLE change_requests ADD COLUMN preview_url TEXT;      -- the preview link the client checks
ALTER TABLE change_requests ADD COLUMN preview_note TEXT;     -- a line from us about what changed
ALTER TABLE change_requests ADD COLUMN previewed_at INTEGER;
ALTER TABLE change_requests ADD COLUMN approved_at INTEGER;
ALTER TABLE change_requests ADD COLUMN client_note TEXT;      -- what they'd still like changed
ALTER TABLE change_requests ADD COLUMN live_at INTEGER;
