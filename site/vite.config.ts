import { defineConfig, type Plugin } from 'vite';
import preact from '@preact/preset-vite';
import fs from 'node:fs';
import path from 'node:path';

// The book's data comes from the parser (parser/webdata, written by `src/main.py --web`). It is the full dictionary
// text, so it never enters git: the dev server serves it at /data, and a build copies it into dist/data.
const WEBDATA = path.resolve(__dirname, '../parser/webdata');

function bookData(): Plugin {
  return {
    name: 'book-data',
    configureServer(server) {
      server.middlewares.use('/data', (req, res, next) => {
        const rel = decodeURIComponent((req.url || '/').split('?')[0]);
        const file = path.join(WEBDATA, rel);
        if (!file.startsWith(WEBDATA) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) return next();
        res.setHeader('Content-Type', file.endsWith('.json') ? 'application/json; charset=utf-8' : 'text/html; charset=utf-8');
        fs.createReadStream(file).pipe(res);
      });
    },
    closeBundle() {
      const out = path.resolve(__dirname, 'dist/data');
      if (!fs.existsSync(WEBDATA)) throw new Error('parser/webdata is missing: run `uv run src/main.py --web` in parser/');
      fs.cpSync(WEBDATA, out, { recursive: true, filter: (src) => !src.endsWith('report.txt') });
    },
  };
}

export default defineConfig({
  base: '/',
  plugins: [preact(), bookData()],
  build: { target: ['es2017', 'chrome61', 'safari12'], cssTarget: ['chrome61', 'safari12'] },
});
