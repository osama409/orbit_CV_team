import fs from 'node:fs'
import path from 'node:path'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const realRoot = fs.realpathSync(__dirname)

export default defineConfig({
  root: realRoot,
  plugins: [react()],
  resolve: {
    preserveSymlinks: true,
  },
  build: {
    outDir: path.resolve(realRoot, 'dist'),
    emptyOutDir: true,
  },
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})
