/**
 * Turns the texts of content/pages into page sections (port of tools/components.py, same output byte for byte).
 *
 * Nobody has to choose a component: every "## heading" becomes a section, and the shape of the text
 * under it decides how the section looks.
 *
 *     ### questions with answers                   c-qa      questions that fold open
 *     table, last column all links                 c-pick    problem → the page that solves it
 *     any other table                              c-table   comparison; Yes and No become marks, a **bold** column stands out
 *     1. list                                      c-flow    steps along one thread
 *     - list of project links                      c-built   project cards (names without a page become plain cards)
 *     - **Title.** Text                            c-cards   the first on a service or company page, with icons
 *                                                  c-rows    later ones, and on project pages
 *     - short names only                           c-chips
 *     - any other list                             c-checks
 *     **Label:** text paragraphs                   c-pair    big statements side by side
 *     paragraphs only                              c-text
 *
 * Every word of the text stays in the HTML, so search engines, AI assistants and visitors without
 * JavaScript read the same page.
 */
import { icon } from "./icons";
import { ICON, W, WS, blocks, capitalizeFirst, esc, inline, plain, pyLen, pyStr, render, table } from "./texts";
import type { Block, LinkMap, Toc } from "./texts";

/** What the sections read of another page's front matter. */
export interface Doc {
  key: string;
  kind: string;
  shots: string;
  color?: string;
  [field: string]: unknown;
}

/** What the sections need to know about the page they are on. */
export interface Page {
  kind: string;
  /** "/work/uplo/" → "/ar/work/uplo/" */
  link: LinkMap;
  /** "/work/uplo/" → that page's front matter, or undefined */
  doc: (href: string) => Doc | null | undefined;
  /** the "doc" texts of site/i18n.json */
  labels: Record<string, string>;
}

/** [icon name, title, link, text] */
export type Lead = [icon: string, title: string, href: string, text: string];

const LEAD = new RegExp(`^(?:\\*\\*(?<bold>[^\\n]+?)\\*\\*|\\[(?<label>[^\\]]+)\\]\\((?<href>[^${WS}]+?)\\))[${WS}]*(?<text>[^\\n]*)$`, "u");
const LABEL = new RegExp(`^\\*\\*([^\\n]+?):\\*\\*[${WS}]+([^\\n]+)$`, "u");
// Python's \b after a word: the next character is not a (Unicode) word character.
const MARK = new RegExp(`^(Yes|No|نعم|لا)(?![${W}])(?:[,،][${WS}]*)?([^\\n]*)$`, "u");
const LEAD_PUNCT = new RegExp(`^[:,،.][${WS}]*`, "u");

/** "**Title.** Text", "**Title**: text" and "[Name](/link/): text" → [icon name, title, link, Text] */
export function lead(entry: string): Lead | null {
  const name = ICON.exec(entry);
  const m = LEAD.exec(entry.replace(ICON, ""));
  if (!m) return null;
  const g = m.groups!;
  const text = g.text.replace(LEAD_PUNCT, "");
  const title = (g.bold || g.label).replace(/\.+$/, "");
  return [name ? name[1] : "", title, g.href || "", capitalizeFirst(text)];
}

export function wrapSection(kind: string, sid: string, title: string, body: string, intro = "", split = false, more = ""): string {
  const head = intro ? `<div class="sec__intro">${intro}</div>` : "";
  return (
    `<section class="sec sec--${kind}${split ? " sec--split" : ""}" aria-labelledby="${sid}"><div class="wrap">` +
    `<div class="sec__head"><h2 class="h2" id="${sid}">${title}</h2>${head}${more}</div><div class="sec__body">${body}</div></div></section>`
  );
}

export function cards(entries: Lead[], p: Page): string {
  const out = entries
    .map(([i, t, , x]) => `<li>${i ? icon(i) : ""}<h3>${inline(t, p.link)}</h3>` + (x ? `<p>${inline(x, p.link)}</p>` : "") + "</li>")
    .join("");
  return `<ul class="c-cards c-cards--${entries.length}">${out}</ul>`;
}

