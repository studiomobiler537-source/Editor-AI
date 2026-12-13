import { useState } from "react";
import { post } from "../api";
import { useVoice } from "../useVoice";

export default function Chat({ onBack }) {
  const [msgs, setMsgs] = useState([]);
  const [text, setText] = useState("");
  const [file, setFile] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const voice = useVoice(text, setText, setError);

  async function send() {
    const mine = { role: "user", text: text.trim() || "Analise este arquivo.", file: file?.name };
    const history = [...msgs, mine];
    const form = new FormData();
    form.append("history", new Blob([JSON.stringify(history)]), "history.json");
    if (file) form.append("file", file);
    setMsgs(history); setText(""); setBusy(true); setError("");
    try {
      const d = await post("/api/chat", form);
      setMsgs([...msgs, { ...mine, images: d.images.length ? d.images : undefined, note: d.note },
               { role: "assistant", text: d.reply }]);
      setFile(null);
    } catch (e) {
      setMsgs(msgs); setText(mine.text); setError(e.message);
    }
    setBusy(false);
  }

  return (
    <main className="chat">
      <button onClick={onBack}>← Voltar</button>
      <div className="msgs">
        {msgs.map((m, i) => (
          <div key={i} className={`msg ${m.role}`}>
            {m.file && <small>📎 {m.file}</small>}
            {m.text}
          </div>
        ))}
        {busy && <div className="msg assistant">Processando…</div>}
      </div>
      {error && <p className="error">{error}</p>}
      {file && <small>📎 {file.name} <button onClick={() => setFile(null)}>×</button></small>}
      <textarea rows="3" value={text} placeholder="Escreva sua mensagem"
        readOnly={voice.state !== "idle"} onChange={(e) => setText(e.target.value)} />
      <div className="actions">
        <label className="attach">+
          <input type="file" accept="image/*,video/*" hidden
            onChange={(e) => { setFile(e.target.files[0] ?? null); e.target.value = ""; }} />
        </label>
        <button disabled={busy || voice.state === "finishing"}
          onClick={voice.state === "recording" ? voice.stop : voice.start}>
          {voice.state === "recording" ? "⏹ Parar" : "🎤"}
        </button>
        <button className="primary" onClick={send}
          disabled={busy || voice.state !== "idle" || (!text.trim() && !file)}>
          Enviar
        </button>
      </div>
    </main>
  );
}
