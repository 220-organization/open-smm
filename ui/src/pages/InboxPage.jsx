import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiGet } from "../api";

const statusColor = {
  pending: "#888",
  downloading: "#6ab7ff",
  analyzing: "#6ab7ff",
  rendering: "#c58af9",
  captioning: "#c58af9",
  awaiting_approval: "#fbbc04",
  posting: "#fbbc04",
  posted: "#81c995",
  failed: "#f28b82",
  rejected: "#f28b82",
  needs_clarification: "#fdd663",
};

export default function InboxPage() {
  const [jobs, setJobs] = useState([]);
  const [err, setErr] = useState(null);

  useEffect(() => {
    apiGet("/jobs")
      .then(setJobs)
      .catch((e) => setErr(String(e)));
  }, []);

  if (err) return <p style={{ color: "#f28b82" }}>{err}</p>;

  return (
    <div>
      <h1>Inbox</h1>
      <p style={{ opacity: 0.8 }}>
        Recent media jobs (newest first). Use <strong>Open</strong> for full status, API error text, and preview when
        available.
      </p>
      <table style={{ width: "100%", borderCollapse: "collapse", marginTop: 16 }}>
        <thead>
          <tr style={{ textAlign: "left", borderBottom: "1px solid #2a2f3a" }}>
            <th>ID</th>
            <th>Status</th>
            <th>Updated</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {jobs.map((j) => (
            <tr key={j.id} style={{ borderBottom: "1px solid #1e222a" }}>
              <td>{j.id}</td>
              <td>
                <span
                  style={{
                    padding: "2px 8px",
                    borderRadius: 999,
                    background: statusColor[j.status] || "#444",
                    color: "#0f1115",
                    fontSize: 12,
                    fontWeight: 600,
                  }}
                >
                  {j.status}
                </span>
              </td>
              <td style={{ fontSize: 13, opacity: 0.85 }}>{j.updated_at}</td>
              <td>
                <Link to={`/jobs/${j.id}`}>Open</Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
