import react from '@vitejs/plugin-react';
import {defineConfig} from 'vite';

const managementApiTarget = process.env.MANAGEMENT_API_TARGET ?? 'http://127.0.0.1:8000';

// The browser only talks to the Control Plane gateway (/api/management) and the public
// foundation health route. Layer 4 is reached through /api/management/v1/knowledge/*, so the
// Layer 4 bearer token never reaches the browser.
const apiProxy = {
  '/api/management': {target: managementApiTarget, changeOrigin: false},
  '/health': {target: managementApiTarget, changeOrigin: false},
};

export default defineConfig({
  plugins: [react()],
  preview: {
    port: 4173,
    strictPort: true,
    proxy: apiProxy,
  },
  server: {
    port: 5173,
    strictPort: true,
    proxy: apiProxy,
  },
});
