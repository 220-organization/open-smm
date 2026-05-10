const base = process.env.REACT_APP_API_BASE_URL || "";

export async function apiGet(path) {
  const r = await fetch(`${base}/api${path}`);
  if (!r.ok) throw new Error(`${path} ${r.status}`);
  return r.json();
}

export async function apiPost(path, body) {
  const r = await fetch(`${base}/api${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!r.ok) throw new Error(`${path} ${r.status}`);
  return r.json();
}

export async function apiPatch(path, body) {
  const r = await fetch(`${base}/api${path}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(`${path} ${r.status}`);
  return r.json();
}
