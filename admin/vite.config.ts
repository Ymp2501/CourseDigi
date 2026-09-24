import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Admin app: its own port (5174) so the back end can allow exactly this origin (ADMIN_ALLOWED_ORIGINS).
export default defineConfig({
  base: './',
  plugins: [react()],
  server: { port: 5174, strictPort: true },
  preview: { port: 5174, strictPort: true },
  build: { target: 'es2019', cssCodeSplit: true, sourcemap: false },
});
