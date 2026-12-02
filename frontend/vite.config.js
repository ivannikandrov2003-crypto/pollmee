import { defineConfig, loadEnv } from "vite";
import vue from "@vitejs/plugin-vue";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  return {
    plugins: [vue()],
    server: {
      port: 5173,
      proxy: { "/api": { target: process.env.VITE_API_BASE || env.VITE_API_BASE || "http://127.0.0.1:8001", changeOrigin: true } },
    },
  };
});
