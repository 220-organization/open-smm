import React, { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { apiGet, apiPost } from "../api";

export default function JobDetailPage() {
  const { id } = useParams();
  const [detail, setDetail] = useState(null);
  const [err, setErr] = useState(null);

  const load = useCallback(() => {
    setErr(null);
    apiGet(`/jobs/${id}`)
      .then(setDetail)
      .catch((e) => setErr(String(e)));
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  const regen = () => {
    apiPost(`/jobs/${id}/regenerate`, {})
      .then(() => load())
      .catch((e) => setErr(String(e)));
  };

  if (err) return <p style={{ color: "#f28b82" }}>{err}</p>;
  if (!detail) return <p>Loading…</p>;

  const job = detail.job;
  const errMsg = job.error_message;
  const v = detail.video;

  return (
    <div>
      <p>
        <Link to="/">← Inbox</Link>
      </p>
      <h1>Job #{job.id}</h1>
      <p>
        Status: <strong>{job.status}</strong>
      </p>
      {errMsg ? (
        <div
          style={{
            marginTop: 12,
            padding: 12,
            borderRadius: 8,
            background: "#2d1f1f",
            border: "1px solid #f28b82",
            fontSize: 13,
          }}
        >
          <strong>Error</strong>
          <pre style={{ whiteSpace: "pre-wrap", margin: "8px 0 0", fontFamily: "inherit" }}>{errMsg}</pre>
        </div>
      ) : null}
      <button type="button" onClick={regen} style={{ marginTop: 16 }}>
        Regenerate
      </button>
      {v && (
        <div style={{ marginTop: 16 }}>
          <h3>Preview</h3>
          <video
            controls
            width={320}
            src={`${process.env.REACT_APP_API_BASE_URL || ""}/api/jobs/${id}/video`}
            style={{ borderRadius: 8, maxWidth: "100%" }}
          />
          <p style={{ fontSize: 12, opacity: 0.7, marginTop: 8 }}>
            Path on API: <code>{v.mp4_path}</code>
          </p>
        </div>
      )}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16, marginTop: 24 }}>
        {(detail.captions || []).map((c) => (
          <div key={c.id} style={{ background: "#1a1d24", padding: 12, borderRadius: 8 }}>
            <h3>{c.platform}</h3>
            <pre style={{ whiteSpace: "pre-wrap", fontSize: 13 }}>{c.body}</pre>
            {c.hashtags?.length ? <p>{c.hashtags.join(" ")}</p> : null}
            {c.suggested_sound ? <p style={{ fontSize: 12 }}>Sound: {c.suggested_sound}</p> : null}
          </div>
        ))}
      </div>
      {detail.analysis && (
        <div style={{ marginTop: 24 }}>
          <h3>Analysis</h3>
          <pre style={{ fontSize: 12, background: "#1a1d24", padding: 12, borderRadius: 8, overflow: "auto" }}>
            {JSON.stringify(detail.analysis, null, 2)}
          </pre>
        </div>
      )}
    </div>
  );
}
