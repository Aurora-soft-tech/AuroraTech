/**
 * The small, predictable Markdown the site is written in (port of tools/texts.py, same output byte for byte).
 *
 *     blocks(md)              the text as a list of blocks, so that components.ts can look at its shape
 *     markdown(md, linkMap)   plain HTML, for articles and for the answers inside components
 *
 * Known: ## headings, paragraphs, - and 1. lists, | tables |, > quotes, ---, **bold**, *italic*, `code`,
 * [links](/page/). A list entry may begin with the name of an icon (icons.ts): "- :chat: **Title.** Text".
 *
 * Python and JavaScript regexes differ, so the Python classes are spelled out:
 *   WS  Python's \s and str.strip()/isspace() (JS \s lacks \x1c-\x1f and \x85, and adds \ufeff)
 *   W   Python's \w for str (any letter or number, Arabic included; JS \w is ASCII only even with /u)
 *   \p{Nd} for Python's \d, [^\n] for Python's "." without re.S, and lengths/slices count code points.
 */

/** null: render the label as plain text. */
export type LinkMap = (href: string) => string | null;

export const WS = "\\t\\n\\v\\f\\r\\x1c-\\x20\\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000";
export const W = "\\p{L}\\p{N}_";

const SPACE = new RegExp(`^[${WS}]$`, "u");

/** Python's str.strip / lstrip / rstrip: whitespace by default, else any of `chars`. */
function stripWith(s: string, chars: string | undefined, left: boolean, right: boolean): string {
  const drop = chars === undefined ? (c: string) => SPACE.test(c) : (c: string) => chars.includes(c);
  let a = 0;
  let b = s.length;
  if (left) while (a < b && drop(s[a])) a++;
  if (right) while (b > a && drop(s[b - 1])) b--;
  return s.slice(a, b);
}
export const strip = (s: string, chars?: string) => stripWith(s, chars, true, true);
export const lstrip = (s: string, chars?: string) => stripWith(s, chars, true, false);
export const rstrip = (s: string, chars?: string) => stripWith(s, chars, false, true);

/** Python's s[:1].upper() + s[1:], by code point. */
export function capitalizeFirst(s: string): string {
  const first = s.codePointAt(0);
  if (first === undefined) return "";
  const head = String.fromCodePoint(first);
  return head.toUpperCase() + s.slice(head.length);
}

/** Python's len(s): code points, not UTF-16 units. */
export const pyLen = (s: string) => Array.from(s).length;

/** Python's f"{value}" for what the templates print: None becomes "None". */
export const pyStr = (v: unknown) => (v === null || v === undefined ? "None" : String(v));

export const ICON = new RegExp(`^:([a-z]+):[${WS}]+`, "u");

export function esc(s: string): string {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#x27;");
}

/** html.unescape of what esc() produced (only these five entities can occur in its output). */
function unesc(s: string): string {
  const named: Record<string, string> = { amp: "&", lt: "<", gt: ">", quot: '"', "#x27": "'" };
  return s.replace(/&(amp|lt|gt|quot|#x27);/g, (_m, name: string) => named[name]);
}

const LINK_PLAIN = new RegExp(`\\[([^\\]]+)\\]\\([^)${WS}]+\\)`, "gu");
const LINK = new RegExp(`\\[([^\\]]+)\\]\\(([^)${WS}]+)\\)`, "gu");
const CODE = /`([^`]+)`/g;
const STRONG = /\*\*([^\n]+?)\*\*/g;
const EM = new RegExp(`(?<![${W}*])\\*(?![${WS}])([^\\n]+?)(?<![${WS}])\\*(?![${W}*])`, "gu");

/** The words without any markup, for labels and ids. */
export function plain(s: string): string {
  return s.replace(ICON, "").replace(/[*`]/g, "").replace(LINK_PLAIN, (_m, label: string) => label);
}

export function inline(text: string, linkMap: LinkMap): string {
  let t = esc(text.replace(ICON, ""));
  t = t.replace(CODE, (_m, x: string) => `<code>${x}</code>`);
  t = t.replace(STRONG, (_m, x: string) => `<strong>${x}</strong>`);
  t = t.replace(EM, (_m, x: string) => `<em>${x}</em>`);
  return t.replace(LINK, (_m, label: string, raw: string) => {
    const href = linkMap(unesc(raw));
    if (href === null || href === undefined) return label;
    const attrs = href.startsWith("http") ? ' target="_blank" rel="noopener"' : "";
    return `<a href="${esc(href)}"${attrs}>${label}</a>`;
  });
}

export type Block =
  | { type: "h"; level: number; id: string; text: string }
  | { type: "p"; text: string }
  | { type: "ul" | "ol"; items: string[] }
  | { type: "table"; heads: string[]; rows: string[][] }
  | { type: "quote"; text: string }
  | { type: "hr" };

const HEADING = new RegExp(`^(#{1,4})[${WS}]+([^\\n]*)$`, "u");
const SLUG = new RegExp(`[^${W}\\u0600-\\u06ff]+`, "gu");
const RULE = new RegExp(`^[${WS}]*(-{3,}|\\*{3,})[${WS}]*$`, "u");
const ITEM = new RegExp(`^[${WS}]*(?:([-*])|\\p{Nd}+[.)])[${WS}]+([^\\n]*)$`, "u");

