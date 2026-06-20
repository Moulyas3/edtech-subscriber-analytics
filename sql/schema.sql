-- Relational schema for the subscriber analytics database (SQLite).
-- build_database.py runs this file, then loads the CSV tables into it.
--
-- Dates are stored as ISO text ('YYYY-MM-DD'), which SQLite's date functions
-- read directly. Boolean flags are stored as 0/1 integers.

DROP TABLE IF EXISTS monthly_activity;
DROP TABLE IF EXISTS payments;
DROP TABLE IF EXISTS subscriptions;
DROP TABLE IF EXISTS users;

-- One row per registered user, whether or not their trial converted to paid.
CREATE TABLE users (
    user_id             INTEGER PRIMARY KEY,
    signup_date         TEXT    NOT NULL,
    country             TEXT,
    acquisition_channel TEXT,
    plan                TEXT,           -- plan chosen at signup: Monthly or Annual
    trial_group         TEXT,           -- randomised free-trial length: 7-day or 14-day
    age_band            TEXT,
    device              TEXT,
    converted           INTEGER         -- 1 if the trial turned into a paid subscription
);

-- One row per paid subscription (converted users only).
CREATE TABLE subscriptions (
    subscription_id         INTEGER PRIMARY KEY,
    user_id                 INTEGER NOT NULL,
    plan                    TEXT,
    start_date              TEXT NOT NULL,  -- first paid day, i.e. when the trial ended
    end_date                TEXT,           -- cancellation date, NULL if still active
    status                  TEXT,           -- active or cancelled
    monthly_price           REAL,           -- monthly-equivalent price in GBP
    tenure_months_observed  INTEGER,        -- paid months seen up to the snapshot date
    is_active               INTEGER,        -- 1 if still subscribed at the snapshot
    FOREIGN KEY (user_id) REFERENCES users (user_id)
);

-- One row per charge taken from a subscriber.
CREATE TABLE payments (
    payment_id   INTEGER PRIMARY KEY,
    user_id      INTEGER NOT NULL,
    payment_date TEXT NOT NULL,
    amount       REAL,
    plan         TEXT,
    FOREIGN KEY (user_id) REFERENCES users (user_id)
);

-- One row per subscriber per active month, holding that month's usage.
CREATE TABLE monthly_activity (
    user_id            INTEGER NOT NULL,
    activity_month     TEXT NOT NULL,       -- month start, 'YYYY-MM-01'
    tenure_month       INTEGER,             -- months since the subscription started (0 = first)
    lessons_completed  INTEGER,
    minutes_watched    INTEGER,
    days_active        INTEGER,
    quizzes_taken      INTEGER,
    churned_this_month INTEGER,             -- 1 if the subscriber cancelled at month end
    FOREIGN KEY (user_id) REFERENCES users (user_id)
);

-- Indexes on the columns the analysis queries filter and join on most.
CREATE INDEX idx_users_channel       ON users (acquisition_channel);
CREATE INDEX idx_subs_user           ON subscriptions (user_id);
CREATE INDEX idx_subs_status         ON subscriptions (status);
CREATE INDEX idx_payments_user       ON payments (user_id);
CREATE INDEX idx_payments_date       ON payments (payment_date);
CREATE INDEX idx_activity_user       ON monthly_activity (user_id);
CREATE INDEX idx_activity_month      ON monthly_activity (activity_month);
