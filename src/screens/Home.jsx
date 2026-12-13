import { useState } from "react";
import { signOut } from "firebase/auth";
import { auth } from "../firebase";
import Chat from "./Chat.jsx";

export default function Home({ user }) {
  const [aviso, setAviso] = useState("");
  const [criando, setCriando] = useState(false);

  if (criando) return <Chat onBack={() => setCriando(false)} />;

  return (
    <main className="home">
      <header>
        <img src={user.photoURL} alt="" referrerPolicy="no-referrer" />
        <strong>{user.displayName}</strong>
        <button onClick={() => signOut(auth)}>Sair</button>
      </header>
      <section>
        <button className="primary" onClick={() => setCriando(true)}>
          + Criar
        </button>
        <button onClick={() => setAviso("O histórico ainda não foi implementado.")}>
          Histórico
        </button>
        <p>{aviso}</p>
      </section>
    </main>
  );
}
