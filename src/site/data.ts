// Everything a page shows: the texts in content/pages/ (services, Snapplyze, about, questions, privacy)
// and, from the database, the blog posts and the projects (case studies).
import { prisma } from '@/server/db'
import { I18N, LANG_LIST, MANIFEST, hasFile, url, type Lang } from './config'
import { frontMatter } from './md/texts'

/** A page made from a text: a content/pages file, or a project from the database. */
export type Doc = {
    key: string // "services/ai", "work/uplo", "snapplyze"
    slug: string
    kind: 'index' | 'service' | 'work' | 'product' | 'page'
    name: string
    card: string
    kicker: string
    h1: string
    title: string
    description: string
    lede: string
    body: string
    order: number
    updated: string
    facts: [string, string][]
    alts: string[]
    related: string[]
    services: string[]
    shots: string
    cover: string
    coverMobile: string
    gallery: { src: string; alt: string; width?: number; height?: number }[] // after the cover
    color?: string
    contact?: string
    cta?: string
    url?: string
    faq?: string
    fromDb?: boolean // written in the database: its text may not use template tags
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- other front-matter fields, used by the templates
    [field: string]: any
}

export type Post = {
    id: string
    slug: string
    title: string
    description: string
    category: string
    cta: string
    body: string
    date: string
    updated: string
    service: string
    keywords: string[]
    ctaKind: 'snapplyze' | 'contact'
    minutes: number
    cover: string
    og: string
    legacy: boolean // written on the old site: GitHub-flavoured Markdown, see md/legacy.ts
}

const iso = (d: Date) => d.toISOString().slice(0, 10)
const words = (s: string) => s.match(/[\p{L}\p{N}_\u0600-\u06FF]+/gu)?.length ?? 0
export const readingMinutes = (md: string, lang: Lang) => Math.max(1, Math.round(words(md) / (lang === 'ar' ? 180 : 220)))
export const wordCount = words

// ───────────────────────── texts in content/pages ─────────────────────────
function loadTexts(): Record<Lang, Record<string, Doc>> {
    const out = { en: {}, ar: {} } as Record<Lang, Record<string, Doc>>
    for (const [file, text] of Object.entries(MANIFEST.pages)) {
        const [lang, ...rest] = file.replace(/\.md$/, '').split('/') as [Lang, ...string[]]
        let key = rest.join('/')
        if (key.endsWith('/index')) key = key.slice(0, -'/index'.length)
        const { meta: raw, body } = frontMatter(text)
        const meta = raw as Record<string, string>
        const names = (field: string) => (meta[field] ?? '').split(',').map((x) => x.trim()).filter(Boolean)
        const slug = key.split('/').pop()!
        const shots = `/assets/work/${slug}`
        const alts = Object.entries(meta).filter(([k]) => k.startsWith('alt ')).map(([, v]) => v)
        out[lang][key] = {
            ...meta,
            key, slug, body,
            kind: meta.kind as Doc['kind'],
            order: parseInt(meta.order ?? '0', 10) || 0,
            facts: Object.entries(meta).filter(([k]) => k.startsWith('fact ')).map(([k, v]) => [k.slice(5), v]),
            alts, related: names('related'), services: names('services'), shots,
            cover: `${shots}/cover.webp`, coverMobile: `${shots}/cover-m.webp`,
            gallery: alts.slice(1).map((alt, i) => {
                const src = `${shots}/${i + 2}.webp`
                const [width, height] = MANIFEST.sizes[src] ?? []
                return { src, alt, width, height }
            }),
        } as Doc
    }
    const alone = Object.keys(out.en).filter((k) => !(k in out.ar)).concat(Object.keys(out.ar).filter((k) => !(k in out.en)))
    if (alone.length) throw new Error(`content/pages: not in both languages: ${alone.join(', ')}`)
    return out
}
export const TEXTS = loadTexts()

// ───────────────────────── database ─────────────────────────
// A page must still render when the database can't be reached (a build without DATABASE_URL, an
// outage): it then shows what the files hold, and the next revalidation picks the rows up again.
async function safely<T>(what: string, run: () => Promise<T>, fallback: T): Promise<T> {
    if (!process.env.DATABASE_URL) return fallback
    try {
        return await run()
    } catch (e) {
        console.error(`database: could not load ${what}:`, (e as Error).message)
        return fallback
    }
}

type ImageRow = { src: string; alt: string; width?: number; height?: number }

