import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const backendUrl = process.env.VITE_BACKEND_URL || "http://localhost:18000";
const devPort = parseInt(process.env.VITE_DEV_PORT || "13000", 10);

export default defineConfig({
  plugins: [react()],
  server: {
    port: devPort,
    host: "0.0.0.0",
    proxy: {
      "/api": backendUrl,
      "/ws": { target: backendUrl.replace("http", "ws"), ws: true },
    },
  },
});
