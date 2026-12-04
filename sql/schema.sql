CREATE TABLE tracks (
    track_id bigint PRIMARY KEY,
    name text NOT NULL,
    artists text NOT NULL
);

CREATE TABLE profiles (
    user_id bigint PRIMARY KEY
);

CREATE TABLE recommendation_requests (
    request_id uuid PRIMARY KEY,
    user_id bigint NOT NULL REFERENCES profiles,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    published_at timestamptz,
    status text NOT NULL DEFAULT 'queued'
);

CREATE INDEX requests_by_profile ON recommendation_requests (user_id, created_at DESC);
CREATE INDEX requests_to_publish ON recommendation_requests (created_at) WHERE published_at IS NULL;

CREATE TABLE recommendations (
    request_id uuid REFERENCES recommendation_requests,
    track_id bigint REFERENCES tracks,
    position smallint NOT NULL,
    score double precision NOT NULL,
    PRIMARY KEY (request_id, position)
);

CREATE MATERIALIZED VIEW daily_profile_metrics AS
SELECT (created_at AT TIME ZONE 'Europe/Moscow')::date AS day, user_id, count(*) AS requests
FROM recommendation_requests
GROUP BY 1, 2;

CREATE UNIQUE INDEX daily_profile_metrics_key ON daily_profile_metrics (day, user_id);

CREATE ROLE grafana_reader LOGIN PASSWORD 'grafana_demo';
GRANT USAGE ON SCHEMA public TO grafana_reader;
GRANT SELECT ON daily_profile_metrics TO grafana_reader;
CREATE DATABASE airflow;
