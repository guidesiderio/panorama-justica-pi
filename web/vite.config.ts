import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Site estático: os agregados ficam em public/dados e são lidos com fetch.
export default defineConfig({
  plugins: [react()],
  base: '/',
  // Observable Plot traz o d3 junto (~170 KiB gzip); um bloco só é aceitável para um painel estático.
  build: { chunkSizeWarningLimit: 700 },
})
