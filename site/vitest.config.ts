import { defineConfig } from 'vitest/config';
import preact from '@preact/preset-vite';

// Layers 2-3 of docs/site-tests.md: the engine and the screens, in Node with happy-dom (no real layout).
export default defineConfig({
  plugins: [preact()],
  test: {
    environment: 'happy-dom',
    // 5 s (vitest's) was too tight on a busy machine: tests that passed took 5.1-5.2 s (21/11/2026), one at a time
    testTimeout: 15_000,
    include: ['test/**/*.test.{ts,tsx}'],
    setupFiles: ['test/setup.ts'],
  },
});
