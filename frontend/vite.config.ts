import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { resolve } from 'path'

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue()],
  base: '/static/',
  build: {
    outDir: 'dist',
    manifest: true,
    rollupOptions: {
      input: {
        main: resolve(__dirname, 'src/main.ts'),
      }
    }
  },
  server: {
    port: 5173,
    host: 'localhost',
    strictPort: true,
    headers: {
      'Access-Control-Allow-Origin': '*',
    }
  }
})
