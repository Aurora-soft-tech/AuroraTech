// Page assembly: turns templates (site/), texts (content/pages/) and database rows into whole HTML
// documents. A TypeScript port of tools/build.py (the redesign's original static builder); the
// sections inside a text come from ./md (a port of tools/texts.py and tools/components.py).
import { FONTS, I18N, LANGS, LANG_LIST, MANIFEST, PORTFOLIO, SITE, hasFile, today, url, type Lang } from './config'
import { docUrl, docs, ofKind, postSlugs, posts, type Doc, type Post, wordCount } from './data'
import { ORG, breadcrumb, ldScript, orgLd, siteLd, snapplyzeLd, webpageLd, type Meta } from './ld'
import { sections, wrapSection } from './md/components'
import { esc, inline, markdown, type LinkMap } from './md/texts'
import { inert, render, template } from './template'
import { legacyMarkdown } from './md/legacy'

type Node = Record<string, unknown>
export type Rendered = { html: string; meta: Meta; alternates: Partial<Record<Lang, string>>; status?: number }

// ───────────────────────── page around the content ─────────────────────────
function head(lang: Lang, meta: Meta, alternates: Partial<Record<Lang, string>>): string {
    const t = I18N[lang]
    const canonical = SITE + meta.path
    const ogImage = meta.og_image || t.og_image
    const ogAbs = ogImage.startsWith('http') ? ogImage : SITE + ogImage
    const tags = [
        `<title>${esc(meta.title)}</title>`,
        `<meta name="description" content="${esc(meta.description)}">`,
        `<link rel="canonical" href="${canonical}">`,
    ]
    // let search engines show large pictures and quote as much text as they like
    const robots = meta.noindex ? 'noindex' : 'index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1'
    tags.push(`<meta name="robots" content="${robots}">`)
    for (const [altLang, altPath] of Object.entries(alternates) as [Lang, string][]) {
        tags.push(`<link rel="alternate" hreflang="${LANGS[altLang].hreflang}" href="${SITE + altPath}">`)
    }
    if (alternates.en) tags.push(`<link rel="alternate" hreflang="x-default" href="${SITE + alternates.en}">`)
    tags.push(
        `<meta property="og:type" content="${meta.og_type ?? 'website'}">`,
        '<meta property="og:site_name" content="Aurora Tech">',
        `<meta property="og:locale" content="${LANGS[lang].locale}">`,
        ...(Object.keys(alternates) as Lang[]).filter((l) => l !== lang).map((l) => `<meta property="og:locale:alternate" content="${LANGS[l].locale}">`),
        `<meta property="og:url" content="${canonical}">`,
        `<meta property="og:title" content="${esc(meta.og_title ?? meta.title)}">`,
        `<meta property="og:description" content="${esc(meta.description)}">`,
        `<meta property="og:image" content="${ogAbs}">`,
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        `<meta property="og:image:alt" content="${esc(meta.og_alt ?? t.og_alt)}">`,
        '<meta name="twitter:card" content="summary_large_image">',
        `<meta name="twitter:title" content="${esc(meta.og_title ?? meta.title)}">`,
        `<meta name="twitter:description" content="${esc(meta.description)}">`,
        `<meta name="twitter:image" content="${ogAbs}">`,
    )
    if (meta.article) {
        const a = meta.article
        tags.push(
            `<meta property="article:published_time" content="${a.date}">`,
            `<meta property="article:modified_time" content="${a.updated}">`,
            `<meta property="article:section" content="${esc(a.section)}">`,
        )
    }
    tags.push(`<link rel="alternate" type="application/rss+xml" title="${esc(t.blog.meta_title)}" href="${SITE + url(lang, '/blog/feed.xml')}">`)
    return tags.join('\n')
}

/** Pages that mix scripts (the 404) can ask for extra families via "font_families". */
const fontsUrl = (lang: Lang, meta: Meta) =>
    FONTS[lang].replace('&display=swap', (meta.font_families ?? []).map((f) => `&family=${f}`).join('') + '&display=swap')