export function rows(entries: Lead[], p: Page): string {
  const out = entries
    .map(([i, t, , x]) => `<li>${i ? icon(i) : ""}<div><h3>${inline(t, p.link)}</h3>` + (x ? `<p>${inline(x, p.link)}</p>` : "") + "</div></li>")
    .join("");
  return `<ul class="c-rows${entries[0][0] ? "" : " c-rows--plain"}">${out}</ul>`;
}

export function flow(entries: string[], p: Page): string {
  let out = "";
  entries.forEach((e, n) => {
    const one = lead(e);
    const inner = one ? `<h3>${inline(one[1], p.link)}</h3><p>${inline(one[3], p.link)}</p>` : `<p>${inline(e, p.link)}</p>`;
    out += `<li><b aria-hidden="true">${n + 1}</b>${inner}</li>`;
  });
  return `<ol class="c-flow c-flow--${entries.length}">${out}</ol>`;
}

export function built(entries: Lead[], p: Page): string {
  const linked: string[] = [];
  const others: string[] = [];
  for (const [, title, href, text] of entries) {
    const d = href ? p.doc(href) : null;
    if (d) {
      linked.push(
        `<li class="post-card"><a class="post-card__link" href="${pyStr(p.link(href))}"><figure class="post-card__img"><img src="${typeof d.coverMobile === "string" ? d.coverMobile : `${pyStr(d.shots)}/cover-m.webp`}" ` +
          `alt="" width="1000" height="529" loading="lazy" decoding="async"></figure><div class="post-card__body"><h3 class="post-card__title" lang="en">${esc(title)}</h3>` +
          `<p class="post-card__desc">${inline(text, p.link)}</p><span class="post-card__more mono">${d.kind === "product" ? p.labels["more"] : p.labels["case"]} <i aria-hidden="true">→</i></span></div></a></li>`,
      );
    } else {
      others.push(`<li class="c-note"><h3 lang="en">${esc(title)}</h3><p>${inline(text, p.link)}</p></li>`);
    }
  }
  return `<ul class="c-built c-built--${linked.length}-${others.length}">${[...linked, ...others].join("")}</ul>`;
}

export function picker(heads: string[], lines: string[][], p: Page): string {
  let out = "";
  for (const [question, target] of lines) {
    const g = LEAD.exec(target)!.groups!;
    const d = p.doc(g.href)!;
    const color = d.color === undefined ? "#8ED8BE" : pyStr(d.color);
    out +=
      `<li style="--c:${color}"><a href="${pyStr(p.link(g.href))}"><span class="c-pick__q">${inline(question, p.link)}</span>` +
      `<span class="c-pick__a"><span class="c-pick__to">${esc(heads[1])}</span> ${esc(g.label)} <i aria-hidden="true">→</i></span></a></li>`;
  }
  return `<p class="c-pick__head">${esc(heads[0])}</p><ul class="c-pick">${out}</ul>`;
}

export function cell(text: string, p: Page): string {
  const m = MARK.exec(text);
  if (!m) return inline(text, p.link);
  const yes = m[1] === "Yes" || m[1] === "نعم";
  return `<span class="mark mark--${yes ? "yes" : "no"}">${icon(yes ? "check" : "cross")}<span>${inline(text, p.link)}</span></span>`;
}

export function questions(parts: Block[], p: Page, firstOpen: boolean): string {
  let out = "";
  let at = 0;
  while (at < parts.length) {
    const { id: qid, text: question } = parts[at] as Extract<Block, { type: "h" }>;
    let end = parts.length;
    for (let i = at + 1; i < parts.length; i++) {
      if (parts[i].type === "h") {
        end = i;
        break;
      }
    }
    out +=
      `<details class="c-qa__item"${firstOpen && !out ? " open" : ""}><summary><h3 id="${qid}">${inline(question, p.link)}</h3><i aria-hidden="true"></i></summary>` +
      `<div class="c-qa__a">${render(parts.slice(at + 1, end), p.link)}</div></details>`;
    at = end;
  }
  return `<div class="c-qa">${out}</div>`;
}

