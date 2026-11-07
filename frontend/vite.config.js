import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

// В режиме разработки все запросы к /api, /media и /ws Vite пересылает
// в Django. Поэтому фронтенду не нужен CORS и не нужно знать адрес backend.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const backend = env.BACKEND_URL || 'http://127.0.0.1:8000'
  // Чат (WebSocket). С runserver — тот же адрес; с run_local.sh — Daphne на :8001
  const wsBackend = env.WS_BACKEND_URL || backend

  return {
    plugins: [react()],
    server: {
      port: 5173,
      // changeOrigin: false — Django видит адрес сайта (localhost:5173)
      // и строит ссылки на картинки через этот же адрес
      proxy: {
        '/api': { target: backend, changeOrigin: false },
        '/media': { target: backend, changeOrigin: false },
        '/ws': { target: wsBackend.replace(/^http/, 'ws'), ws: true, changeOrigin: false },
      },
    },
  }
})
