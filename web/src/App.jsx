import { useEffect, useMemo, useState } from "react";
import { login, fetchEvents, fetchDailyStats, signedGet, openSSE, fetchAudit } from "./api";
import DailyChart from "./DailyChart";


function fmt(v) {
  if (v === null || v === undefined) return "-";
  return typeof v === "number" ? Number(v).toFixed(1) : String(v);
}

export default function App() {
  const [tab, setTab] = useState("events"); // "events" | "audit"
  const [auditRows, setAuditRows] = useState([]);
  const [auditOffset, setAuditOffset] = useState(0);
  const [auditLimit, setAuditLimit] = useState(50);

  const [offset, setOffset] = useState(0);
  const [token, setToken] = useState(() => localStorage.getItem("roadmon_token") || "");
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("admin");
  const [sseStatus, setSseStatus] = useState("disconnected");
  const [filters, setFilters] = useState({
    zone: "",
    min_mph: "",
    min_db: "",
    start_ts: "",
    end_ts: "",
    limit: 50,
  });

  const [events, setEvents] = useState([]);
  const [selected, setSelected] = useState(null);
  const [media, setMedia] = useState(null);

  const [statsDays, setStatsDays] = useState(14);
  const [daily, setDaily] = useState([]);

  const isAuthed = useMemo(() => !!token, [token]);

  async function doLogin() {
    const data = await login(username, password);
    localStorage.setItem("roadmon_token", data.access_token);
    setToken(data.access_token);
  }

  function logout() {
    localStorage.removeItem("roadmon_token");
    setToken("");
    setEvents([]);
    setSelected(null);
    setMedia(null);
    setDaily([]);
    setSseStatus("disconnected");
  }
  useEffect(() => {
  if (!token) return;
  if (tab !== "audit") return;
  loadAudit();
  // eslint-disable-next-line react-hooks/exhaustive-deps
}, [tab, auditOffset, auditLimit]);

  useEffect(() => {
    if (!token) return;
    const close = openSSE(
      token,
      () => {}, // we only show status from SSE; list comes from search
      (st) => setSseStatus(st)
    );
    return close;
  }, [token]);

  async function runSearch() {
    const rows = await fetchEvents(token,  { ...filters, offset });
    setEvents(rows);
    setSelected(null);
    setMedia(null);
  }

  async function loadStats() {
    const rows = await fetchDailyStats(token, statsDays);
    setDaily(rows);
  }

  async function loadMedia(eventId) {
    const res = await signedGet(token, eventId);
    setMedia(res);
  }

  async function loadAudit() {
    const rows = await fetchAudit(token, Number(auditLimit), Number(auditOffset));
    setAuditRows(rows);
}

  return (
      <div style={{fontFamily: "system-ui", padding: 16, maxWidth: 1100, margin: "0 auto"}}>
        <h2>RoadMon Dashboard (MVP)</h2>

        {!isAuthed ? (
            <div style={{display: "flex", gap: 8, alignItems: "center"}}>
              <input value={username} onChange={(e) => setUsername(e.target.value)} placeholder="username"/>
              <input value={password} onChange={(e) => setPassword(e.target.value)} placeholder="password"
                     type="password"/>
              <button onClick={doLogin}>Login</button>
            </div>
        ) : (
            <div style={{display: "flex", gap: 12, alignItems: "center"}}>
              <div>
                SSE: <b>{sseStatus}</b>
              </div>
              <button onClick={logout}>Logout</button>
            </div>
        )}

        <hr style={{margin: "16px 0"}}/>
        <div style={{display: "flex", gap: 8, marginBottom: 12}}>
          <button onClick={() => setTab("events")} style={{fontWeight: tab === "events" ? 700 : 400}}>
            Events
          </button>
          <button
              onClick={() => {
                setTab("audit");
                setAuditOffset(0);
              }}
              style={{fontWeight: tab === "audit" ? 700 : 400}}
          >
            Audit
          </button>
        </div>

        {isAuthed  &&(
            <>
              <h3>Search Events</h3>

              <div style={{display: "grid", gridTemplateColumns: "repeat(6, 1fr)", gap: 8}}>
                <label>
                  Zone<br/>
                  <select value={filters.zone} onChange={(e) => setFilters({...filters, zone: e.target.value})}>
                    <option value="">(any)</option>
                    <option value="zone_a">zone_a</option>
                    <option value="zone_b">zone_b</option>
                  </select>
                </label>

                <label>
                  Min mph<br/>
                  <input value={filters.min_mph} onChange={(e) => setFilters({...filters, min_mph: e.target.value})}
                         placeholder="e.g. 25"/>
                </label>

                <label>
                  Min dB<br/>
                  <input value={filters.min_db} onChange={(e) => setFilters({...filters, min_db: e.target.value})}
                         placeholder="e.g. 60"/>
                </label>

                <label>
                  Start (ISO)<br/>
                  <input value={filters.start_ts} onChange={(e) => setFilters({...filters, start_ts: e.target.value})}
                         placeholder="2026-01-25T00:00:00Z"/>
                </label>

                <label>
                  End (ISO)<br/>
                  <input value={filters.end_ts} onChange={(e) => setFilters({...filters, end_ts: e.target.value})}
                         placeholder="2026-01-25T23:59:59Z"/>
                </label>

                <label>
                  Limit<br/>
                  <input value={filters.limit} onChange={(e) => setFilters({...filters, limit: e.target.value})}/>
                </label>
              </div>

              <div style={{marginTop: 10, display: "flex", gap: 8}}>
                <button onClick={runSearch}>Search</button>
                <button
                    onClick={() => {
                      setFilters({zone: "", min_mph: "", min_db: "", start_ts: "", end_ts: "", limit: 50});
                    }}
                >
                  Clear
                </button>
              </div>

              <div style={{marginTop: 16, display: "grid", gridTemplateColumns: "2fr 1fr", gap: 12}}>
                <div>
                  <h3>Results</h3>
                  <div style={{border: "1px solid #ddd", borderRadius: 8, overflow: "hidden"}}>
                    <table style={{width: "100%", borderCollapse: "collapse", fontSize: 13}}>
                      <thead style={{background: "#fafafa"}}>
                      <tr>
                        <th style={{textAlign: "left", padding: 8}}>ts_start</th>
                        <th style={{textAlign: "left", padding: 8}}>zone</th>
                        <th style={{textAlign: "left", padding: 8}}>mph_max</th>
                        <th style={{textAlign: "left", padding: 8}}>db_peak</th>
                        <th style={{textAlign: "left", padding: 8}}>status</th>
                      </tr>
                      </thead>
                      <tbody>
                      {events.map((e) => (
                          <tr
                              key={e.event_id}
                              onClick={() => {
                                setSelected(e);
                                setMedia(null);
                              }}
                              style={{
                                cursor: "pointer",
                                background: selected?.event_id === e.event_id ? "#eef6ff" : "white"
                              }}
                          >
                            <td style={{padding: 8, borderTop: "1px solid #eee"}}>{e.ts_start}</td>
                            <td style={{padding: 8, borderTop: "1px solid #eee"}}>{e.zone}</td>
                            <td style={{padding: 8, borderTop: "1px solid #eee"}}>{fmt(e.mph_max)}</td>
                            <td style={{padding: 8, borderTop: "1px solid #eee"}}>{fmt(e.db_peak)}</td>
                            <td style={{padding: 8, borderTop: "1px solid #eee"}}>{e.status}</td>
                          </tr>
                      ))}
                      {events.length === 0 && (
                          <tr>
                            <td colSpan="5" style={{padding: 12, color: "#777"}}>
                              No results. Click Search.
                            </td>
                          </tr>
                      )}
                      </tbody>
                    </table>
                  </div>
                  <div style={{marginTop: 10, display: "flex", gap: 8, alignItems: "center"}}>
                    <button disabled={offset === 0}
                            onClick={() => setOffset(o => Math.max(0, o - Number(filters.limit || 50)))}>
                      Prev
                    </button>
                    <button onClick={() => setOffset(o => o + Number(filters.limit || 50))}>
                      Next
                    </button>
                    <span style={{color: "#777", fontSize: 12}}>offset: {offset}</span>
                  </div>

                </div>

                <div>
                  <h3>Event Detail</h3>
                  {!selected ? (
                      <div style={{color: "#777"}}>Select an event.</div>
                  ) : (
                      <div style={{border: "1px solid #ddd", borderRadius: 8, padding: 10}}>
                        <div><b>event_id</b>: {selected.event_id}</div>
                        <div><b>device</b>: {selected.device_id}</div>
                        <div><b>zone</b>: {selected.zone}</div>
                        <div><b>mph_max</b>: {fmt(selected.mph_max)} (conf {fmt(selected.mph_conf)})</div>
                        <div><b>db_peak</b>: {fmt(selected.db_peak)}</div>
                        <div><b>clip_status</b>: {selected.clip_status} | <b>thumb_status</b>: {selected.thumb_status}
                        </div>

                        <div style={{marginTop: 10, display: "flex", gap: 8}}>
                          <button onClick={() => loadMedia(selected.event_id)}>Load media</button>
                        </div>

                        {media && (
                            <div style={{marginTop: 10, display: "grid", gap: 10}}>
                              {media.thumb_get_url && (
                                  <img src={media.thumb_get_url} alt="thumb"
                                       style={{width: "100%", borderRadius: 8, border: "1px solid #eee"}}/>
                              )}
                              {media.clip_get_url && (
                                  <video controls src={media.clip_get_url}
                                         style={{width: "100%", borderRadius: 8, border: "1px solid #eee"}}/>
                              )}
                            </div>
                        )}
                      </div>
                  )}
                </div>
              </div>

              <hr style={{margin: "18px 0"}}/>

              <h3>Daily Stats</h3>
              <div style={{display: "flex", gap: 8, alignItems: "center"}}>
                <label>
                  Days:&nbsp;
                  <input value={statsDays} onChange={(e) => setStatsDays(e.target.value)} style={{width: 80}}/>
                </label>
                <button onClick={loadStats}>Load</button>
              </div>

              <div style={{marginTop: 10, border: "1px solid #ddd", borderRadius: 8, overflow: "hidden"}}>
                <table style={{width: "100%", borderCollapse: "collapse", fontSize: 13}}>
                  <thead style={{background: "#fafafa"}}>
                  <tr>
                    <th style={{textAlign: "left", padding: 8}}>day</th>
                    <th style={{textAlign: "left", padding: 8}}>events</th>
                    <th style={{textAlign: "left", padding: 8}}>max_mph</th>
                    <th style={{textAlign: "left", padding: 8}}>avg_mph</th>
                  </tr>
                  </thead>
                  <tbody>
                  {daily.map((r, i) => (
                      <tr key={i}>
                        <td style={{padding: 8, borderTop: "1px solid #eee"}}>{r.day}</td>
                        <td style={{padding: 8, borderTop: "1px solid #eee"}}>{r.events}</td>
                        <td style={{padding: 8, borderTop: "1px solid #eee"}}>{fmt(r.max_mph)}</td>
                        <td style={{padding: 8, borderTop: "1px solid #eee"}}>{fmt(r.avg_mph)}</td>
                      </tr>
                  ))}
                  {daily.length === 0 && (
                      <tr>
                        <td colSpan="4" style={{padding: 12, color: "#777"}}>
                          Click Load to fetch daily stats.
                        </td>
                      </tr>
                  )}
                  </tbody>
                </table>
              </div>
              <div style={{marginTop: 12}}>
                <div style={{color: "#777", fontSize: 12}}>rows: {daily.length}</div>
                <DailyChart rows={daily}/>
              </div>

            </>
        )}
        {isAuthed && tab === "audit" && (
  <>
    <h3>Audit Log</h3>

    <div style={{ display: "flex", gap: 8, alignItems: "center", marginBottom: 10 }}>
      <label>
        Limit:&nbsp;
        <input value={auditLimit} onChange={(e) => setAuditLimit(e.target.value)} style={{ width: 80 }} />
      </label>
      <button onClick={loadAudit}>Load</button>

      <button
        disabled={auditOffset === 0}
        onClick={() => setAuditOffset((o) => Math.max(0, o - Number(auditLimit || 50)))}
      >
        Prev
      </button>
      <button onClick={() => setAuditOffset((o) => o + Number(auditLimit || 50))}>Next</button>
      <span style={{ color: "#777", fontSize: 12 }}>offset: {auditOffset}</span>
    </div>

    <div style={{ border: "1px solid #ddd", borderRadius: 8, overflow: "hidden" }}>
      <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
        <thead style={{ background: "#fafafa" }}>
          <tr>
            <th style={{ textAlign: "left", padding: 8 }}>ts</th>
            <th style={{ textAlign: "left", padding: 8 }}>actor</th>
            <th style={{ textAlign: "left", padding: 8 }}>action</th>
            <th style={{ textAlign: "left", padding: 8 }}>resource</th>
            <th style={{ textAlign: "left", padding: 8 }}>ip</th>
          </tr>
        </thead>
        <tbody>
          {auditRows.map((r, i) => (
            <tr key={i}>
              <td style={{ padding: 8, borderTop: "1px solid #eee" }}>{r.ts}</td>
              <td style={{ padding: 8, borderTop: "1px solid #eee" }}>{r.actor}</td>
              <td style={{ padding: 8, borderTop: "1px solid #eee" }}>{r.action}</td>
              <td style={{ padding: 8, borderTop: "1px solid #eee" }}>
                {r.resource_type}:{r.resource_id || "-"}
              </td>
              <td style={{ padding: 8, borderTop: "1px solid #eee" }}>{r.ip || "-"}</td>
            </tr>
          ))}
          {auditRows.length === 0 && (
            <tr>
              <td colSpan="5" style={{ padding: 12, color: "#777" }}>
                Click Load to fetch audit logs.
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  </>
)}

      </div>
  );
}
