import { useState } from "react";
import { post } from "../api";
import { useVoice } from "../useVoice";
import { auth } from "../firebase";

export default function Chat({ onBack }) {
  const [msgs, setMsgs] = useState([]);
  const [text, setText] = useState("");
  const [file, setFile] = useState(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const voice = useVoice(text, setText, setError);

  async function send() {
    const mine = { role: "user", text: text.trim() || "Analise este arquivo.", file: file?.name };
    const history = [...msgs, mine];
    const form = new FormData();
    const clean = history.map(({ generated, ...m }) => m);
    form.append("history", new Blob([JSON.stringify(clean)]), "history.json");
    if (file) form.append("file", file);
    setMsgs(history); setText(""); setError(""); setBusy("Processando…");
    try {
      const d = await post("/api/chat", form);
      setMsgs([...msgs,
        { ...mine, images: d.images.length ? d.images : undefined, note: d.note },
        { role: "assistant", text: d.reply }]);
      setFile(null);
    } catch (e) {
      setMsgs(msgs); setText(mine.text); setError(e.message);
    }
    setBusy("");
  }

  async function createImage() {
    const mine = { role: "user", text: text.trim() };
    setMsgs([...msgs, mine]); setText(""); setError(""); setBusy("Gerando imagem…");
    try {
      const token = await auth.currentUser.getIdToken();
      const r = await fetch("/api/image", {
        method: "POST",
        headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
        body: JSON.stringify({ prompt: mine.text }),
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(d.detail || "Servidor indisponível.");
      setMsgs([...msgs, mine, {
        role: "assistant", text: "Imagem pronta.",
        note: `[Imagem gerada com o prompt: ${d.prompt}]`, generated: d.image,
      }]);
    } catch (e) {
      setMsgs(msgs); setText(mine.text); setError(e.message);
    }
    setBusy("");
  }

  const locked = Boolean(busy) || voice.state !== "idle";

  return (
    <main className="chat">
      <button onClick={onBack}>← Voltar</button>
      <div className="msgs">
        {msgs.map((m, i) => (
          <div key={i} className={`msg ${m.role}`}>
            {m.file && <small>📎 {m.file}</small>}
            {m.text}
            {m.generated && (
              <>
                <img src={m.generated} alt="Imagem gerada" />
                <a href={m.generated} download={`imagem-${i}.jpg`}>⬇ Baixar</a>
              </>
            )}
          </div>
        ))}
        {busy && <div className="msg assistant">{busy}</div>}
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
        <button disabled={Boolean(busy) || voice.state === "finishing"}
          onClick={voice.state === "recording" ? voice.stop : voice.start}>
          {voice.state === "recording" ? "⏹" : "🎤"}
        </button>
        <button onClick={createImage} disabled={locked || !text.trim() || Boolean(file)}>
          🎨
        </button>
        <button className="primary" onClick={send} disabled={locked || (!text.trim() && !file)}>
          Enviar
        </button>
      </div>
    </main>
  );
}
