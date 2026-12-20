import { sitemap } from '@/site/router'

export const revalidate = 3600

export async function GET() {
    return new Response(await sitemap(), { headers: { 'content-type': 'application/xml; charset=utf-8' } })
}
