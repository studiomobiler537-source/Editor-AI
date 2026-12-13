import { useState } from "react";
import { auth } from "../firebase";

const styles = ["YouTube", "TikTok", "Shorts", "Reels", "Cinematográfico",
  "Gameplay", "Vlog", "Documentário", "Personalizado"];

async function api(url, options = {}) {
  const token = await auth.currentUser.getIdToken();
  const r = await fetch(url, { ...options, headers: { Authorization: `Bearer ${token}` } });
  if (!r.ok) throw new Error(`Falha no editor (${r.status}).`);
  return r;
}

export default function Editor({ onBack }) {
  const [video, setVideo] = useState(null);
  const [music, setMusic] = useState(null);
  const [style, setStyle] = useState("YouTube");
  const [request, setRequest] = useState("");
  const [state, setState] = useState("");
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState(false);

  async function start() {
    setBusy(true); setUrl(""); setState("Enviando");
    try {
      const form = new FormData();
      form.append("video", video);
      if (music) form.append("music", music);
      form.append("style", style);
      form.append("request", `Estilo ${style}. ${request}`);
      const { id } = await (await api("/api/edit", { method: "POST", body: form })).json();
      for (;;) {
        const job = await (await api(`/api/edit/${id}`)).json();
        if (job.state === "Erro") throw new Error(job.error);
        setState(job.state);
        if (job.state === "Concluído") break;
        await new Promise((ok) => setTimeout(ok, 3000));
      }
      const blob = await (await api(`/api/edit/${id}/file`)).blob();
      setUrl(URL.createObjectURL(blob));
    } catch (e) {
      setState(e.message);
    }
    setBusy(false);
  }

  return (
    <main className="chat">
      <button onClick={onBack} disabled={busy}>← Voltar</button>
      <label>Vídeo: <input type="file" accept="video/*" onChange={(e) => setVideo(e.target.files[0])} /></label>
      <label>Música (opcional): <input type="file" accept="audio/*" onChange={(e) => setMusic(e.target.files[0])} /></label>
      <select value={style} onChange={(e) => setStyle(e.target.value)}>
        {styles.map((s) => <option key={s}>{s}</option>)}
      </select>
      <textarea rows="3" value={request} placeholder="O que você quer na edição?"
        onChange={(e) => setRequest(e.target.value)} />
      <button className="primary" onClick={start} disabled={busy || !video}>Editar vídeo</button>
      <p>{state}</p>
      <div className="msgs">
        {url && (
          <>
            <video src={url} controls playsInline style={{ width: "100%" }} />
            <a href={url} download="editado.mp4" style={{ color: "#c4b5fd" }}>⬇ Baixar</a>
          </>
        )}
      </div>
    </main>
  );
}
