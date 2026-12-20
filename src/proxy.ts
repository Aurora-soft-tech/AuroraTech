// Runs before the cache. Addresses that aren't pages are answered by the one shared not-found page, so
// they never get a cached "not found" of their own (see src/site/exists.ts for why that matters).
import { NextResponse, type NextRequest } from 'next/server'
import { NOT_FOUND, pageExists } from '@/site/exists'

export async function proxy(req: NextRequest) {
    if (await pageExists(req.nextUrl.pathname)) return NextResponse.next()
    return NextResponse.rewrite(new URL(NOT_FOUND, req.url))
}

export const config = {
    // not for Next.js itself, the contact API or the files in public/ (served before any route)
    matcher: ['/((?!_next/|api/|css/|js/|vendor/|assets/|favicon\\.ico$).*)'],
}
