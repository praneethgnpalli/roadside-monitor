import json
from typing import Any, Optional
from psycopg_pool import ConnectionPool
from psycopg.rows import dict_row
from app.settings import settings

pool = ConnectionPool(conninfo=settings.database_url, min_size=1, max_size=5, kwargs={"row_factory": dict_row})

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS events (
  event_id UUID PRIMARY KEY,
  device_id TEXT NOT NULL,
  ts_start TIMESTAMPTZ NOT NULL,
  ts_end   TIMESTAMPTZ,
  zone TEXT NOT NULL,
  direction TEXT,
  vehicle_count INT NOT NULL DEFAULT 0,
  mph_max DOUBLE PRECISION,
  mph_median DOUBLE PRECISION,
  mph_conf DOUBLE PRECISION,
  db_peak DOUBLE PRECISION,
  db_duration_s DOUBLE PRECISION,
  status TEXT NOT NULL DEFAULT 'created',
  payload JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS media (
  event_id UUID PRIMARY KEY REFERENCES events(event_id) ON DELETE CASCADE,
  clip_key TEXT,
  thumb_key TEXT,
  clip_status TEXT NOT NULL DEFAULT 'none',
  thumb_status TEXT NOT NULL DEFAULT 'none',
  clip_etag TEXT,
  thumb_etag TEXT,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS audit_log (
  id BIGSERIAL PRIMARY KEY,
  ts TIMESTAMPTZ NOT NULL DEFAULT now(),
  actor TEXT NOT NULL,
  action TEXT NOT NULL,
  resource_type TEXT NOT NULL,
  resource_id TEXT,
  ip TEXT,
  detail JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_events_ts ON events(ts_start DESC);
"""


def init_db() -> None:
    with pool.connection() as conn, conn.cursor() as cur:
        cur.execute(SCHEMA_SQL)
        conn.commit()


def audit(actor: str, action: str, resource_type: str, resource_id: str | None, ip: str | None, detail: dict[str, Any]):
    with pool.connection() as conn, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO audit_log(actor, action, resource_type, resource_id, ip, detail) VALUES (%s,%s,%s,%s,%s,%s::jsonb)",
            (actor, action, resource_type, resource_id, ip, json.dumps(detail)),
        )
        conn.commit()


def upsert_event(event_id, device_id: str, payload: dict[str, Any], status: str):
    with pool.connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO events(event_id, device_id, ts_start, ts_end, zone, direction, vehicle_count,
                               mph_max, mph_median, mph_conf, db_peak, db_duration_s, status, payload)
            VALUES (%(event_id)s, %(device_id)s, %(ts_start)s, %(ts_end)s, %(zone)s, %(direction)s, %(vehicle_count)s,
                    %(mph_max)s, %(mph_median)s, %(mph_conf)s, %(db_peak)s, %(db_duration_s)s, %(status)s, %(payload)s)
            ON CONFLICT(event_id) DO UPDATE SET
              ts_end=EXCLUDED.ts_end,
              vehicle_count=EXCLUDED.vehicle_count,
              mph_max=EXCLUDED.mph_max,
              mph_median=EXCLUDED.mph_median,
              mph_conf=EXCLUDED.mph_conf,
              db_peak=EXCLUDED.db_peak,
              db_duration_s=EXCLUDED.db_duration_s,
              status=EXCLUDED.status,
              payload=EXCLUDED.payload,
              updated_at=now()
            """,
            {
                "event_id": str(event_id),
                "device_id": device_id,
                "ts_start": payload["ts_start"],
                "ts_end": payload.get("ts_end"),
                "zone": payload["zone"],
                "direction": payload.get("direction"),
                "vehicle_count": payload.get("vehicle_count", 0),
                "mph_max": payload.get("mph_max"),
                "mph_median": payload.get("mph_median"),
                "mph_conf": payload.get("mph_conf"),
                "db_peak": payload.get("db_peak"),
                "db_duration_s": payload.get("db_duration_s"),
                "status": status,
                "payload": json.dumps(payload),
            },
        )
        cur.execute("INSERT INTO media(event_id) VALUES (%s) ON CONFLICT DO NOTHING", (str(event_id),))
        conn.commit()


def set_media_uploading(event_id, clip_key: str, thumb_key: str):
    with pool.connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            UPDATE media
            SET clip_key=%s, thumb_key=%s, clip_status='uploading', thumb_status='uploading', updated_at=now()
            WHERE event_id=%s
            """,
            (clip_key, thumb_key, str(event_id)),
        )
        conn.commit()


def mark_media_ready(event_id, clip_etag: Optional[str], thumb_etag: Optional[str]):
    with pool.connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            UPDATE media
            SET clip_status='ready', thumb_status='ready', clip_etag=%s, thumb_etag=%s, updated_at=now()
            WHERE event_id=%s
            """,
            (clip_etag, thumb_etag, str(event_id)),
        )
        cur.execute("UPDATE events SET status='ready', updated_at=now() WHERE event_id=%s", (str(event_id),))
        conn.commit()


def get_event(event_id):
    with pool.connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT e.*, m.clip_key, m.thumb_key, m.clip_status, m.thumb_status
            FROM events e LEFT JOIN media m ON m.event_id=e.event_id
            WHERE e.event_id=%s
            """,
            (str(event_id),),
        )
        return cur.fetchone()


from psycopg.rows import dict_row

def query_events(
    start_ts: str | None,
    end_ts: str | None,
    zone: str | None,
    min_mph: float | None,
    min_db: float | None,
    limit: int = 200,
    offset: int = 0,
):
    where = []
    params = {}

    if start_ts:
        where.append("e.ts_start >= %(start_ts)s")
        params["start_ts"] = start_ts
    if end_ts:
        where.append("e.ts_start <= %(end_ts)s")
        params["end_ts"] = end_ts
    if zone:
        where.append("e.zone = %(zone)s")
        params["zone"] = zone
    if min_mph is not None:
        where.append("COALESCE(e.mph_max, 0) >= %(min_mph)s")
        params["min_mph"] = float(min_mph)
    if min_db is not None:
        where.append("COALESCE(e.db_peak, 0) >= %(min_db)s")
        params["min_db"] = float(min_db)

    where_sql = ("WHERE " + " AND ".join(where)) if where else ""

    sql = f"""
      SELECT
        e.event_id, e.device_id, e.ts_start, e.ts_end, e.zone, e.direction,
        e.vehicle_count, e.mph_max, e.mph_median, e.mph_conf, e.db_peak, e.db_duration_s,
        e.status,
        m.clip_status, m.thumb_status, m.clip_key, m.thumb_key
      FROM events e
      LEFT JOIN media m ON m.event_id = e.event_id
      {where_sql}
      ORDER BY e.ts_start DESC
      LIMIT %(limit)s OFFSET %(offset)s
    """
    params["limit"] = int(limit)
    params["offset"] = int(offset)

    with pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
            return [dict(r) for r in rows]


def stats_by_day(days: int = 14):
    sql = """
      SELECT
        date_trunc('day', ts_start)::date AS day,
        COUNT(*) AS events,
        MAX(mph_max) AS max_mph,
        AVG(COALESCE(mph_max,0)) AS avg_mph
      FROM events
      WHERE ts_start >= now() - (%s || ' days')::interval
      GROUP BY 1
      ORDER BY 1 ASC
    """
    with pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, (int(days),))
            rows = cur.fetchall()
            return [dict(r) for r in rows]

import json

import json

def audit_log(actor: str, action: str, resource_type: str, resource_id: str | None, ip: str | None, detail: dict | None):
    detail = detail or {}
    sql = """
      INSERT INTO audit_log(actor, action, resource_type, resource_id, ip, detail)
      VALUES (%s, %s, %s, %s, %s, %s::jsonb)
    """
    with pool.connection() as conn, conn.cursor() as cur:
        cur.execute(sql, (actor, action, resource_type, resource_id, ip, json.dumps(detail)))

from psycopg.rows import dict_row

def list_audit(limit: int = 100, offset: int = 0):
    sql = """
      SELECT ts, actor, action, resource_type, resource_id, ip, detail
      FROM audit_log
      ORDER BY ts DESC
      LIMIT %s OFFSET %s
    """
    with pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, (int(limit), int(offset)))
            return [dict(r) for r in cur.fetchall()]
