/**
 * One-off: copies the redesign's articles and case studies into the database.
 *
 *     npm run db:import            # writes to the database in DATABASE_URL
 *     npm run db:import -- --dry   # only prints what it would write
 *
 * Reads prisma/seed/blog/{en,ar}/*.md and prisma/seed/work/{en,ar}/*.md. Every row is keyed by
 * (slug, locale), so running it again updates the same rows instead of adding copies. It never
 * deletes anything: the posts already in the database stay as they are.
 *
 * Run `npm run db:push` first, so the new columns and the case_studies table exist.
 */
import { readdirSync, readFileSync, existsSync } from 'node:fs'
import { join } from 'node:path'
import { PrismaClient } from '@prisma/client'
import { frontMatter } from '../src/site/md/texts'

const ROOT = join(__dirname, '..')
const LANGS = ['en', 'ar'] as const
const dry = process.argv.includes('--dry')
const prisma = new PrismaClient()

const list = (v: unknown) => (Array.isArray(v) ? v.map(String) : typeof v === 'string' && v ? [v] : [])
const names = (v: unknown) => String(v ?? '').split(',').map((x) => x.trim()).filter(Boolean)

/** Width and height of a .webp file (VP8 / VP8L / VP8X headers). */
function webpSize(file: string): [number, number] | undefined {
    if (!existsSync(file)) return undefined
    const b = readFileSync(file)
    if (b.toString('ascii', 0, 4) !== 'RIFF' || b.toString('ascii', 8, 12) !== 'WEBP') return undefined
    const kind = b.toString('ascii', 12, 16)
    if (kind === 'VP8 ') return [b.readUInt16LE(26) & 0x3fff, b.readUInt16LE(28) & 0x3fff]
    if (kind === 'VP8L') {
        const bits = b.readUInt32LE(21)
        return [(bits & 0x3fff) + 1, ((bits >> 14) & 0x3fff) + 1]
    }
    if (kind === 'VP8X') return [b.readUIntLE(24, 3) + 1, b.readUIntLE(27, 3) + 1]
    return undefined
}

async function blog() {
    let n = 0
    for (const lang of LANGS) {
        const dir = join(ROOT, 'prisma/seed/blog', lang)
        for (const file of readdirSync(dir).filter((f) => f.endsWith('.md')).sort()) {
            const { meta, body } = frontMatter(readFileSync(join(dir, file), 'utf8'))
            const m = meta as Record<string, unknown>
            const slug = String(m.slug).replace(/\/+$/, '').split('/').pop()!
            // the files share one date; the number in the file name sets the order (higher = newer)
            const nr = parseInt(file, 10) || 0
            const publishedAt = new Date(`${m.date}T09:00:00Z`)
            publishedAt.setUTCMinutes(nr)
            const cover = existsSync(join(ROOT, `public/assets/blog/${slug}.webp`)) ? `/assets/blog/${slug}.webp` : '/assets/blog/default.webp'
            const og = existsSync(join(ROOT, `public/assets/blog/${slug}-og.jpg`)) ? `/assets/blog/${slug}-og.jpg` : null
            const data = {
                title: String(m.title), description: String(m.meta_description), content: body,
                keywords: [String(m.target_keyword ?? ''), ...list(m.secondary_keywords)].filter(Boolean),
                image: cover, ogImage: og, category: m.category ? String(m.category) : null, cta: m.cta ? String(m.cta) : null,
                service: m.service ? String(m.service) : null, publishedAt,
                // keep the article's own "updated" date; later edits in the database move it on
                updatedAt: m.updated ? new Date(`${m.updated}T09:00:00Z`) : publishedAt,
            }
            console.log(`blog  ${lang}  ${slug}  (${publishedAt.toISOString()})`)
            if (!dry) await prisma.blog.upsert({ where: { slug_locale: { slug, locale: lang } }, create: { slug, locale: lang, ...data }, update: data })
            n++
        }
    }
    return n
}

async function work() {
    let n = 0
    for (const lang of LANGS) {
        const dir = join(ROOT, 'prisma/seed/work', lang)
        for (const file of readdirSync(dir).filter((f) => f.endsWith('.md')).sort()) {
            const { meta, body } = frontMatter(readFileSync(join(dir, file), 'utf8'))
            const m = meta as Record<string, string>
            const slug = file.replace(/\.md$/, '')
            const shots = `/assets/work/${slug}`
            const alts = Object.entries(m).filter(([k]) => k.startsWith('alt ')).sort(([a], [b]) => parseInt(a.slice(4)) - parseInt(b.slice(4))).map(([, v]) => v)
            // the first picture is the cover (cover.webp / cover-m.webp); the rest make the gallery
            const images = alts.map((alt, i) => {
                const src = `${shots}/${i + 1}.webp`
                const size = webpSize(join(ROOT, 'public', src))
                if (!size) throw new Error(`${lang}/${file}: missing public${src}`)
                return { src, alt, width: size[0], height: size[1] }
            })
            const data = {
                order: parseInt(m.order ?? '0', 10) || 0, name: m.name, card: m.card, kicker: m.kicker, h1: m.h1, title: m.title,
                description: m.description, lede: m.lede, body, url: m.url || null, services: names(m.services),
                facts: Object.entries(m).filter(([k]) => k.startsWith('fact ')).map(([k, v]) => [k.slice(5), v]),
                cover: `${shots}/cover.webp`, coverMobile: `${shots}/cover-m.webp`, images,
                updatedAt: new Date(`${m.updated ?? new Date().toISOString().slice(0, 10)}T09:00:00Z`),
            }
            console.log(`work  ${lang}  ${slug}  (${images.length} pictures)`)
            if (!dry) await prisma.caseStudy.upsert({ where: { slug_locale: { slug, locale: lang } }, create: { slug, locale: lang, ...data }, update: data })
            n++
        }
    }
    return n
}

async function main() {
    if (!process.env.DATABASE_URL) throw new Error('DATABASE_URL is not set')
    const host = process.env.DATABASE_URL.replace(/^[^@]*@/, '').replace(/[/?].*$/, '')
    console.log(`${dry ? 'dry run, nothing is written' : 'writing to'}: ${host}\n`)
    const posts = await blog()
    const studies = await work()
    console.log(`\n${dry ? 'would write' : 'wrote'} ${posts} blog posts and ${studies} case studies`)
}

main()
    .catch((e) => {
        console.error(e)
        process.exitCode = 1
    })
    .finally(() => prisma.$disconnect())
