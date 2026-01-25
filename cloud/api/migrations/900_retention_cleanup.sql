-- Keep event metadata for 365 days
DELETE FROM events
WHERE ts_start < (now() - interval '365 days');

-- Remove media rows whose events are gone
DELETE FROM media
WHERE event_id NOT IN (SELECT event_id FROM events);

-- Keep audit logs for 365 days
DELETE FROM audit_log
WHERE ts < (now() - interval '365 days');
