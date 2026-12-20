/**
 * Checks src/site/md against the Python originals (tools/texts.py, components.py, icons.py).
 *
 *     npx tsx scripts/oracle-check.ts [oracle.json]
 *
 * Without a path it runs `python3 tools/oracle_dump.py` itself. Exits 1 on any mismatch.
 */
import { execFileSync } from "node:child_process";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, relative } from "node:path";

import { sections } from "../src/site/md/components";
import { PATHS, icon } from "../src/site/md/icons";
import { frontMatter, markdown } from "../src/site/md/texts";
import type { LinkMap } from "../src/site/md/texts";

const ROOT = join(__dirname, "..");
const I18N = JSON.parse(readFileSync(join(ROOT, "site/i18n.json"), "utf-8"));

type Rec = { file: string; meta?: unknown; html?: string; toc?: [string, string][]; shown?: string[]; error?: string };
type Case = Rec & { name: string; mode: "markdown" | "sections"; lang: string; text: string; kind?: string };

const oracle: { files: Rec[]; synthetic: Case[]; icons: Record<string, string> } = JSON.parse(
  process.argv[2]
    ? readFileSync(process.argv[2], "utf-8")
    : execFileSync("python3", [join(ROOT, "tools/oracle_dump.py")], { encoding: "utf-8", maxBuffer: 1 << 28 }),
);

const linkMapFor = (lang: string): LinkMap => (href) => {
  if (href.startsWith("/blog/missing")) return null;
  if (lang === "ar" && href.startsWith("/")) return "/ar" + href;
  return href;
};

function doc(href: string) {
  const m = /^\/(work|services)\/([^/]+)\/$/.exec(href);
  if (m) return { key: `${m[1]}/${m[2]}`, kind: m[1] === "work" ? "work" : "service", shots: `/assets/work/${m[2]}`, color: "#123456" };
  if (href === "/snapplyze/") return { key: "snapplyze", kind: "product", shots: "/assets/work/snapplyze", color: "#123456" };
  return undefined;
}

function run(file: string, mode: string, lang: string, text: string, kind?: string): Rec {
  const rec: Rec = { file };
  try {
    const { meta, body } = frontMatter(text);
    rec.meta = meta;
    const link = linkMapFor(lang);
    if (mode === "markdown") {
      const { html, toc } = markdown(body, link);
      Object.assign(rec, { html, toc, shown: [] });
    } else {
      const pageKind = kind || (typeof meta.kind === "string" ? meta.kind : "");
      const { html, toc, shown } = sections(body, { kind: pageKind, link, doc, labels: I18N[lang].doc });
      Object.assign(rec, { html, toc, shown: [...shown].sort() });
    }
  } catch (e) {
    rec.error = (e as Error).message;
  }
  return rec;
}

function walk(dir: string, deep: boolean): string[] {
  let out: string[] = [];
  for (const name of readdirSync(dir).sort()) {
    const p = join(dir, name);
    if (statSync(p).isDirectory()) {
      if (deep) out = out.concat(walk(p, deep));
    } else if (name.endsWith(".md")) out.push(p);
  }
  return out;
}

function files(): string[] {
  const found: string[] = [];
  for (const lang of ["en", "ar"]) {
    found.push(...walk(join(ROOT, "content/pages", lang), true));
    found.push(...walk(join(ROOT, "prisma/seed/work", lang), false));
    found.push(...walk(join(ROOT, "prisma/seed/blog", lang), false));
  }
  return found.map((f) => relative(ROOT, f));
}

function firstDiff(a: string, b: string): string {
  let i = 0;
  while (i < a.length && i < b.length && a[i] === b[i]) i++;
  const ctx = (s: string) => JSON.stringify(s.slice(Math.max(0, i - 80), i)) + " ▶ " + JSON.stringify(s.slice(i, i + 80));
  return `offset ${i}\n      py: ${ctx(a)}\n      ts: ${ctx(b)}`;
}

let compared = 0;
const mismatches: string[] = [];
function compare(want: Rec, got: Rec) {
  compared++;
  for (const field of ["error", "meta", "html", "toc", "shown"] as const) {
    const a = typeof want[field] === "string" && field === "html" ? (want[field] as string) : JSON.stringify(want[field] ?? null);
    const b = typeof got[field] === "string" && field === "html" ? (got[field] as string) : JSON.stringify(got[field] ?? null);
    if (a !== b) mismatches.push(`${want.file} [${field}] ${firstDiff(a, b)}`);
  }
}

// the same files on both sides
const ours = files();
const theirs = oracle.files.map((r) => r.file);
if (JSON.stringify(ours) !== JSON.stringify(theirs)) mismatches.push(`file lists differ:\n  py ${theirs.join(", ")}\n  ts ${ours.join(", ")}`);

for (const want of oracle.files) {
  const lang = want.file.startsWith("content/") ? want.file.split("/")[2] : want.file.split("/")[3];
  const mode = want.file.includes("/blog/") ? "markdown" : "sections";
  compare(want, run(want.file, mode, lang, readFileSync(join(ROOT, want.file), "utf-8")));
}
for (const c of oracle.synthetic) compare(c, run(c.file, c.mode, c.lang, c.text, c.kind));

let iconsCompared = 0;
for (const [name, want] of Object.entries(oracle.icons)) {
  iconsCompared++;
  const got = name === "chat (cls)" ? icon("chat", "x y") : icon(name);
  if (got !== want) mismatches.push(`icon ${name} ${firstDiff(want, got)}`);
}
if (Object.keys(PATHS).length !== Object.keys(oracle.icons).length - 1) mismatches.push("icon name lists differ");

const errors = [...oracle.files, ...oracle.synthetic].filter((r) => r.error).map((r) => `${r.file}: ${r.error}`);
console.log(`compared: ${oracle.files.length} files + ${oracle.synthetic.length} synthetic cases (${compared} records), ${iconsCompared} icons`);
if (errors.length) console.log(`expected errors (raised on both sides): ${errors.join("; ")}`);
console.log(`mismatches: ${mismatches.length}`);
for (const m of mismatches.slice(0, 30)) console.log("  - " + m);
process.exit(mismatches.length ? 1 : 0);
