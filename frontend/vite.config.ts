import { defineConfig } from 'vitest/config'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    proxy: { '/api': 'http://127.0.0.1:8766' },
  },
  test: {
    coverage: { include: ['src/**/*.ts', 'src/**/*.vue'], exclude: ['src/**/*.d.ts'] },
    environment: 'jsdom',
    include: ['tests/*.test.ts'],
  },
})
