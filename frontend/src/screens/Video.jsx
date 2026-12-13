import { useEffect, useState } from "react";
import { auth } from "../firebase";

async function api(url, options = {}) {
  const token = await auth.currentUser.getIdToken();
  const r = await fetch(url, {
    ...options,
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
  });
  if (!r.ok) {
    const d = await r.json().catch(() => ({}));
    throw new Error(typeof d.detail === "string" ? d.detail : "Falha no servidor de vídeo.");
  }
  return r;
}

const done = ["Concluído", "Cancelado", "Erro"];

export default function Video({ onBack }) {
  const key = `video:${auth.currentUser.uid}`;
  const [prompt, setPrompt] = useState("");
  const [seconds, setSeconds] = useState(5);
  const [id, setId] = useState(() => localStorage.getItem(key));
  const [job, setJob] = useState(null);
  const [url, setUrl] = useState("");
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);

  useEffect(() => {
    if (!id) return;
    let stop = false, timer, objectUrl;
    async function check() {
      try {
        const data = await (await api(`/api/video/${id}`)).json();
        if (stop) return;
        setJob(data); setError("");
        if (data.state === "Concluído") {
          const blob = await (await api(`/api/video/${id}/file`)).blob();
          if (stop) return;
          objectUrl = URL.createObjectURL(blob);
          setUrl(objectUrl);
          return;
        }
        if (done.includes(data.state)) return;
      } catch (e) {
        if (!stop) setError(e.message);
      }
      if (!stop) timer = setTimeout(check, 3000);
    }
    check();
    return () => {
      stop = true;
      clearTimeout(timer);
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [id]);

  async function create() {
    setSending(true); setError("");
    try {
      const data = await (await api("/api/video", {
        method: "POST",
        body: JSON.stringify({ prompt, seconds: Number(seconds) }),
      })).json();
      localStorage.setItem(key, data.id);
      setUrl(""); setJob(data); setId(data.id);
    } catch (e) {
      setError(e.message);
    }
    setSending(false);
  }

  async function cancel() {
    try {
      await api(`/api/video/${id}`, { method: "DELETE" });
    } catch (e) {
      setError(e.message);
    }
  }

  const running = job && !done.includes(job.state);

  return (
    <main className="chat">
      <button onClick={onBack}>← Voltar</button>
      <div className="msgs">
        {running && (
          <div style={{ background: "#333", borderRadius: 14, padding: 40, textAlign: "center" }}>
            <p>⏳ {job.state}</p>
            {job.parts && <p>Parte {job.part} de {job.parts}, passo {job.step} de {job.steps}</p>}
            {job.minutes_left > 0 && <p>Restam cerca de {job.minutes_left} min</p>}
            <button onClick={cancel}>Cancelar</button>
          </div>
        )}
        {url && (
          <>
            <video src={url} controls playsInline style={{ width: "100%" }} />
            <a href={url} download="video.mp4" style={{ color: "#c4b5fd" }}>⬇ Baixar</a>
          </>
        )}
        {job?.state === "Erro" && <p className="error">{job.error}</p>}
        {job?.state === "Cancelado" && <p>Geração cancelada.</p>}
      </div>
      {error && <p className="error">{error}</p>}
      <textarea rows="3" value={prompt} placeholder="Descreva o vídeo"
        onChange={(e) => setPrompt(e.target.value)} />
      <label>
        Duração em segundos:{" "}
        <input type="number" min="1" value={seconds} onChange={(e) => setSeconds(e.target.value)} />
      </label>
      <button className="primary" onClick={create}
        disabled={sending || running || !prompt.trim() || !(Number(seconds) > 0)}>
        Gerar vídeo
      </button>
    </main>
  );
      }
