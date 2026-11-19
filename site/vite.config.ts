import { defineConfig, type Plugin } from 'vite';
import preact from '@preact/preset-vite';
import fs from 'node:fs';
import path from 'node:path';
import { idsProblem } from './ids-guard';
import { assetLinksProblem, strayDotfiles } from './assetlinks-guard';

// The book's data comes from the parser (parser/webdata, written by `src/main.py --web`). It is the full dictionary
// text, so it never enters git: the dev server serves it at /data, and a build copies it into <outDir>/data
// (`vite preview` then serves it from there). MILON_DATA picks another folder, relative to site/: the tests build
// the spec book with MILON_DATA=test/fixtures/spec-webdata and --outDir dist-a / dist-b.
const WEBDATA = path.resolve(__dirname, process.env.MILON_DATA || '../parser/webdata');

function bookData(): Plugin {
  let outDir = path.resolve(__dirname, 'dist');
  return {
    name: 'book-data',
    configResolved(c) { outDir = path.resolve(c.root, c.build.outDir); },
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
      if (!fs.existsSync(WEBDATA)) {
        throw new Error(WEBDATA + ' is missing: run `uv run src/main.py --web` in parser/, or set MILON_DATA');
      }
      // the deploy's build (site/dist from parser/webdata): only ids the registry recorded (ids-guard.ts)
      const deploy = !process.env.MILON_DATA && outDir === path.resolve(__dirname, 'dist');
      const problem = idsProblem(WEBDATA, deploy);
      if (problem) throw new Error(problem);
      fs.cpSync(WEBDATA, path.join(outDir, 'data'), { recursive: true, filter: (src) => !src.endsWith('report.txt') });
      // the Android app's proof of ownership (assetlinks-guard.ts), and nothing else hidden: firebase.json deploys dotfiles
      const links = assetLinksProblem(outDir);
      if (links) throw new Error(links);
      const stray = strayDotfiles(outDir);
      if (stray.length) throw new Error('dotfiles in ' + outDir + ' would be deployed: ' + stray.join(', '));
    },
  };
}

export default defineConfig({
  base: '/',
  plugins: [preact(), bookData()],
  build: { target: ['es2017', 'chrome61', 'safari12'], cssTarget: ['chrome61', 'safari12'] },
});
