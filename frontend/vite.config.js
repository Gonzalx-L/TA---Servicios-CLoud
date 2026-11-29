import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    proxy: {
      '/api': {
        // La web de Python (puerto 7860) atiende /api y pasa las consultas a n8n.
        target: 'http://127.0.0.1:7860',
        changeOrigin: true,
      }
    }
  }
})
