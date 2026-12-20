import { WEBMANIFEST } from '@/site/router'

// a fixed file: build it once (route handlers are dynamic by default since Next.js 15)
export const dynamic = 'force-static'

export function GET() {
    return new Response(WEBMANIFEST, { headers: { 'content-type': 'application/manifest+json' } })
}
