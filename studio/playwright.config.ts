import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { execFileSync } from 'node:child_process';
import { defineConfig } from '@playwright/test';

const ports = process.env.LOGOS_E2E_PORTS ?? execFileSync('python', ['-c', `
import socket
with socket.socket() as api, socket.socket() as ui:
    api.bind(('127.0.0.1', 0))
    ui.bind(('127.0.0.1', 0))
    print(f'{api.getsockname()[1]} {ui.getsockname()[1]}')
`], { encoding: 'utf8' }).trim();

process.env.LOGOS_E2E_PORTS = ports;

const workspaceDB = join(
  mkdtempSync(join(tmpdir(), 'logos-e2e-')),
  'workspace.sqlite3'
);

const [apiPort, uiPort] = ports.split(' ').map(Number);
const apiURL = `http://127.0.0.1:${apiPort}`;
const uiURL = `http://127.0.0.1:${uiPort}`;

export default defineConfig({
  testDir: './tests',
  timeout: 120000,
  use: {
    baseURL: uiURL,
    browserName: 'chromium',
    trace: 'retain-on-failure',
  },
  webServer: process.env.LOGOS_E2E_PRODUCTION === '1' ? [
    {
      command: `cd .. && python -m logos.api.production --port ${uiPort}`,
      env: {
        LOGOS_STUDIO_PORT: String(uiPort),
        LOGOS_WORKSPACE_URL: '',
        LOGOS_WORKSPACE_DB: workspaceDB
      },
      url: `${uiURL}/api/health`,
      reuseExistingServer: false,
      timeout: 120000,
    },
  ] : [
    {
      command: `cd .. && python -m uvicorn logos.api.app:app --host 127.0.0.1 --port ${apiPort}`,
      env: {
        LOGOS_STUDIO_PORT: String(uiPort),
        LOGOS_WORKSPACE_URL: '',
        LOGOS_WORKSPACE_DB: workspaceDB
      },
      url: `${apiURL}/api/health`,
      reuseExistingServer: false,
      timeout: 120000,
    },
    {
      command: `npm run dev -- --port ${uiPort} --strictPort`,
      env: { LOGOS_API_PORT: String(apiPort) },
      url: uiURL,
      reuseExistingServer: false,
      timeout: 120000,
    },
  ],
});
