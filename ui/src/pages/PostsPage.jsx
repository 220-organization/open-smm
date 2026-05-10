import React, { useEffect, useState } from "react";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  ResponsiveContainer,
} from "recharts";
import { apiGet } from "../api";

export default function PostsPage() {
  const [posts, setPosts] = useState([]);
  const [err, setErr] = useState(null);

  useEffect(() => {
    apiGet("/posts")
      .then(setPosts)
      .catch((e) => setErr(String(e)));
  }, []);

  if (err) return <p style={{ color: "#f28b82" }}>{err}</p>;

  const chartData = posts.map((p) => ({
    name: `#${p.id} ${p.platform}`,
    job: p.job_id,
  }));

  return (
    <div>
      <h1>Posts</h1>
      <p style={{ opacity: 0.8 }}>Published rows (Postiz). Metrics poller is a stub.</p>
      <ul>
        {posts.map((p) => (
          <li key={p.id}>
            Job {p.job_id} — {p.platform} — {p.status}{" "}
            {p.postiz_post_id ? <code>{p.postiz_post_id}</code> : null}
          </li>
        ))}
      </ul>
      {chartData.length > 0 && (
        <div style={{ height: 240, marginTop: 24 }}>
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#2a2f3a" />
              <XAxis dataKey="name" stroke="#9aa0a6" />
              <YAxis dataKey="job" stroke="#9aa0a6" />
              <Tooltip contentStyle={{ background: "#1a1d24", border: "1px solid #2a2f3a" }} />
              <Line type="monotone" dataKey="job" stroke="#8ab4f8" dot />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
