import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'node:url'
import { stageSiteAssets } from './scripts/site-assets.mjs'

const stage = await stageSiteAssets(fileURLToPath(new URL('.', import.meta.url)))
process.once('exit', stage.cleanup)

export default defineConfig({
  plugins: [react()],
  base: './',
  publicDir: stage.publicDir,
  define: { __DUCKDB_RUNTIME__: JSON.stringify(stage.runtime) },
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          react: ['react', 'react-dom'],
          charts: ['echarts/core', 'echarts/charts', 'echarts/components', 'echarts/renderers', 'echarts/features', 'echarts-for-react/lib/core'],
          table: ['@tanstack/react-table'],
        },
      },
    },
  },
  server: { watch: { ignored: ['**/.venv/**', '**/__pycache__/**', '**/.pytest_cache/**', '**/target/**'] } },
})