/** The menus. Every link opens a page of its own, and does the same wherever you click it. */
function navHtml(lang: Lang, path: string, all: Record<string, Doc>) {
    const t = I18N[lang]
    const n = t.nav, p = t.paths
    const pages: [string, string][] = (['services', 'ai', 'snapplyze', 'work', 'blog', 'faq'] as const).map((k) => [p[k], n[k]])
    // the most specific match is the current one: /services/ai/ lights up "AI", not "Services"
    const here = pages.map(([href]) => href).filter((href) => path.startsWith(href)).reduce((a, b) => (b.length > a.length ? b : a), '')
    const bar = pages.map(([href, label]) => [href, label, (href === here ? ' class="is-active"' : '') + (href === path ? ' aria-current="page"' : '')])
    const menu: [string, string][] = [[url(lang, '/'), n.home], ...pages.slice(0, 4), [p.about, n.about], ...pages.slice(4), [p.contact, n.contact]]
    return {
        nav_links: bar.map(([href, label, attrs]) => `    <a href="${href}"${attrs}>${esc(label)}</a>`).join('\n'),
        menu_links: menu.map(([href, label], i) => `      <li><a href="${href}"` + (href === path ? ' aria-current="page"' : '') + `><span class="mono">${String(i).padStart(2, '0')}</span>${esc(label)}</a></li>`).join('\n'),
        footer_services: ofKind(all, 'service').map((d) => `        <li><a href="${docUrl(lang, d)}">${esc(d.name)}</a></li>`).join('\n'),
    }
}

async function page(lang: Lang, meta: Meta, main: string, alternates: Partial<Record<Lang, string>>, schema: Node[], entry: 'main' | 'page' = 'page'): Promise<Rendered> {
    const t = I18N[lang]
    const other: Lang = lang === 'en' ? 'ar' : 'en'
    const all = await docs(lang)
    const ctx = {
        t, lang, dir: LANGS[lang].dir, home: url(lang, '/'), fonts: fontsUrl(lang, meta), head: head(lang, meta, alternates), schema: ldScript(schema),
        body_class: meta.body_class ?? '', main, entry, entry_src: MANIFEST.entries[entry], css_href: MANIFEST.css,
        preloads: MANIFEST.modules[entry].map((u) => `<link rel="modulepreload" href="${u}">`).join('\n'),
        importmap: MANIFEST.importmap, switch_href: alternates[other] ?? url(other, '/'), year: today().slice(0, 4), portfolio: PORTFOLIO,
        latest_posts: meta.latest_posts ?? '', ...navHtml(lang, meta.path, all),
    }
    const once = render(template('layout.html'), ctx)
    return { html: render(once, ctx), meta, alternates } // second pass for keys inside page bodies
}

// ───────────────────────── shared pieces ─────────────────────────
export function fmtDate(d: string, lang: Lang): string {
    const [y, m, dd] = d.split('-')
    return `${parseInt(dd, 10)} ${I18N[lang].months[parseInt(m, 10) - 1]} ${y}`
}

/** Links in texts are written without the language folder: /services/ai/, /blog/some-article/. */
function linkMap(lang: Lang, all: Record<string, Doc>, slugs: Set<string>): LinkMap {
    return (href) => {
        if (!href.startsWith('/') || href.startsWith('/assets/')) return href
        const key = href.replace(/^\/+|\/+$/g, '')
        if (key in all || key === '' || key === 'blog' || key === 'contact') return url(lang, key ? `/${key}/` : '/')
        if (key.startsWith('blog/')) return slugs.has(key.slice(5)) ? url(lang, `/${key}/`) : null
        // a link to a page that doesn't exist (yet): plain text instead of a broken link
        return null
    }
}

function projectCard(lang: Lang, d: Doc, big = false, h = 'h3'): string {
    const td = I18N[lang].doc
    const tag = d.kicker.split(' · ').slice(1).join(' · ') || d.kicker
    const more = d.kind === 'product' ? td.more : td.case
    return `<article class="post-card${big ? ' post-card--big' : ''}">
  <a class="post-card__link" href="${docUrl(lang, d)}">
    <figure class="post-card__img"><img src="${d.coverMobile}" srcset="${d.coverMobile} 1000w, ${d.cover} 1920w" sizes="(max-width: 760px) 92vw, ${big ? '44rem' : '25rem'}" alt="" width="1000" height="529" loading="lazy" decoding="async"></figure>
    <div class="post-card__body">
      <p class="post-card__meta mono"><span>${esc(tag)}</span></p>
      <${h} class="post-card__title" lang="en">${esc(d.name)}</${h}>
      <p class="post-card__desc">${esc(d.card)}</p>
      <span class="post-card__more mono">${more} <i aria-hidden="true">→</i></span>
    </div>
  </a>
</article>`
}

