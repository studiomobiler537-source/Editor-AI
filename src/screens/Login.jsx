import { useState } from "react";
import { signInWithPopup } from "firebase/auth";
import { auth, google } from "../firebase";
import Logo from "../components/Logo.jsx";

const erros = {
  "auth/popup-closed-by-user": "Você fechou a janela antes de entrar.",
  "auth/popup-blocked": "O navegador bloqueou a janela. Libere pop-ups.",
  "auth/network-request-failed": "Sem conexão. Verifique a internet.",
  "auth/unauthorized-domain": "Este endereço não está autorizado no Firebase.",
};

export default function Login() {
  const [erro, setErro] = useState("");

  async function entrar() {
    setErro("");
    try {
      await signInWithPopup(auth, google);
    } catch (e) {
      setErro(erros[e.code] ?? `Não foi possível entrar (${e.code}).`);
    }
  }

  return (
    <main className="center">
      <Logo />
      <p>Entre com sua conta para usar a plataforma.</p>
      <button className="primary" onClick={entrar}>Entrar com Google</button>
      {erro && <p className="error">{erro}</p>}
    </main>
  );
}
