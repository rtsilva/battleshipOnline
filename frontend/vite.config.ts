import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// VITE_BASE is "/<repo-name>/" when building for GitHub Pages, "/" otherwise.
export default defineConfig({
  base: process.env.VITE_BASE ?? '/',
  plugins: [react()],
});
