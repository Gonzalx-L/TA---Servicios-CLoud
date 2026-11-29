import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  // En desarrollo (npm run dev) las consultas van a la web de Python.
  server: { proxy: { "/api": "http://127.0.0.1:7860" } },
});
