// Gathers everything the pages need from the file system into one JSON file
// (src/site/generated/manifest.json), so the routes never read files at run time and work the same
// on a server, on Vercel and at build time.
//
//   node scripts/manifest.mjs          (runs before `next dev` and `next build`; see package.json)
//   node scripts/manifest.mjs --watch  (rebuilds it while you edit site/, content/ or public/)
//
// What goes in: the HTML templates (site/), the page texts (content/pages/), a content hash for every
// CSS/JS file (cache busting, ?v=…), the import map, the list of modules each entry script loads
// (modulepreload), the line drawings, picture sizes and the share pictures that exist.
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const PUB = path.join(ROOT, 'public');
const OUT = path.join(ROOT, 'src/site/generated/manifest.json');

const read = (f) => fs.readFileSync(f, 'utf8');
const walk = (dir, test = () => true) => {
  if (!fs.existsSync(dir)) return [];
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
    const p = path.join(dir, e.name);
    return e.isDirectory() ? walk(p, test) : test(p) ? [p] : [];
  }).sort();
};
const rel = (from, f) => path.relative(from, f).split(path.sep).join('/');

function build() {
  // ── cache busting: /css/style.css?v=<sha1 of the file, 10 chars> ──
  const hash = (r) => crypto.createHash('sha1').update(fs.readFileSync(path.join(PUB, r))).digest('hex').slice(0, 10);
  const versioned = {};
  const assetUrl = (r) => (versioned[r] ??= `/${r}?v=${hash(r)}`);

  const special = { three: 'vendor/three/build/three.module.min.js', lenis: 'vendor/lenis/lenis.mjs' };
  const jsFiles = walk(path.join(PUB, 'js'), (f) => f.endsWith('.js')).map((f) => rel(PUB, f));
  const importmap = {
    imports: {
      three: assetUrl(special.three),
      'three/addons/': '/vendor/three/addons/',
      lenis: assetUrl(special.lenis),
      ...Object.fromEntries(jsFiles.map((r) => [`/${r}`, assetUrl(r)])),
    },
  };

  // every module an entry script ends up importing, as the URLs the browser will ask for
  const IMPORTS = /(?:^|[;\n}])\s*(?:import\s*(?:[\w$*{},\s]+?\s*from\s*)?|export\s*[\w$*{},\s]+?\s*from\s*)['"]([^'"\n]+)['"]/g;
  const graph = (entry) => {
    const seen = [];
    const todo = [path.join(PUB, `js/${entry}.js`)];
    while (todo.length) {
      const f = path.resolve(todo.shift());
      if (seen.includes(f)) continue;
      seen.push(f);
      for (const m of read(f).matchAll(IMPORTS)) {
        const spec = m[1];
        if (special[spec]) todo.push(path.join(PUB, special[spec]));
        else if (spec.startsWith('three/addons/')) todo.push(path.join(PUB, 'vendor', spec));
        else if (spec.startsWith('.')) todo.push(path.join(path.dirname(f), spec));
      }
    }
    return seen.map((f) => rel(PUB, f)).map((r) => (r.startsWith('js/') || Object.values(special).includes(r) ? assetUrl(r) : `/${r}`));
  };
  const modules = { main: graph('main'), page: graph('page') };
  const entries = { main: assetUrl('js/main.js'), page: assetUrl('js/page.js') };
  const css = assetUrl('css/style.css');

  // ── pictures ──
  const art = Object.fromEntries(walk(path.join(PUB, 'assets/art'), (f) => f.endsWith('.svg')).map((f) => [path.basename(f, '.svg'), assetUrl(rel(PUB, f))]));
  const webpSize = (f) => {
    const b = fs.readFileSync(f).subarray(0, 30);
    const num = (i, n) => b.readUIntLE(i, n);
    const kind = b.subarray(12, 16).toString('latin1');
    if (kind === 'VP8X') return [num(24, 3) + 1, num(27, 3) + 1];
    if (kind === 'VP8L') { const v = num(21, 4); return [(v & 0x3fff) + 1, ((v >> 14) & 0x3fff) + 1]; }
    return [num(26, 2) & 0x3fff, num(28, 2) & 0x3fff];
  };
  const sizes = Object.fromEntries(walk(path.join(PUB, 'assets/work'), (f) => f.endsWith('.webp')).map((f) => [`/${rel(PUB, f)}`, webpSize(f)]));
  const files = ['assets/og', 'assets/blog'].flatMap((d) => walk(path.join(PUB, d)).map((f) => `/${rel(PUB, f)}`));

  // ── templates and texts ──
  const templates = Object.fromEntries(walk(path.join(ROOT, 'site'), (f) => f.endsWith('.html')).map((f) => [rel(path.join(ROOT, 'site'), f), read(f)]));
  const pages = Object.fromEntries(walk(path.join(ROOT, 'content/pages'), (f) => f.endsWith('.md')).map((f) => [rel(path.join(ROOT, 'content/pages'), f), read(f)]));

  const manifest = { css, entries, importmap: JSON.stringify(importmap), modules, art, sizes, files, templates, pages };
  fs.mkdirSync(path.dirname(OUT), { recursive: true });
  const text = JSON.stringify(manifest);
  if (!fs.existsSync(OUT) || read(OUT) !== text) fs.writeFileSync(OUT, text);
  return manifest;
}

const m = build();
console.log(`manifest: ${Object.keys(m.templates).length} templates, ${Object.keys(m.pages).length} texts, ${m.modules.main.length}+${m.modules.page.length} modules`);

if (process.argv.includes('--watch')) {
  let timer;
  for (const dir of ['site', 'content', 'public/js', 'public/css', 'public/assets']) {
    fs.watch(path.join(ROOT, dir), { recursive: true }, () => {
      clearTimeout(timer);
      timer = setTimeout(() => { try { build(); console.log('manifest: updated'); } catch (e) { console.error(e.message); } }, 150);
    });
  }
}
