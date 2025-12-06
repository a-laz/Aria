import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    host: true, // Allow external connections
    allowedHosts: [
      'add.ngrok.app',
      'localhost',
      '.ngrok.app', // Allow all ngrok subdomains
      '.ngrok.io',  // Allow legacy ngrok domains
    ],
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})

