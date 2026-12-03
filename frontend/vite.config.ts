/// <reference types="vitest/config" />
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'node:path'

const apiTarget = process.env.VITE_API_PROXY_TARGET ?? 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, 'src'),
    },
  },
  server: {
    port: 3000,
    host: true,
    proxy: {
      '/api': {
        target: apiTarget,
        changeOrigin: true,
      },
      '/ws': {
        target: apiTarget,
        changeOrigin: true,
        ws: true,
      },
    },
  },
  test: {
    include: ['src/**/*.{spec,test}.{ts,tsx}'],
    environment: 'jsdom',
    globals: true,
    setupFiles: './src/tests/setup.ts',
    css: false,
  },
  build: {
    outDir: 'dist',
    sourcemap: false,
    chunkSizeWarningLimit: 1200,
    rollupOptions: {
      output: {
        // Split only the two heaviest standalone charting libs. React and its
        // peer consumers stay in the default bundle to avoid cross-chunk CJS
        // interop breakage (react-grid-layout / react-draggable).
        manualChunks(id: string) {
          if (!id.includes('node_modules')) return null
          if (id.includes('echarts')) return 'echarts'
          if (id.includes('lightweight-charts')) return 'charts-lwc'
          return null
        },
      },
    },
  },
})
