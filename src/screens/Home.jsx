import Chat from "./Chat.jsx";
import { useState } from "react";
import { signOut } from "firebase/auth";
import { auth } from "../firebase";

export default function Home({ user }) {
  const [aviso, setAviso] = useState("");
const [criando, setCriando] = useState(false);
if (criando) return <Chat onBack={() => setCriando(false)} />;  

  return (
    <main className="home">
      <header>
        <img src={user.photoURL} alt="" referrerPolicy="no-referrer" />
        <strong>{user.displayName}</strong>
        <button onClick={() => setCriando(true)}
      </header>
      <section>
        <button className="primary" onClick={() => setAviso("O chat de criação chega na etapa 2.")}>
          + Criar
        </button>
        <button onClick={() => setAviso("O histórico será ligado junto com o chat.")}>
          Histórico
        </button>
        <p>{aviso}</p>
      </section>
    </main>
  );
}
