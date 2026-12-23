/// <reference types="vitest/config" />
import path from "node:path";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "vite";
import csp from "./csp.json" with { type: "json" }; // the one policy: CloudFront sends the same file (infra/console)

const SERVICE = process.env.SERVICE_URL ?? "http://127.0.0.1:18090";
const LIVE_SITE = "https://d5m79jfuo76r4.cloudfront.net"; // public; only the daily track-record file is read
const proxy = {
  "/api": { target: SERVICE, changeOrigin: true },
  "/data/track_record.json": { target: LIVE_SITE, changeOrigin: true },
};

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": path.resolve(import.meta.dirname, "src") } },
  server: { proxy },
  preview: { proxy, headers: { "Content-Security-Policy": csp.join("; ") } },
  build: { target: "es2022", sourcemap: false, assetsInlineLimit: 0 },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    include: ["src/**/*.test.{ts,tsx}"],
    css: false,
    server: { deps: { inline: [/console-kit/] } }, // the kit ships TypeScript source
  },
});