/** A line illustration (tools/art.py); on larger screens js/ui/drawing.js lets light run along its threads. */
const art = (name: string, cls = 'art') =>
    `<figure class="${cls}" data-art="${name}" aria-hidden="true"><img src="${MANIFEST.art[name]}" alt="" width="600" height="500" fetchpriority="high"></figure>`

function serviceCards(lang: Lang, list: Doc[], h = 'h3'): string {
    const more = I18N[lang].doc.more
    const out = list.map((d) =>
        `<li style="--c:${d.color}"><a href="${docUrl(lang, d)}"><figure><img src="${MANIFEST.art[d.slug]}" alt="" width="600" height="500" loading="lazy" decoding="async"></figure>` +
        `<div><${h}>${esc(d.name)}</${h}><p>${esc(d.card)}</p><span class="post-card__more mono">${more} <i aria-hidden="true">→</i></span></div></a></li>`).join('')
    return `<ul class="c-svc c-svc--${list.length}">${out}</ul>`
}

const serviceTiles = (lang: Lang, list: Doc[]) =>
    `<ul class="c-tiles">${list.map((d) => `<li style="--c:${d.color}"><a href="${docUrl(lang, d)}"><h3>${esc(d.name)} <i aria-hidden="true">→</i></h3><p>${esc(d.card)}</p></a></li>`).join('')}</ul>`

const projectGrid = (lang: Lang, list: Doc[]) =>
    '<div class="blog-grid blog-grid--related">' + list.map((d) => projectCard(lang, d, list.length === 1)).join('\n') + '</div>'

/** A section that the builder adds around the text: projects, services, pictures. */
function section(sid: string, title: string, inner: string, href = '', label = ''): string {
    const more = href ? `<a class="btn btn--ghost btn--sm" href="${href}"><span>${esc(label)}</span></a>` : ''
    return wrapSection('more', sid, esc(title), inner, '', false, more)
}

function button(href: string, label: string, kind = 'light', attrs = ''): string {
    const out = href.startsWith('http') ? ' target="_blank" rel="noopener"' : ''
    return `<a class="btn btn--${kind}"${attrs} href="${href}"${out}><span>${esc(label)}${out ? ' ↗' : ''}</span></a>`
}

const unescapeHtml = (s: string) =>
    s.replace(/&(#x[0-9a-f]+|#\d+|amp|lt|gt|quot|apos);/gi, (m, e: string) => {
        const named: Record<string, string> = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'" }
        if (e[0] !== '#') return named[e.toLowerCase()] ?? m
        return String.fromCodePoint(e[1] === 'x' || e[1] === 'X' ? parseInt(e.slice(2), 16) : parseInt(e.slice(1), 10))
    })

