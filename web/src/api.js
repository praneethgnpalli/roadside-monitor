const API = import.meta.env.VITE_API_BASE;

export async function login(username, password) {
  const url = `${API}/api/auth/login?username=${encodeURIComponent(username)}&password=${encodeURIComponent(password)}`;
  const res = await fetch(url, { method: "POST" });
  if (!res.ok) throw new Error(`Login failed: ${res.status}`);
  return res.json();
}

export async function fetchEvents(token, params) {
  const qs = new URLSearchParams();
  Object.entries(params || {}).forEach(([k, v]) => {
    if (v === "" || v === null || v === undefined) return;
    qs.set(k, String(v));
  });

  const res = await fetch(`${API}/api/events?${qs.toString()}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error(`Events failed: ${res.status}`);
  return res.json();
}

export async function fetchDailyStats(token, days = 14) {
  const res = await fetch(`${API}/api/stats/daily?days=${days}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error(`Stats failed: ${res.status}`);
  return res.json();
}

export async function signedGet(token, eventId) {
  const res = await fetch(`${API}/api/media/signed-get`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ event_id: eventId }),
  });
  if (!res.ok) throw new Error(`Signed-get failed: ${res.status}`);
  return res.json();
}

export function openSSE(token, onMsg, onStatus) {
  // Browser EventSource can't send Authorization headers → token in query string (MVP)
  const es = new EventSource(`${API}/api/events/stream?token=${encodeURIComponent(token)}`);
  onStatus?.("connecting");
  es.onopen = () => onStatus?.("connected");
  es.onerror = () => onStatus?.("error");
  es.onmessage = (e) => {
    try { onMsg(JSON.parse(e.data)); } catch {}
  };
  return () => es.close();
}

export async function fetchAudit(token, limit = 100, offset = 0) {
  const res = await fetch(`${API}/api/audit?limit=${limit}&offset=${offset}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error(`Audit failed: ${res.status}`);
  return res.json();
}
