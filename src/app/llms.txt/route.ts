import { llmsTxt } from '@/site/router'

export const revalidate = 3600

export async function GET() {
    return new Response(await llmsTxt(), { headers: { 'content-type': 'text/plain; charset=utf-8' } })
}
