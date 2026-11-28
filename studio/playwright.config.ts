import { defineConfig } from '@playwright/test';
export default defineConfig({
 testDir: './tests', timeout: 120000,
 use: {baseURL:'http://127.0.0.1:5173', browserName:'chromium'},
 webServer: [
  {command:'cd .. && python -m uvicorn logos.api.app:app --host 127.0.0.1 --port 8000',url:'http://127.0.0.1:8000/api/health',reuseExistingServer:!process.env.CI},
  {command:'npm run dev',url:'http://127.0.0.1:5173',reuseExistingServer:!process.env.CI},
 ],
});
