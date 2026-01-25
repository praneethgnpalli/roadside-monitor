import { ResponsiveContainer, LineChart, Line, CartesianGrid, XAxis, YAxis, Tooltip } from "recharts";

export default function DailyChart({ rows }) {
  const data = (rows || []).map(r => ({
    day: r.day,
    events: Number(r.events ?? 0),
    max_mph: Number(r.max_mph ?? 0),
    avg_mph: Number(r.avg_mph ?? 0),
  }));

  if (!data.length) return <div style={{ color: "#777" }}>No daily stats loaded.</div>;

  return (
    <div style={{ height: 260, border: "1px solid #ddd", borderRadius: 8, padding: 10 }}>
      <div style={{ fontWeight: 600, marginBottom: 8 }}>Daily events + speed</div>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data}>
          <CartesianGrid />
          <XAxis dataKey="day" />
          <YAxis />
          <Tooltip />
          <Line type="monotone" dataKey="events" />
          <Line type="monotone" dataKey="max_mph" />
          <Line type="monotone" dataKey="avg_mph" />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
