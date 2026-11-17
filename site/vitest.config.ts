import { defineConfig } from 'vitest/config';
import preact from '@preact/preset-vite';

// Layers 2-3 of docs/site-tests.md: the engine and the screens, in Node with happy-dom (no real layout).
export default defineConfig({
  plugins: [preact()],
  test: {
    environment: 'happy-dom',
    include: ['test/**/*.test.{ts,tsx}'],
    setupFiles: ['test/setup.ts'],
  },
});
