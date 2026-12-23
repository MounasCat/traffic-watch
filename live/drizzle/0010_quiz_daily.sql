
CREATE TABLE IF NOT EXISTS quiz_daily (
  day TEXT NOT NULL,
  via TEXT NOT NULL,
  lang TEXT NOT NULL,
  action TEXT NOT NULL,
  count INTEGER NOT NULL,
  PRIMARY KEY (day, via, lang, action)
);
