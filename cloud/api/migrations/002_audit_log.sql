CREATE TABLE IF NOT EXISTS audit_log (
  id BIGSERIAL PRIMARY KEY,
  ts TIMESTAMPTZ NOT NULL DEFAULT now(),
  actor_type TEXT NOT NULL,              -- "user" or "device"
  actor_id TEXT NOT NULL,                -- username or device_id
  action TEXT NOT NULL,                  -- "media_signed_get", "events_list", "event_get", etc.
  event_id UUID NULL,
  ip TEXT NULL,
  user_agent TEXT NULL,
  meta JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_audit_log_ts ON audit_log(ts DESC);
CREATE INDEX IF NOT EXISTS idx_audit_log_action ON audit_log(action);
CREATE INDEX IF NOT EXISTS idx_audit_log_event_id ON audit_log(event_id);
