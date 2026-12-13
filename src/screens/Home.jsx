import { useState } from "react";
import { signOut } from "firebase/auth";
import { auth } from "../firebase";
import Chat from "./Chat.jsx";
import Video from "./Video.jsx";
import Editor from "./Editor.jsx";

export default function Home({ user }) {
  const [tela, setTela] = useState("home");
  const voltar = () => setTela("home");

  if (tela === "chat") return <Chat onBack={voltar} />;
  if (tela === "video") return <Video onBack={voltar} />;
  if (tela === "editor") return <Editor onBack={voltar} />;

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
        <button className="primary" onClick={() => setTela("editor")}>✂️ Editar vídeo</button>
      </section>
    </main>
  );
}
