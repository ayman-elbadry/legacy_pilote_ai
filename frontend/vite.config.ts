import react from '@vitejs/plugin-react';
import tailwind from '@tailwindcss/vite';
import { defineConfig } from 'vitest/config';
import {Agent} from 'node:http';

// Avoid reusing upstream sockets across the local API's shorter keep-alive timeout.
const localApi={target:'http://127.0.0.1:8000',agent:new Agent({keepAlive:false})};

export default defineConfig({
  plugins: [react(), tailwind()],
  server: { proxy: { '/api': localApi, '/health': localApi } },
  test: { environment: 'jsdom', setupFiles: ['./tests/setup.ts'], include: ['tests/**/*.test.tsx', 'tests/**/*.test.ts'], maxWorkers: 1, minWorkers: 1, fileParallelism: false },
  build: { rollupOptions: { output: { manualChunks: { react: ['react', 'react-dom', 'react-router-dom'], charts: ['recharts'], flow: ['@xyflow/react'] } } } },
});
