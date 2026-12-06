import fs from 'node:fs'
import path from 'node:path'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const realRoot = fs.realpathSync(__dirname)

export default defineConfig({
  root: realRoot,
  base: './',
  plugins: [react()],
  resolve: {
    preserveSymlinks: true,
  },
  build: {
    outDir: path.resolve(realRoot, 'dist'),
    emptyOutDir: true,
  },
})
