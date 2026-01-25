from uuid import UUID
from datetime import datetime, timezone
from fastapi import FastAPI, Depends, Request, HTTPException
from fastapi.responses import StreamingResponse

from app import db
from app.auth import create_jwt, require_user, require_device
from app.storage_s3 import presign_put, presign_get
from app.settings import settings
from app.sse import publish, event_stream

app = FastAPI(title="RoadMon API", version="0.1.0")


@app.on_event("startup")
def _startup():
    db.init_db()


@app.get("/api/health")
def health():
    return {"ok": True, "ts": datetime.now(timezone.utc).isoformat()}


@app.post("/api/auth/login")
def login(username: str, password: str, request: Request):
    # MVP-only. Replace with real auth (OIDC) later.
    if username != "admin" or password != "admin":
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = create_jwt("admin")
    db.audit("admin", "login", "auth", None, request.client.host, {})
    return {"access_token": token, "token_type": "bearer"}


@app.get("/api/events/stream")
def events_stream(_: str = Depends(require_user)):
    return StreamingResponse(event_stream, media_type="text/event-stream")


@app.post("/api/events/upsert")
def events_upsert(body: dict, request: Request, device_id: str = Depends(require_device)):
    if body.get("device_id") != device_id:
        raise HTTPException(status_code=400, detail="device_id mismatch")

    event_id = UUID(body["event_id"])
    payload = body["payload"]
    status = body.get("status", "created")

    db.upsert_event(event_id, device_id, payload, status)
    publish({"type": "event_upsert", "event_id": str(event_id), "device_id": device_id, "status": status})
    return {"ok": True}


@app.get("/api/events/{event_id}")
def get_event(event_id: UUID, _: str = Depends(require_user)):
    row = db.get_event(event_id)
    if not row:
        raise HTTPException(status_code=404, detail="Not found")
    return row


def _key(device_id: str, event_id: UUID, filename: str) -> str:
    now = datetime.now(timezone.utc)
    return f"events/{now.year:04d}/{now.month:02d}/{now.day:02d}/{device_id}/{event_id}/{filename}"


@app.post("/api/media/init")
def media_init(body: dict, request: Request, device_id: str = Depends(require_device)):
    if body.get("device_id") != device_id:
        raise HTTPException(status_code=400, detail="device_id mismatch")

    event_id = UUID(body["event_id"])
    clip = body["content"]["clip"]
    thumb = body["content"]["thumb"]

    max_bytes = settings.max_upload_mb * 1024 * 1024
    if clip.get("size_bytes", 0) > max_bytes:
        raise HTTPException(status_code=413, detail="Clip too large")

    clip_key = _key(device_id, event_id, "clip.mp4")
    thumb_key = _key(device_id, event_id, "thumb.jpg")

    clip_ct = clip.get("content_type", "video/mp4")
    thumb_ct = thumb.get("content_type", "image/jpeg")

    clip_put = presign_put(clip_key, clip_ct)
    thumb_put = presign_put(thumb_key, thumb_ct)

    db.set_media_uploading(event_id, clip_key, thumb_key)
    db.audit(device_id, "media_init", "event", str(event_id), request.client.host, {"clip_key": clip_key, "thumb_key": thumb_key})

    publish({"type": "media_uploading", "event_id": str(event_id), "device_id": device_id})
    return {
        "event_id": str(event_id),
        "clip": {"key": clip_key, "put_url": clip_put, "headers": {"Content-Type": clip_ct}},
        "thumb": {"key": thumb_key, "put_url": thumb_put, "headers": {"Content-Type": thumb_ct}},
        "expires_in_s": settings.presigned_put_ttl_seconds,
    }


@app.post("/api/media/complete")
def media_complete(body: dict, request: Request, device_id: str = Depends(require_device)):
    if body.get("device_id") != device_id:
        raise HTTPException(status_code=400, detail="device_id mismatch")

    event_id = UUID(body["event_id"])
    clip_etag = (body.get("clip") or {}).get("etag")
    thumb_etag = (body.get("thumb") or {}).get("etag")

    db.mark_media_ready(event_id, clip_etag, thumb_etag)
    db.audit(device_id, "media_complete", "event", str(event_id), request.client.host, {"clip_etag": clip_etag, "thumb_etag": thumb_etag})

    publish({"type": "media_ready", "event_id": str(event_id), "device_id": device_id})
    return {"ok": True}


@app.post("/api/media/signed-get")
def media_signed_get(body: dict, request: Request, _: str = Depends(require_user)):
    event_id = UUID(body["event_id"])
    row = db.get_event(event_id)
    if not row or not row.get("clip_key") or not row.get("thumb_key"):
        raise HTTPException(status_code=404, detail="Media not available")

    clip_url = presign_get(row["clip_key"])
    thumb_url = presign_get(row["thumb_key"])

    db.audit("admin", "signed_get_issued", "event", str(event_id), request.client.host, {"clip_key": row["clip_key"], "thumb_key": row["thumb_key"]})
    return {"clip_get_url": clip_url, "thumb_get_url": thumb_url, "expires_in_s": settings.signed_url_ttl_seconds}
