// The page's own settings (site/index.html).
import fs from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';

const html = fs.readFileSync(path.resolve(__dirname, '../index.html'), 'utf8');

describe('index.html', () => {
  it('asks browsers not to offer a translation (Chrome did, in the Android app on an English phone, 19/11)', () => {
    expect(html).toMatch(/<html[^>]*\btranslate="no"/);
    const head = html.slice(html.indexOf('<head>'), html.indexOf('</head>'));
    expect(head).toContain('<meta name="google" content="notranslate">');
  });
});