/** The ### questions of a text with their answers, for the structured data of the FAQ. */
function questions(body: string, link: LinkMap): [string, string][] {
    const found = [...body.matchAll(/^### (.+?)\n+([\s\S]*?)(?=^#{2,3} |(?![\s\S]))/gm)]
    return found.map((m) => [m[1].trim(), unescapeHtml(markdown(m[2], link).html.replace(/<[^>]+>/g, '')).trim()])
}

function postCard(lang: Lang, p: Post, big = false, h = 'h3'): string {
    const t = I18N[lang].blog
    return `<article class="${big ? 'post-card post-card--big' : 'post-card'}">
  <a class="post-card__link" href="${url(lang, `/blog/${p.slug}/`)}" aria-label="${esc(p.title)}">
    <figure class="post-card__img"><img src="${esc(p.cover)}" alt="" width="1600" height="900" loading="lazy" decoding="async"></figure>
    <div class="post-card__body">
      <p class="post-card__meta mono"><span>${esc(p.category)}</span><span>${p.minutes} ${t.min}</span></p>
      <${h} class="post-card__title">${esc(p.title)}</${h}>
      <p class="post-card__desc">${esc(p.description)}</p>
      <span class="post-card__more mono">${t.read} <i aria-hidden="true">→</i></span>
    </div>
  </a>
</article>`
}

// ───────────────────────── content pages ─────────────────────────
// `kind` decides what surrounds the text:
//   index    services/ and work/: the list of everything inside that folder
//   service  the projects that used it + the other services
//   work     cover, facts, gallery, services behind it (projects come from the database)
//   product  Snapplyze: like a project, with a page of its own
//   page     about, questions, privacy
export async function docPage(lang: Lang, key: string): Promise<Rendered | null> {
    const all = await docs(lang)
    const d = all[key]
    if (!d) return null
    const t = I18N[lang]
    const td = t.doc, nav = t.nav, paths = t.paths
    const link = linkMap(lang, all, (await postSlugs())[lang])
    const services = ofKind(all, 'service')
    const projects = ofKind(all, 'product', 'work')
    const kind = d.kind
    const path = docUrl(lang, d)
    const pageUrl = SITE + path
    const view = { kind, link, doc: (href: string) => all[href.replace(/^\/+|\/+$/g, '')], labels: td }
    // texts from content/pages may use template tags ({{ portfolio.en }}); text from the database may not
    const { html: body, toc, shown } = sections(d.fromDb ? inert(d.body) : d.body, view)

    // where am I: Home / Services / AI
    const trail: [string, string][] = [[nav.home, url(lang, '/')]]
    if (key.includes('/')) {
        const parent = all[key.split('/')[0]]
        trail.push([parent.name, docUrl(lang, parent)])
    }
    trail.push([d.name, path])
    const crumbs = [...trail.slice(0, -1).map(([name, href]) => `<a href="${href}">${esc(name)}</a>`), `<span aria-current="page">${esc(d.name)}</span>`]

    const topic = d.contact || (kind === 'product' ? 'snapplyze' : '')
    const contact = paths.contact + (topic ? `?service=${topic}` : '')
    let ctas = '', coverHtml = '', gallery = '', listing = '', related = '', picture = ''
    let images: string[] = []
    let node: Node | null = null
    const extra: Node = {}

    if (kind === 'service') {
        ctas = button(contact, td.talk) + button(paths.work, all.work.name, 'ghost')
        picture = art(d.slug)
        const used = projects.filter((x) => d.related.includes(x.slug)).sort((a, b) => d.related.indexOf(a.slug) - d.related.indexOf(b.slug))
        // only projects that really used this service go under that heading ("related" in the text);
        // when the text already shows them as cards, other work follows instead
        if (used.length && !shown.size) related = section('projects', td.projects, projectGrid(lang, used), paths.work, td.all_work)
        else if (!shown.size) related = section('projects', td.more_work, projectGrid(lang, projects.slice(0, 3)), paths.work, td.all_work)
        related += section('services', td.other_services, serviceTiles(lang, services.filter((s) => s !== d)), paths.services, td.all_services)
        node = { '@type': 'Service', '@id': `${pageUrl}#service`, name: d.name, serviceType: d.name, description: d.description, url: pageUrl,
            provider: ORG, areaServed: [{ '@type': 'Country', name: 'Egypt' }, { '@type': 'Place', name: 'Worldwide' }] }
    } else if (kind === 'work' || kind === 'product') {
        // the cover is the first screenshot, so the gallery starts with the second
        images = [SITE + d.cover, ...d.gallery.map((g) => (g.src.startsWith('http') ? g.src : SITE + g.src))]
        coverHtml = `<figure class="doc__cover wrap"><img src="${d.cover}" srcset="${d.coverMobile} 1000w, ${d.cover} 1920w" ` +
            `sizes="(max-width: 1300px) 94vw, 76rem" alt="${esc(d.alts[0] ?? '')}" width="1920" height="1016" fetchpriority="high"></figure>`
        const figures = d.gallery.map((g) => `<figure><img src="${g.src}" alt="${esc(g.alt)}"${g.width ? ` width="${g.width}" height="${g.height}"` : ''} loading="lazy" decoding="async">` +
            `<figcaption aria-hidden="true">${esc(g.alt)}</figcaption></figure>`).join('')
        if (figures) gallery = section('screens', td.screens, `<div class="doc__gallery${d.gallery.length === 1 ? ' doc__gallery--one' : ''}">${figures}</div>`)
        const at = projects.indexOf(d)
        const following = [1, 2, 3].map((i) => projects[(at + i) % projects.length]).filter((x, i, a) => x !== d && a.indexOf(x) === i)
        const behind = services.filter((s) => d.services.includes(s.slug))
        const more = following.length ? section('projects', td.more_work, projectGrid(lang, following), paths.work, td.all_work) : ''
        if (kind === 'product') {
            ctas = button(contact, td.join, 'light', ' data-snap-cta') + button(d.url!, td.open_snap, 'ghost')
            related = section('services', td.services_product, serviceCards(lang, behind)) + more
            node = snapplyzeLd(lang, all)
        } else {
            ctas = (d.url ? button(d.url, td.visit) : '') + button(contact, nav.start, d.url ? 'ghost' : 'light')
            related = (behind.length ? section('services', td.services_used, serviceCards(lang, behind)) : '') + more
            node = { '@type': 'CreativeWork', '@id': `${pageUrl}#project`, name: d.name, description: d.lede, url: pageUrl, creator: ORG,
                inLanguage: lang, image: images, keywords: d.facts.map(([, v]) => v).join(', ') }
            if (d.url) node.sameAs = d.url
        }
    } else if (kind === 'index') {
        const items = key === 'services' ? services : projects
        if (key === 'services') {
            picture = art('services')
            listing = `<section class="wrap doc__list" aria-label="${esc(d.name)}">${serviceCards(lang, items, 'h2')}</section>`
        } else {
            const cards = items.map((x, i) => projectCard(lang, x, i === 0, 'h2')).join('\n')
            const five = items.length === 6 ? ' blog-grid--five' : ''
            listing = `<section class="wrap blog-grid${five} doc__list" aria-label="${esc(d.name)}">${cards}</section>`
        }
        extra.mainEntity = { '@type': 'ItemList', itemListElement: items.map((x, i) => ({ '@type': 'ListItem', position: i + 1, name: x.name, url: SITE + docUrl(lang, x) })) }
    } else if (key === 'about') {
        ctas = button(contact, nav.start) + button(paths.work, all.work.name, 'ghost')
        picture = art('about')
        extra.mainEntity = ORG
    } else if (d.faq) {
        picture = art('faq')
        extra.mainEntity = questions(d.body, link).map(([q, a]) => ({ '@type': 'Question', name: q, acceptedAnswer: { '@type': 'Answer', text: a } }))
    } else if (key === 'privacy') {
        picture = art('privacy')
    }
    if (node) extra.mainEntity = { '@id': node['@id'] }

    // share picture: one per project, one per language for the rest (made by tools/og.py)
    const name = key.replace(/\//g, '-')
    const og = [`/assets/og/${name}.jpg`, `/assets/og/${name}-${lang}.jpg`].find(hasFile) ?? t.og_image
    const meta: Meta = { path, title: d.title, description: d.description, og_image: og, og_alt: `${d.name} | Aurora Tech`, updated: d.updated,
        images, body_class: `page-sub page-doc page-${kind}` }
    const pageType = kind === 'index' ? 'CollectionPage' : ({ about: 'AboutPage', faq: 'FAQPage' } as Record<string, string>)[key] ?? 'WebPage'
    const schema = [orgLd(lang, all, key === 'about'), siteLd(), webpageLd(lang, meta, pageType, extra), ...(node ? [node] : []), breadcrumb(trail)]

    const facts = d.facts.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('')
    const jumps = toc.map(([sid, h]) => `<li><a class="chip" href="#${sid}">${esc(h)}</a></li>`).join('')
    const main = render(template('templates/doc.html'), {
        t, kind, color: d.color ?? '#8ED8BE', kicker: esc(d.kicker), h1: inline(d.h1, (h) => h), lede: esc(d.lede),
        crumbs: `<nav class="crumbs" aria-label="${nav.breadcrumb}">` + crumbs.join('<span aria-hidden="true">/</span>') + '</nav>',
        shape: picture ? 'art' : 'wide', picture,
        ctas: ctas ? `<div class="hero__ctas">${ctas}</div>` : '', cover: coverHtml, listing, body, gallery, related,
        facts: facts ? `<div class="wrap"><dl class="c-facts c-facts--${d.facts.length}" aria-label="${td.facts}">${facts}</dl></div>` : '',
        jump: kind === 'page' && !ctas ? `<nav aria-label="${td.toc}"><ul class="jump">${jumps}</ul></nav>` : '',
        updated: d.updated, updated_h: fmtDate(d.updated, lang), cta_h: td.cta_h, cta: esc(d.cta ?? td.cta), contact_href: contact,
    })
    // a project in one language only links to its own language
    const alternates: Partial<Record<Lang, string>> = {}
    for (const l of LANG_LIST) if (key in (l === lang ? all : await docs(l))) alternates[l] = url(l, `/${key}/`)
    return page(lang, meta, main, alternates, schema)
}

// ───────────────────────── blog ─────────────────────────
export async function blogIndex(lang: Lang): Promise<Rendered> {
    const t = I18N[lang], tb = t.blog
    const items = await posts(lang)
    const all = await docs(lang)
    const cats = [...new Set(items.map((p) => p.category).filter(Boolean))].sort()
    const chips = cats.map((c) => `<li><button type="button" class="chip" data-filter="${esc(c)}">${esc(c)}</button></li>`).join('')
    const grid = items.map((p, i) => postCard(lang, p, i === 0, 'h2')).join('\n')
    const main = render(template(`pages/${lang}/blog.html`), {
        t, home: url(lang, '/'), chips, grid: inert(grid), cta_h: t.doc.cta_h, cta: esc(t.doc.cta), contact_href: t.paths.contact })
    const alt = Object.fromEntries(LANG_LIST.map((l) => [l, url(l, '/blog/')]))
    const meta: Meta = { path: url(lang, '/blog/'), title: tb.meta_title, description: tb.meta_description, body_class: 'page-sub page-blog',
        updated: items.map((p) => p.updated).sort().pop() ?? today() }
    const schema = [orgLd(lang, all), siteLd(), webpageLd(lang, meta, 'CollectionPage'), {
        '@type': 'Blog', '@id': SITE + url(lang, '/blog/') + '#blog', url: SITE + url(lang, '/blog/'), name: `Aurora Tech: ${tb.title}`, inLanguage: lang, publisher: { '@id': `${SITE}/#org` },
        blogPost: items.map((p) => ({ '@type': 'BlogPosting', headline: p.title, url: SITE + url(lang, `/blog/${p.slug}/`), datePublished: p.date })),
    }, breadcrumb([[t.nav.home, url(lang, '/')], [tb.title, url(lang, '/blog/')]])]
    return page(lang, meta, main, alt, schema)
}

export async function blogPost(lang: Lang, slug: string): Promise<Rendered | null> {
    const t = I18N[lang], tb = t.blog
    const items = await posts(lang)
    const p = items.find((x) => x.slug === slug)
    if (!p) return null
    const all = await docs(lang)
    const slugs = await postSlugs()
    const link = linkMap(lang, all, slugs[lang])
    const { html: bodyHtml, toc } = p.legacy ? legacyMarkdown(p.body) : markdown(p.body, link)
    const tocHtml = toc.map(([sid, h]) => `<li><a href="#${sid}">${esc(h)}</a></li>`).join('')
    const related = items.filter((q) => q !== p).slice(0, 3).map((q) => postCard(lang, q)).join('\n')
    const service = all[p.service] ?? all.services
    const ctaHref = p.ctaKind === 'snapplyze' ? t.paths.snapplyze : url(lang, '/contact/')
    const ctaBtn = p.ctaKind === 'snapplyze' ? tb.cta_snapplyze : tb.cta_contact
    const path = url(lang, `/blog/${p.slug}/`)
    const shareUrl = esc(SITE + path)
    const main = render(template(`pages/${lang}/post.html`), {
        t, home: url(lang, '/'), blog_href: url(lang, '/blog/'),
        title: esc(p.title), description: esc(p.description), category: esc(p.category),
        minutes: p.minutes, date_iso: p.date, date_h: fmtDate(p.date, lang),
        cover: esc(p.cover), body: inert(bodyHtml), toc: inert(tocHtml),
        cta_text: esc(p.cta), cta_href: ctaHref, cta_btn: ctaBtn, related: inert(related),
        service_href: docUrl(lang, service), service_name: esc(service.name), service_color: service.color ?? '#8ED8BE',
        share_x: `https://twitter.com/intent/tweet?url=${shareUrl}&text=${encodeURIComponent(p.title)}`,
        share_li: `https://www.linkedin.com/sharing/share-offsite/?url=${shareUrl}`,
        share_wa: `https://wa.me/?text=${shareUrl}`,
    })
    const alt = Object.fromEntries(LANG_LIST.filter((l) => slugs[l].has(p.slug)).map((l) => [l, url(l, `/blog/${p.slug}/`)]))
    const coverAbs = p.cover.startsWith('http') ? p.cover : SITE + p.cover
    const meta: Meta = {
        path, title: p.title + (p.title.length <= 54 ? ' | Aurora Tech' : ''), description: p.description, og_image: p.og, updated: p.updated,
        og_type: 'article', og_title: p.title, og_alt: p.title, body_class: 'page-sub page-post', images: [coverAbs],
        article: { date: p.date, updated: p.updated, section: p.category },
    }
    const ogAbs = p.og.startsWith('http') ? p.og : SITE + p.og
    const schema = [orgLd(lang, all), siteLd(), webpageLd(lang, meta), {
        '@type': 'BlogPosting', '@id': `${SITE + path}#article`, headline: p.title, description: p.description, inLanguage: lang, url: SITE + path,
        datePublished: p.date, dateModified: p.updated, mainEntityOfPage: { '@id': `${SITE + path}#webpage` },
        isPartOf: { '@id': SITE + url(lang, '/blog/') + '#blog' }, image: [ogAbs, coverAbs],
        articleSection: p.category, keywords: p.keywords.filter(Boolean).join(', '),
        author: { '@type': 'Organization', '@id': `${SITE}/#org`, name: 'Aurora Tech', url: `${SITE}/about/` }, publisher: ORG,
        wordCount: wordCount(p.body),
    }, breadcrumb([[t.nav.home, url(lang, '/')], [tb.title, url(lang, '/blog/')], [p.title, path]])]
    return page(lang, meta, main, alt, schema)
}

export async function feed(lang: Lang): Promise<string> {
    const tb = I18N[lang].blog
    const items = await posts(lang)
    const when = (d: string) => new Date(`${d}T00:00:00Z`).toUTCString().replace('GMT', '+0000')
    const link = (p: Post) => SITE + url(lang, `/blog/${p.slug}/`)
    const rows = items.map((p) => `
    <item>
      <title>${esc(p.title)}</title>
      <link>${link(p)}</link>
      <guid isPermaLink="true">${link(p)}</guid>
      <pubDate>${when(p.date)}</pubDate>
      <category>${esc(p.category)}</category>
      <description>${esc(p.description)}</description>
    </item>`).join('')
    return `<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>${esc(tb.meta_title)}</title>
    <link>${SITE + url(lang, '/blog/')}</link>
    <description>${esc(tb.meta_description)}</description>
    <language>${lang}</language>
    <lastBuildDate>${when(items.map((p) => p.updated).sort().pop() ?? today())}</lastBuildDate>
    <atom:link href="${SITE + url(lang, '/blog/feed.xml')}" rel="self" type="application/rss+xml"/>${rows}
  </channel>
</rss>
`
}

// ───────────────────────── home, contact, 404 ─────────────────────────
const PAGE_HEAD = /^<!--page\s*(\{[\s\S]*?\})\s*-->\s*([\s\S]*)$/

function pageFile(lang: Lang, stem: string): { meta: Meta; main: string } | null {
    const text = MANIFEST.templates[`pages/${lang}/${stem}.html`]
    if (!text) return null
    const m = PAGE_HEAD.exec(text)
    if (!m) throw new Error(`site/pages/${lang}/${stem}.html: missing <!--page --> header`)
    const meta = JSON.parse(m[1]) as Meta
    return { meta: { ...meta, path: meta.path.endsWith('.html') ? LANGS[lang].prefix + meta.path : url(lang, meta.path) }, main: m[2] }
}

/** home, contact and 404: hand-written pages in site/pages/<lang>/. */
export async function filePage(lang: Lang, stem: 'home' | 'contact' | '404'): Promise<Rendered | null> {
    const f = pageFile(lang, stem)
    if (!f) return null
    const { meta, main } = f
    const t = I18N[lang]
    const all = await docs(lang)
    const alternates: Partial<Record<Lang, string>> = {}
    if (!meta.noindex) for (const l of LANG_LIST) { const o = pageFile(l, stem); if (o) alternates[l] = o.meta.path }
    if (stem === 'home') meta.latest_posts = inert((await posts(lang)).slice(0, 3).map((p) => postCard(lang, p)).join('\n'))
    const schema: Node[] = [orgLd(lang, all, stem === 'home')]
    if (!meta.noindex) {
        schema.push(siteLd(), webpageLd(lang, meta, stem === 'contact' ? 'ContactPage' : 'WebPage', { about: ORG }))
        if (stem === 'home') schema.push(snapplyzeLd(lang, all))
        else schema.push(breadcrumb([[t.nav.home, url(lang, '/')], [t.nav[stem], meta.path]]))
    }
    const out = await page(lang, meta, main, alternates, schema, meta.entry ?? 'page')
    return stem === '404' ? { ...out, status: 404 } : out
}

export const notFound = async () => (await filePage('en', '404'))!
