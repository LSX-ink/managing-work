-- One row per paid Stripe Payment Link checkout (owner, 30 Nov 2026: every service payable by card).
-- item is which service and which part (e.g. logo_deposit), from the client_reference_id the site adds.
CREATE TABLE IF NOT EXISTS card_payments (
  id TEXT PRIMARY KEY,          -- the Checkout Session id
  item TEXT,                    -- e.g. business_deposit; NULL if paid from a bare link
  client_id INTEGER,            -- the website account that paid, if signed in
  email TEXT,
  name TEXT,
  amount INTEGER,               -- pence, after any promo code
  currency TEXT,
  payment_link TEXT,
  created INTEGER,              -- ms
  livemode INTEGER
);
CREATE INDEX IF NOT EXISTS card_payments_created ON card_payments (created);
