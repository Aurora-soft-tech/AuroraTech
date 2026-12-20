// Which addresses are pages, for src/proxy.ts.
//
// Pages are cached for 10 minutes per address (ISR). Without this check every unknown address would
// get a cached "not found" of its own: a post published after someone opened its address stayed
// hidden there until that entry expired, and every address a bot tries (/wp-admin/, /.env) took a
// cache entry. The proxy sends unknown addresses to the one shared NOT_FOUND page instead.
import { prisma } from '@/server/db'
import { INDEXNOW_KEY, LANG_LIST, LANGS, MANIFEST, type Lang } from './config'

/** "/ar/blog/x/" → "/ar/blog/x"; "/" stays "/". */
function normalize(pathname: string): string {
    let p = pathname
    try {
        p = decodeURIComponent(pathname)
    } catch {
        /* malformed escapes: compare as they are */
    }
    p = p.replace(/\/+$/, '')
    return p === '' ? '/' : p
}

const prefix = (lang: Lang) => LANGS[lang].prefix

/** Where the proxy sends unknown addresses: no page has this name, so the site's 404 page answers.
 *  (Not /404/: Next.js keeps that one for its own built-in page.) */
export const NOT_FOUND = '/page-not-found/'

/** Addresses that exist whatever the database holds: the pages made from files, feeds, search files. */
const FIXED: Set<string> = (() => {
    const out = new Set([NOT_FOUND.slice(0, -1), '/sitemap.xml', '/robots.txt', '/llms.txt', '/site.webmanifest', `/${INDEXNOW_KEY}.txt`])
    for (const lang of LANG_LIST) {
        const pre = prefix(lang)
        for (const p of ['', '/contact', '/blog', '/blog/feed.xml']) out.add(pre + p || '/')
    }
    for (const file of Object.keys(MANIFEST.pages)) {
        // "ar/services/ai.md" → "/ar/services/ai"; "en/work/index.md" → "/work"
        const [lang, ...rest] = file.replace(/\.md$/, '').split('/') as [Lang, ...string[]]
        const key = rest.join('/').replace(/(^|\/)index$/, '')
        out.add(prefix(lang) + (key ? `/${key}` : '') || '/')
    }
    return out
})()

// Blog posts (by slug, or by id for the posts from the old site) and projects, read at most once
// every 10 seconds. null means the database couldn't be read: then nothing is turned away.
const TTL_MS = 10_000
let memo: { at: number; value: Promise<Set<string> | null> } | null = null

async function readDatabase(): Promise<Set<string> | null> {
    const out = new Set<string>()
    if (!process.env.DATABASE_URL) return out
    try {
        const [blogs, studies] = await Promise.all([
            prisma.blog.findMany({ select: { id: true, slug: true, locale: true } }),
            prisma.caseStudy.findMany({ select: { slug: true, locale: true } }),
        ])
        const known = (l: string): l is Lang => (LANG_LIST as readonly string[]).includes(l)
        for (const b of blogs) if (known(b.locale)) out.add(`${prefix(b.locale)}/blog/${b.slug ?? b.id}`)
        for (const s of studies) if (known(s.locale)) out.add(`${prefix(s.locale)}/work/${s.slug}`)
        return out
    } catch (e) {
        console.error('proxy: could not read the page list:', (e as Error).message)
        return null
    }
}

function databasePaths(): Promise<Set<string> | null> {
    if (memo && Date.now() - memo.at < TTL_MS) return memo.value
    memo = { at: Date.now(), value: readDatabase() }
    return memo.value
}

/** Is there a page (or file) at this address? Answers yes when the database can't be read. */
export async function pageExists(pathname: string): Promise<boolean> {
    const p = normalize(pathname)
    if (FIXED.has(p)) return true
    const fromDb = await databasePaths()
    return fromDb === null || fromDb.has(p)
}
