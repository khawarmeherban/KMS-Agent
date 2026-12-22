import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  server: {
    // Requests from the page to /api go to the Python server in server/main.py
    proxy: { '/api': 'http://127.0.0.1:8100' },
  },
})
