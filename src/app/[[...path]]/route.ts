// Every page of the site. The pages are whole HTML documents put together in src/site/ from the
// templates in site/, the texts in content/pages/ and the blog posts and projects in the database.
// They are built ahead of time and refreshed every 10 minutes (ISR); new blog posts and projects
// appear without a deploy.
//
// Why a route handler and not page.tsx: the home page is a WebGL scene driven by plain JavaScript
// modules (public/js/) that change the page while it runs. React would try to hydrate the same DOM and
// throw it away on the first difference, so the pages are served as finished HTML instead.
import { feed } from '@/site/pages'
import { allPages, renderPath, split } from '@/site/router'

export const revalidate = 600
export const dynamicParams = true

export async function generateStaticParams() {
    return (await allPages()).map((path) => ({ path }))
}

export async function GET(_req: Request, { params }: { params: Promise<{ path?: string[] }> }) {
    const segments = (await params).path ?? []
    const { lang, rest } = split(segments)
    if (rest.join('/') === 'blog/feed.xml') {
        return new Response(await feed(lang), { headers: { 'content-type': 'application/rss+xml; charset=utf-8' } })
    }
    const page = await renderPath(segments)
    return new Response(page.html, { status: page.status ?? 200, headers: { 'content-type': 'text/html; charset=utf-8' } })
}
