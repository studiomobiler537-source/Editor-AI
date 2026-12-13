import { useState } from "react";
import { signOut } from "firebase/auth";
import { auth } from "../firebase";
import Chat from "./Chat.jsx";
import Video from "./Video.jsx";

export default function Home({ user }) {
  const [tela, setTela] = useState("home");
  const [aviso, setAviso] = useState("");
  const voltar = () => setTela("home");

  if (tela === "chat") return <Chat onBack={voltar} />;
  if (tela === "video") return <Video onBack={voltar} />;

  return (
    <main className="home">
      <header>
        <img src={user.photoURL} alt="" referrerPolicy="no-referrer" />
        <strong>{user.displayName}</strong>
        <button onClick={() => signOut(auth)}>Sair</button>
      </header>
      <section>
        <button className="primary" onClick={() => setTela("chat")}>+ Criar</button>
        <button className="primary" onClick={() => setTela("video")}>🎬 Criar vídeo</button>
        <button onClick={() => setAviso("O histórico ainda não foi implementado.")}>
          Histórico
        </button>
        <p>{aviso}</p>
      </section>
    </main>
  );
}
