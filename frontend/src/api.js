import { auth } from "./firebase";

export async function post(url, body) {
  const token = await auth.currentUser.getIdToken();
  const r = await fetch(url, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body,
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.detail || "Servidor indisponível.");
  return data;
}
