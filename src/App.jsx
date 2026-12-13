import { useEffect, useState } from "react";
import { onAuthStateChanged } from "firebase/auth";
import { auth } from "./firebase";
import Splash from "./screens/Splash.jsx";
import Login from "./screens/Login.jsx";
import Home from "./screens/Home.jsx";

export default function App() {
  const [user, setUser] = useState(undefined); // undefined = verificando
  const [splash, setSplash] = useState(true);

  useEffect(() => onAuthStateChanged(auth, setUser), []);
  useEffect(() => {
    const t = setTimeout(() => setSplash(false), 3000);
    return () => clearTimeout(t);
  }, []);

  if (splash || user === undefined) return <Splash />;
  return user ? <Home user={user} /> : <Login />;
}