/** The sections, the [id, heading] of each, and the keys of the projects already shown as cards. */
export function sections(md: string, p: Page): { html: string; toc: Toc; shown: Set<string> } {
  const parts = blocks(md);
  const starts = parts.flatMap((b, i) => (b.type === "h" && b.level === 2 ? [i] : []));
  if (!starts.length || starts[0] !== 0) throw new Error("a page text starts with a ## heading");
  const out: string[] = [];
  const toc: Toc = [];
  const shown = new Set<string>();
  const seen = new Set<string>();
  const html = (some: Block[]) => render(some, p.link);
  const ends = [...starts.slice(1), parts.length];
  starts.forEach((a, n) => {
    const b = ends[n];
    const { id: sid, text: heading } = parts[a] as Extract<Block, { type: "h" }>;
    toc.push([sid, plain(heading)]);
    const title = inline(heading, p.link);
    const inner = parts.slice(a + 1, b);
    const main = inner.findIndex((x) => x.type === "ul" || x.type === "ol" || x.type === "table" || x.type === "h");
    if (main < 0) {
      const pairs = inner.flatMap((x) => (x.type === "p" ? [LABEL.exec(x.text)] : []));
      if (pairs.length > 1 && pairs.every(Boolean)) {
        const body = pairs.map((m) => `<div><h3>${inline(m![1], p.link)}</h3><p>${inline(capitalizeFirst(m![2]), p.link)}</p></div>`).join("");
        out.push(wrapSection("pair", sid, title, `<div class="c-pair">${body}</div>`, "", true));
      } else {
        out.push(wrapSection("text", sid, title, `<div class="c-text">${html(inner)}</div>`, "", true));
      }
      return;
    }
    const before = html(inner.slice(0, main));
    const x = inner[main];
    const after = inner.slice(main + 1);
    if (x.type === "h") {
      out.push(wrapSection("qa", sid, title, questions(inner.slice(main), p, !seen.has("qa")), before, true));
      seen.add("qa");
      return;
    }
    const note = after.length ? `<div class="sec__note">${html(after)}</div>` : "";
    if (x.type === "table") {
      const links = x.rows.map((r) => LEAD.exec(r[r.length - 1]));
      if (x.heads.length === 2 && links.every((m) => m && m.groups!.href)) {
        out.push(wrapSection("pick", sid, title, picker(x.heads, x.rows, p) + note, before));
      } else {
        const width = ` c-table--${x.heads.length}` + (x.rows.every((r) => r[0].startsWith("[")) ? " c-table--links" : "");
        out.push(wrapSection("table", sid, title, table(x.heads, x.rows, p.link, (c) => cell(c, p), width) + note, before));
      }
    } else if (x.type === "ol") {
      out.push(wrapSection("flow", sid, title, flow(x.items, p) + note, before));
    } else if (x.type === "ul") {
      const leads = x.items.map(lead);
      if (leads.every(Boolean) && leads.some((l) => l![2])) {
        for (const [, , href] of leads as Lead[]) {
          const d = href ? p.doc(href) : null;
          if (d) shown.add(d.key);
        }
        out.push(wrapSection("built", sid, title, built(leads as Lead[], p) + note, before));
      } else if (leads.every(Boolean)) {
        const asCards = p.kind !== "work" && !!leads[0]![0] && !seen.has("cards");
        seen.add("cards");
        out.push(
          asCards
            ? wrapSection("cards", sid, title, cards(leads as Lead[], p) + note, before)
            : wrapSection("rows", sid, title, rows(leads as Lead[], p) + note, before, true),
        );
      } else if (x.items.every((e) => pyLen(plain(e)) < 26)) {
        const chips = x.items.map((e) => `<li lang="en">${inline(e, p.link)}</li>`).join("");
        out.push(wrapSection("chips", sid, title, `<ul class="c-chips">${chips}</ul>` + note, before, true));
      } else {
        const checks = x.items.map((e) => `<li>${icon("check")}<span>${inline(e, p.link)}</span></li>`).join("");
        out.push(wrapSection("checks", sid, title, `<ul class="c-checks">${checks}</ul>` + note, before, true));
      }
    }
  });
  return { html: out.join("\n"), toc, shown };
}
