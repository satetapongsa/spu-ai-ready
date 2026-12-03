import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development the backend runs on :8300 (docker compose); in production a Cloudflare Pages Function
// (functions/[[path]].ts) forwards the same paths to the backend on Render.
const backend = process.env.BACKEND_URL ?? "http://localhost:8300";
const proxied = ["/api", "/llms.txt", "/llms-full.txt", "/robots.txt", "/sitemap.xml"];

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: Object.fromEntries(proxied.map((p) => [p, { target: backend, changeOrigin: true }])),
  },
});
