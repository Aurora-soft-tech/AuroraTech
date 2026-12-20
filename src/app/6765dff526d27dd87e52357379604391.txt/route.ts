// IndexNow ownership key (public by design: see tools/indexnow.py)
import { INDEXNOW_KEY } from '@/site/router'

// a fixed file: build it once (route handlers are dynamic by default since Next.js 15)
export const dynamic = 'force-static'

export function GET() {
    return new Response(INDEXNOW_KEY, { headers: { 'content-type': 'text/plain; charset=utf-8' } })
}
