// Blog posts written on the old site (rows without a slug) use GitHub-flavoured Markdown: code blocks,
// pictures, nested lists. src/site/md/texts.ts follows the redesign's smaller Markdown on purpose, so
// those posts go through `marked` instead. Raw HTML is shown as text, as the old site did.
import { Marked, type Tokens } from 'marked'
import { esc, plain } from './texts'

export function legacyMarkdown(md: string): { html: string; toc: [string, string][] } {
    const toc: [string, string][] = []
    const used = new Set<string>()
    const marked = new Marked({
        gfm: true,
        renderer: {
            heading({ tokens, depth, text }: Tokens.Heading) {
                if (depth === 1) return '' // the page template renders the title as <h1>
                const label = plain(text)
                let id = label.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '-').replace(/^-+|-+$/g, '').slice(0, 60) || `s${used.size}`
                while (used.has(id)) id += '-2'
                used.add(id)
                if (depth === 2) toc.push([id, label])
                return `<h${depth} id="${id}">${this.parser.parseInline(tokens)}</h${depth}>\n`
            },
            link({ href, title, tokens }: Tokens.Link) {
                const external = /^https?:\/\//.test(href) && !href.startsWith('https://auroratech.me')
                return `<a href="${esc(href)}"${title ? ` title="${esc(title)}"` : ''}${external ? ' target="_blank" rel="noopener"' : ''}>${this.parser.parseInline(tokens)}</a>`
            },
            image({ href, title, text }: Tokens.Image) {
                return `<img src="${esc(href)}" alt="${esc(text)}"${title ? ` title="${esc(title)}"` : ''} loading="lazy" decoding="async">`
            },
            code({ text, lang }: Tokens.Code) {
                const cls = lang ? ` class="language-${esc(lang.split(/\s/)[0])}"` : ''
                return `<pre><code${cls}>${esc(text)}</code></pre>\n`
            },
            html({ text }: Tokens.HTML | Tokens.Tag) {
                return esc(text)
            },
        },
    })
    return { html: marked.parse(md, { async: false }) as string, toc }
}