/** The text as blocks: h · p · ul/ol · table · quote · hr. */
export function blocks(md: string): Block[] {
  const out: Block[] = [];
  let para: string[] = [];
  let entries: string[] = [];
  let quote: string[] = [];
  let rows: string[] = [];
  let kind: "ul" | "ol" = "ul";
  const used = new Set<string>();

  const flush = () => {
    if (para.length) out.push({ type: "p", text: para.join(" ") });
    if (entries.length) out.push({ type: kind, items: entries });
    if (quote.length) out.push({ type: "quote", text: quote.join(" ") });
    if (rows.length) {
      const cells = rows.map((r) => strip(strip(r), "|").split("|").map((c) => strip(c)));
      out.push({ type: "table", heads: cells[0], rows: cells.slice(2) });
    }
    para = [];
    entries = [];
    quote = [];
    rows = [];
  };

  for (const raw of [...strip(md, "\n").split("\n"), ""]) {
    const line = rstrip(raw);
    if (line.startsWith("|")) {
      if (!rows.length) flush();
      rows.push(line);
      continue;
    }
    if (rows.length || !strip(line)) flush();
    if (!strip(line)) continue;
    let m = HEADING.exec(line);
    if (m) {
      flush();
      const level = m[1].length;
      const text = strip(m[2]);
      if (level === 1) continue; // the page template renders the title as <h1>
      let slug = Array.from(strip(text.toLowerCase().replace(SLUG, "-"), "-")).slice(0, 60).join("") || `s${used.size}`;
      while (used.has(slug)) slug += "-2";
      used.add(slug);
      out.push({ type: "h", level, id: slug, text });
      continue;
    }
    if (RULE.test(line)) {
      flush();
      out.push({ type: "hr" });
      continue;
    }
    m = ITEM.exec(line);
    if (m) {
      const t = m[1] !== undefined ? "ul" : "ol";
      if (para.length || quote.length || (entries.length && kind !== t)) flush();
      kind = t;
      entries.push(m[2]);
      continue;
    }
    if (line.startsWith(">")) {
      if (para.length || entries.length) flush();
      quote.push(strip(lstrip(line, "> ")));
      continue;
    }
    if (entries.length && (raw.startsWith("  ") || raw.startsWith("\t"))) {
      entries[entries.length - 1] += " " + strip(line);
      continue;
    }
    if (entries.length || quote.length) flush();
    para.push(strip(line));
  }
  flush();
  return out;
}

/**
 * The first column is each row's heading. On phones a row becomes a card, and data-label repeats the
 * column's heading inside it. A **bold** column heading marks the column to look at.
 */
export function table(heads: string[], rows: string[][], linkMap: LinkMap, cell?: (text: string) => string, cls = ""): string {
  const render = cell ?? ((text: string) => inline(text, linkMap));
  const hi = heads.map((h) => (h.startsWith("**") ? ' class="is-hi"' : ""));
  const bare = (h: string) => (h.startsWith("**") ? strip(h, "*") : h);
  const thead = heads.map((h, i) => (h ? `<th scope="col"${hi[i]}>${inline(bare(h), linkMap)}</th>` : "<td></td>")).join("");
  const body = rows
    .map(
      (r) =>
        `<tr><th scope="row">${inline(r[0], linkMap)}</th>` +
        r.slice(1).map((c, j) => `<td data-label="${esc(plain(heads[j + 1]))}"${hi[j + 1]}>${render(c)}</td>`).join("") +
        "</tr>",
    )
    .join("");
  return `<div class="c-table${cls}"><table><thead><tr>${thead}</tr></thead><tbody>${body}</tbody></table></div>`;
}

export function render(parts: Block[], linkMap: LinkMap): string {
  return parts
    .map((b) => {
      switch (b.type) {
        case "h":
          return `<h${b.level} id="${b.id}">${inline(b.text, linkMap)}</h${b.level}>`;
        case "p":
          return `<p>${inline(b.text, linkMap)}</p>`;
        case "ul":
        case "ol":
          return `<${b.type}>` + b.items.map((i) => `<li>${inline(i, linkMap)}</li>`).join("") + `</${b.type}>`;
        case "table":
          return table(b.heads, b.rows, linkMap);
        case "quote":
          return `<blockquote><p>${inline(b.text, linkMap)}</p></blockquote>`;
        default:
          return "<hr>";
      }
    })
    .join("\n");
}

export type Toc = [id: string, heading: string][];

/** The HTML and the ## headings as [id, heading]. */
export function markdown(md: string, linkMap: LinkMap): { html: string; toc: Toc } {
  const parts = blocks(md);
  const toc: Toc = [];
  for (const b of parts) if (b.type === "h" && b.level === 2) toc.push([b.id, plain(b.text)]);
  return { html: render(parts, linkMap), toc };
}

export type Meta = Record<string, string | string[]>;

const FRONT = new RegExp(`^---[${WS}]*\\n([\\s\\S]*?)\\n---[${WS}]*\\n([\\s\\S]*)$`);

/** "---\nkey: value\nlist: [a, b]\n---\nbody" → the keys (in file order) and the body. */
export function frontMatter(text: string): { meta: Meta; body: string } {
  const m = FRONT.exec(text);
  if (!m) return { meta: {}, body: text };
  const meta: Meta = {};
  for (const line of m[1].split("\n")) {
    const at = line.indexOf(":");
    if (at < 0) continue;
    const k = strip(line.slice(0, at));
    const v = strip(line.slice(at + 1));
    if (v.startsWith("[") && v.endsWith("]")) {
      meta[k] = v.slice(1, -1).split(",").filter((x) => strip(x)).map((x) => strip(strip(x), "\"'"));
    } else {
      meta[k] = strip(v, "\"'");
    }
  }
  return { meta, body: m[2] };
}