// One database read serves every page rendered in the next few seconds (a build renders ~60 pages,
// a sitemap request renders all of them). Route handlers have no React request cache, so this is it.
const TTL_MS = 10_000
function cache<A extends unknown[], R>(fn: (...args: A) => Promise<R>): (...args: A) => Promise<R> {
    const memo = new Map<string, { at: number; value: Promise<R> }>()
    return (...args: A) => {
        const key = JSON.stringify(args)
        const hit = memo.get(key)
        if (hit && Date.now() - hit.at < TTL_MS) return hit.value
        const value = fn(...args)
        memo.set(key, { at: Date.now(), value })
        value.catch(() => memo.delete(key))
        return value
    }
}

export const projects = cache(async (lang: Lang): Promise<Doc[]> => {
    const rows = await safely('case studies', () => prisma.caseStudy.findMany({ where: { locale: lang }, orderBy: [{ order: 'asc' }, { createdAt: 'asc' }] }), [])
    return rows.map((r) => {
        const images = (r.images as ImageRow[] | null) ?? []
        const folder = r.cover.endsWith('/cover.webp') ? r.cover.slice(0, -'/cover.webp'.length) : `/assets/work/${r.slug}`
        return {
            key: `work/${r.slug}`, slug: r.slug, kind: 'work', name: r.name, card: r.card, kicker: r.kicker, h1: r.h1, title: r.title,
            description: r.description, lede: r.lede, body: r.body, order: r.order, updated: iso(r.updatedAt),
            facts: (r.facts as [string, string][] | null) ?? [], alts: images.map((i) => i.alt), related: [], services: r.services,
            shots: folder, cover: r.cover, coverMobile: r.coverMobile, gallery: images.slice(1), url: r.url ?? undefined, fromDb: true,
        } satisfies Doc
    })
})

/** Every page made from a text, in this language: content/pages plus the projects in the database. */
export const docs = cache(async (lang: Lang): Promise<Record<string, Doc>> => {
    const all = { ...TEXTS[lang] }
    for (const p of await projects(lang)) all[p.key] = p
    return all
})

export const ofKind = (all: Record<string, Doc>, ...kinds: Doc['kind'][]) =>
    Object.values(all).filter((d) => kinds.includes(d.kind)).sort((a, b) => a.order - b.order)

export const docUrl = (lang: Lang, d: Doc) => url(lang, `/${d.key}/`)

/** Posts written on the old site have no slug (English, /blog/<id>/), or the English post's id as
 *  their slug (their Arabic versions, /ar/blog/<id>/; see prisma/sql/2026-12-20-redesign.sql). */
const fromOldSite = (slug: string | null) => slug == null || /^c[a-z0-9]{20,30}$/.test(slug)

export const posts = cache(async (lang: Lang): Promise<Post[]> => {
    const rows = await safely('blog posts', () => prisma.blog.findMany({ where: { locale: lang } }), [])
    const fallbackCta = I18N[lang].doc.cta as string
    return rows
        .map((r) => {
            const slug = r.slug ?? r.id
            const cta = r.cta ?? ''
            const date = r.publishedAt ?? r.createdAt
            const og = r.ogImage ?? (hasFile(`/assets/blog/${slug}-og.jpg`) ? `/assets/blog/${slug}-og.jpg` : '/assets/blog/default-og.jpg')
            return {
                at: date.getTime(), created: r.createdAt.getTime(),
                post: {
                    id: r.id, slug, title: r.title, description: r.description, category: r.category ?? '', cta: cta || fallbackCta,
                    body: r.content, date: iso(date), updated: iso(r.updatedAt > date ? r.updatedAt : date), service: r.service ?? 'services',
                    keywords: r.keywords, ctaKind: /snapplyze|سنابلايز/i.test(cta) ? 'snapplyze' : 'contact', minutes: readingMinutes(r.content, lang),
                    cover: r.image || '/assets/blog/default.webp', og, legacy: fromOldSite(r.slug),
                } satisfies Post,
            }
        })
        .sort((a, b) => b.at - a.at || b.created - a.created)
        .map((x) => x.post)
})

/** The slugs of the articles that exist in each language (they link the two versions together). */
export const postSlugs = cache(async (): Promise<Record<Lang, Set<string>>> => {
    const out = {} as Record<Lang, Set<string>>
    for (const lang of LANG_LIST) out[lang] = new Set((await posts(lang)).map((p) => p.slug))
    return out
})
