import { useRef, useState } from "react";
import { post } from "./api";

export function useVoice(text, setText, setError) {
  const [state, setState] = useState("idle"); // idle | recording | finishing
  const rec = useRef(null);
  const seq = useRef(0);

  async function start() {
    setError("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const r = new MediaRecorder(stream);
      const chunks = [];
      const base = text ? text + " " : "";

      async function send() {
        if (!chunks.length) return;
        const n = ++seq.current;
        const form = new FormData();
        const ext = r.mimeType.includes("mp4") ? "mp4" : "webm";
        form.append("audio", new Blob(chunks, { type: r.mimeType }), `voz.${ext}`);
        try {
          const d = await post("/api/transcribe", form);
          if (n === seq.current) setText(base + d.text.trim());
        } catch (e) {
          setError(e.message);
        }
      }

      r.ondataavailable = (e) => chunks.push(e.data);
      const timer = setInterval(send, 5000);
      r.onstop = async () => {
        clearInterval(timer);
        stream.getTracks().forEach((t) => t.stop());
        await send();
        setState("idle");
      };
      r.start(1000);
      rec.current = r;
      setState("recording");
    } catch {
      setError("Não consegui acessar o microfone. Verifique a permissão.");
    }
  }

  function stop() {
    setState("finishing");
    rec.current.stop();
  }

  return { state, start, stop };
}
