import React, { useEffect, useState } from "react";
import { apiGet, apiPatch } from "../api";

export default function BrandPage() {
  const [voices, setVoices] = useState([]);
  const [err, setErr] = useState(null);
  const [tone, setTone] = useState("");
  const [examples, setExamples] = useState("");

  useEffect(() => {
    apiGet("/brand-voices")
      .then((v) => {
        setVoices(v);
        const active = v.find((x) => x.active) || v[0];
        if (active) {
          setTone(active.tone || "");
          setExamples((active.example_captions || []).join("\n"));
        }
      })
      .catch((e) => setErr(String(e)));
  }, []);

  const save = () => {
    const active = voices.find((x) => x.active) || voices[0];
    if (!active) return;
    const body = {
      tone,
      example_captions: examples.split("\n").map((s) => s.trim()).filter(Boolean),
    };
    apiPatch(`/brand-voices/${active.id}`, body)
      .then(() => apiGet("/brand-voices"))
      .then(setVoices)
      .catch((e) => setErr(String(e)));
  };

  if (err) return <p style={{ color: "#f28b82" }}>{err}</p>;

  return (
    <div>
      <h1>Brand voice</h1>
      <p style={{ opacity: 0.8 }}>Active profile used for Claude captions.</p>
      <label style={{ display: "block", marginTop: 12 }}>
        Tone
        <textarea
          style={{ width: "100%", minHeight: 80, marginTop: 6, background: "#1a1d24", color: "#e8eaed", border: "1px solid #2a2f3a" }}
          value={tone}
          onChange={(e) => setTone(e.target.value)}
        />
      </label>
      <label style={{ display: "block", marginTop: 12 }}>
        Example captions (one per line)
        <textarea
          style={{ width: "100%", minHeight: 120, marginTop: 6, background: "#1a1d24", color: "#e8eaed", border: "1px solid #2a2f3a" }}
          value={examples}
          onChange={(e) => setExamples(e.target.value)}
        />
      </label>
      <button type="button" style={{ marginTop: 12 }} onClick={save}>
        Save
      </button>
    </div>
  );
}
