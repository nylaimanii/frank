// draws the text and the corner number as see-through pictures.  node editor_text.mjs states.json outdir
import fs from 'node:fs'; import path from 'node:path'; import { chromium } from 'playwright-core';
const [, , inF, out] = process.argv, all = JSON.parse(fs.readFileSync(inF, 'utf8')).filter(s => !fs.existsSync(path.join(out, s.name + '.png'))); fs.mkdirSync(out, { recursive: true });
const font = fs.readFileSync('web/vendor/fonts/fraunces-latin-wght-normal.woff2').toString('base64'); let next = 0;
const b = await chromium.launch({ channel: 'chrome' });
await Promise.all([...Array(6)].map(async () => { const p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
  await p.setContent(`<style>@font-face{font-family:F;src:url(data:font/woff2;base64,${font});font-weight:100 900}body{margin:0;background:transparent}div{position:absolute;white-space:nowrap;font-family:F;font-weight:650;letter-spacing:-.02em;line-height:1.05}</style><div>a</div>`); await p.evaluate(() => document.fonts.load('650 40px F'));
  while (next < all.length) { const s = all[next++];
    await p.evaluate(ts => { document.body.innerHTML = ''; for (const t of ts) { const d = document.createElement('div'); d.textContent = t.s; d.style.cssText = `font-size:${t.size}px;color:${t.c};opacity:${t.o};top:${t.y}px;` + (t.a === 'c' ? `left:${t.x}px;transform:translateX(-50%)` : `left:${t.x}px`); document.body.append(d); } }, s.texts);
    await p.screenshot({ path: path.join(out, s.name + '.png'), omitBackground: true }); } }));
await b.close(); console.log(all.length, 'text pictures');
