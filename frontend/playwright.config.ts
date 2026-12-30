import { defineConfig } from '@playwright/test'
export default defineConfig({
  testDir: './tests',
  testMatch: '*.e2e.ts',
  workers: 1,
  use: { channel: process.env.CHROME_CHANNEL || undefined },
  webServer: [
    {
      command:
        '../backend/.venv/bin/python -m uvicorn app.main:app --app-dir ../backend --host 127.0.0.1 --port 8766',
      url: 'http://127.0.0.1:8766/api/v1/health',
    },
    { command: 'pnpm dev', url: 'http://127.0.0.1:5173' },
  ],
})
