// Make a book cover: the book's public-domain cover painting with the Tamil title on it.
//   node pipeline/make_cover.js <slug> [<slug> ...]
// Picture source, in order: books/<slug>/art.svg (our own drawing; art/<slug>.svg is copied there first), books/<slug>/art.jpg,
// or the Standard Ebooks cover painting (images/cover.jpg in the book's repo, public domain).
// Writes books/<slug>/cover.jpg (800x800). Optional book.json keys: "cover_pos" (CSS object-position,
// e.g. "50% 20%") and "cover_title" (title text with \n for line breaks).
const fs = require('fs'), path = require('path'), https = require('https');
const { chromium } = require('playwright');
const ROOT = path.join(__dirname, '..');

function get(url) {
  return new Promise((ok, bad) => https.get(url, r => {
    if (r.statusCode >= 300 && r.statusCode < 400 && r.headers.location) return get(r.headers.location).then(ok, bad);
    if (r.statusCode !== 200) { r.resume(); return bad(new Error(url + ' ' + r.statusCode)); }
    const parts = []; r.on('data', d => parts.push(d)); r.on('end', () => ok(Buffer.concat(parts)));
  }).on('error', bad).setTimeout(60000, function () { this.destroy(new Error('timeout')); }));
}
const font = f => 'data:font/ttf;base64,' + fs.readFileSync(path.join(__dirname, 'fonts', f)).toString('base64');
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');

async function art(slug, book) {
  const dir = path.join(ROOT, 'books', slug);
  const pre = path.join(ROOT, 'art', slug + '.svg');   // drawn ahead of time for queued books
  if (!fs.existsSync(path.join(dir, 'art.svg')) && fs.existsSync(pre)) fs.copyFileSync(pre, path.join(dir, 'art.svg'));
  if (fs.existsSync(path.join(dir, 'art.svg'))) return 'data:image/svg+xml;base64,' + fs.readFileSync(path.join(dir, 'art.svg')).toString('base64');
  if (fs.existsSync(path.join(dir, 'art.jpg'))) return 'data:image/jpeg;base64,' + fs.readFileSync(path.join(dir, 'art.jpg')).toString('base64');
  if (book.repo && !/^(gutenberg|text-)/.test(book.repo))
    return 'data:image/jpeg;base64,' + (await get(`https://raw.githubusercontent.com/standardebooks/${book.repo}/master/images/cover.jpg`)).toString('base64');
  return null;
}

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 800, height: 800 } });
  for (const slug of process.argv.slice(2)) {
    const book = JSON.parse(fs.readFileSync(path.join(ROOT, 'books', slug, 'book.json'), 'utf8'));
    if (fs.existsSync(path.join(ROOT, 'books', slug, 'cover.svg'))) { console.log(slug + ': has a hand-drawn cover.svg, skipped'); continue; }
    const img = await art(slug, book).catch(e => (console.log(slug + ': no painting (' + e.message + ')'), null));
    const [bg, accent] = book.colors || ['#1c2638', '#e2b05a'];
    const title = esc(book.cover_title || book.title_ta).replace(/\\n|\n/g, '<br>');
    const html = `<!doctype html><meta charset="utf-8"><style>
@font-face{font-family:T;src:url(${font('MuktaMalar-ExtraBold.ttf')});font-weight:800}
@font-face{font-family:T;src:url(${font('MuktaMalar-Regular.ttf')});font-weight:400}
*{margin:0;box-sizing:border-box}body{width:800px;height:800px;overflow:hidden;background:${bg};font-family:T}
.art{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:${book.cover_pos || '50% 30%'}}
.shade{position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.35) 0%,rgba(0,0,0,0) 22%,rgba(0,0,0,0) 42%,rgba(0,0,0,.78) 70%,rgba(0,0,0,.92) 100%)}
.frame{position:absolute;inset:22px;border:2px solid ${accent};opacity:.75;border-radius:6px}
.brand{position:absolute;top:44px;left:0;right:0;text-align:center;color:#fff;font-size:22px;letter-spacing:6px;opacity:.9;font-weight:400}
.txt{position:absolute;left:60px;right:60px;bottom:70px;text-align:center;color:#fff}
h1{font-weight:800;line-height:1.15;text-shadow:0 3px 18px rgba(0,0,0,.8)}
.rule{width:90px;height:3px;background:${accent};margin:22px auto 18px}
p{font-size:34px;color:${accent};font-weight:400;text-shadow:0 2px 10px rgba(0,0,0,.8)}
</style><body>${img ? `<img class="art" src="${img}">` : ''}<div class="shade"></div><div class="frame"></div>
<div class="brand">SHARED CHAPTER</div><div class="txt"><h1 id="h">${title}</h1><div class="rule"></div><p>${esc(book.author_ta)}</p></div></body>`;
    await page.setContent(html, { waitUntil: 'load' });
    await page.evaluate(() => document.fonts.ready);
    // biggest title size that fits in two lines and the width
    await page.evaluate(() => {
      const h = document.getElementById('h');
      for (let s = 96; s >= 40; s -= 2) { h.style.fontSize = s + 'px'; if (h.scrollWidth <= h.clientWidth && h.offsetHeight <= s * 1.15 * 2 + 4) break; }
    });
    await page.screenshot({ path: path.join(ROOT, 'books', slug, 'cover.jpg'), type: 'jpeg', quality: 86 });
    console.log(slug + ': cover.jpg made' + (img ? '' : ' (no picture)'));
  }
  await browser.close();
  process.exit(0);
})();
