import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api/video": "http://localhost:8001",
      "/api/edit": "http://localhost:8002",
      "/api": "http://localhost:8000",
    },
  },
});
