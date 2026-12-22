-- Visits to the websites we look after, for each subscriber's monthly report (owner, 30 Nov 2026: "Monthly report
-- email to each subscriber: visitors, speed score, changes made that month"). No cookies and nothing personal: the
-- counter keeps a daily count per site, and a daily-salted hash to count each visitor once a day.
CREATE TABLE IF NOT EXISTS site_visits (
  site TEXT NOT NULL,       -- e.g. chefmotso.com
  day INTEGER NOT NULL,     -- yyyymmdd
  views INTEGER NOT NULL DEFAULT 0,
  visitors INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (site, day)
);
CREATE TABLE IF NOT EXISTS site_seen (
  site TEXT NOT NULL,
  day INTEGER NOT NULL,
  vid TEXT NOT NULL,
  PRIMARY KEY (site, day, vid)
);
