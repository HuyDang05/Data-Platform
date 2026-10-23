import react from '@vitejs/plugin-react';
import {defineConfig} from 'vite';

const managementApiTarget = process.env.MANAGEMENT_API_TARGET ?? 'http://127.0.0.1:8000';

export default defineConfig({
  plugins: [react()],
  preview: {
    port: 4173,
    strictPort: true,
    proxy: {'/api/management': {target: managementApiTarget, changeOrigin: false}},
  },
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      '/api/management': {target: managementApiTarget, changeOrigin: false},
    },
  },
});
