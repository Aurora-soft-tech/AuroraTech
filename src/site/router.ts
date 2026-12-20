// Which page answers which address. Every address ends with a slash (next.config.mjs: trailingSlash).
//   /                     home            /ar/                    the same in Arabic
//   /contact/             contact page    /blog/  /blog/<slug>/   blog (from the database)
//   /services/…  /work/…  /snapplyze/  /about/  /faq/  /privacy/  pages made from texts
import { I18N, INDEXNOW_KEY, LANG_LIST, SITE, url, type Lang } from './config'
import { docUrl, docs, ofKind, posts } from './data'
import { blogIndex, blogPost, docPage, filePage, notFound, type Rendered } from './pages'

export function split(segments: string[]): { lang: Lang; rest: string[] } {
    return segments[0] === 'ar' ? { lang: 'ar', rest: segments.slice(1) } : { lang: 'en', rest: segments }
}

export async function renderPath(segments: string[]): Promise<Rendered> {
    const { lang, rest } = split(segments.map(decodeURIComponent))
    const key = rest.join('/')
    let out: Rendered | null = null
    if (key === '') out = await filePage(lang, 'home')
    else if (key === 'contact') out = await filePage(lang, 'contact')
    else if (key === 'blog') out = await blogIndex(lang)
    else if (rest[0] === 'blog' && rest.length === 2) out = await blogPost(lang, rest[1])
    else out = await docPage(lang, key)
    return out ?? notFound()
}

/** Every page there is, as path segments (for generateStaticParams and the sitemap). */
export async function allPages(): Promise<string[][]> {
    const out: string[][] = []
    for (const lang of LANG_LIST) {
        const pre = lang === 'ar' ? ['ar'] : []
        out.push(pre, [...pre, 'contact'], [...pre, 'blog'])
        for (const p of await posts(lang)) out.push([...pre, 'blog', p.slug])
        for (const key of Object.keys(await docs(lang))) out.push([...pre, ...key.split('/')])
    }
    return out
}

// ───────────────────────── files for search engines and AI assistants ─────────────────────────
export async function sitemap(): Promise<string> {
    const rows: string[] = []
    for (const segments of await allPages()) {
        const r = await renderPath(segments)
        if (r.status === 404 || r.meta.noindex) continue
        const alts = Object.entries(r.alternates).map(([l, p]) => `\n    <xhtml:link rel="alternate" hreflang="${l}" href="${SITE + p}"/>`).join('') +
            (r.alternates.en ? `\n    <xhtml:link rel="alternate" hreflang="x-default" href="${SITE + r.alternates.en}"/>` : '')
        const pics = (r.meta.images ?? []).map((i) => `\n    <image:image><image:loc>${i}</image:loc></image:image>`).join('')
        // lastmod is the day the text last changed ("updated" on each page), not the day of the build
        rows.push(`  <url>\n    <loc>${SITE + r.meta.path}</loc>\n    <lastmod>${r.meta.updated}</lastmod>${alts}${pics}\n  </url>`)
    }
    return '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n' +
        rows.join('\n') + '\n</urlset>\n'
}

// "*" already lets everyone in. The names are listed so that the choice is visible and easy to change:
// move one into its own group with "Disallow: /" to keep it out.
export const ROBOTS = `# Search engines and AI assistants are welcome here.
User-agent: *
# answers with a link back (ChatGPT, Perplexity, Claude, Copilot)
User-agent: OAI-SearchBot
User-agent: ChatGPT-User
User-agent: PerplexityBot
User-agent: Claude-SearchBot
User-agent: Claude-User
User-agent: Bingbot
# model training and grounding
User-agent: GPTBot
User-agent: ClaudeBot
User-agent: Google-Extended
User-agent: Applebot-Extended
Allow: /
Disallow: /api/

Sitemap: ${SITE}/sitemap.xml
`

/** A plain list of the site's pages for AI tools that look for /llms.txt (Google ignores it). */
export async function llmsTxt(): Promise<string> {
    const out = ['# Aurora Tech', '', `> ${I18N.en.org_description}`, '',
        'Contact: info@auroratech.me, +20 103 357 3845 (phone and WhatsApp). Replies within one business day. Works in Arabic and English.']
    const heads: Record<Lang, string[]> = { en: ['Services', 'Product and projects', 'Company', 'Articles'], ar: ['الخدمات', 'المنتج والمشاريع', 'الشركة', 'المقالات'] }
    for (const lang of LANG_LIST) {
        const [a, b, c, e] = heads[lang]
        const all = await docs(lang)
        const line = (d: (typeof all)[string]) => `- [${d.name}](${SITE + docUrl(lang, d)}): ${d.card}`
        out.push('', `## ${a}`, '', ...ofKind(all, 'service').map(line))
        out.push('', `## ${b}`, '', ...ofKind(all, 'product', 'work').map(line))
        out.push('', `## ${c}`, '', ...['about', 'faq'].map((k) => line(all[k])), `- [${I18N[lang].nav.contact}](${SITE + url(lang, '/contact/')})`)
        out.push('', `## ${e}`, '', ...(await posts(lang)).map((p) => `- [${p.title}](${SITE + url(lang, `/blog/${p.slug}/`)}): ${p.description}`))
    }
    return out.join('\n') + '\n'
}

export const WEBMANIFEST = JSON.stringify({
    name: 'Aurora Tech', short_name: 'Aurora Tech', start_url: '/', display: 'standalone',
    background_color: '#02060c', theme_color: '#02060c',
    icons: [{ src: '/assets/brand/icon-192.png', sizes: '192x192', type: 'image/png' },
        { src: '/assets/brand/icon-512.png', sizes: '512x512', type: 'image/png' },
        { src: '/assets/brand/mark.svg', sizes: 'any', type: 'image/svg+xml' }],
}, null, 2) + '\n'

export { INDEXNOW_KEY }
