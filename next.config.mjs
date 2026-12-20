/** @type {import('next').NextConfig} */

// Pages are whole HTML documents rendered by src/app/[[...path]]/route.ts (see src/site/).
// URLs end in "/" like the static redesign did: /about/, /ar/blog/<slug>/.

const moved = [
    ['/our-work', '/work/'],
    ['/about-us', '/about/'],
    ['/blogs', '/blog/'],
    ['/privacy-policy', '/privacy/'],
]

const security = [
    { key: 'X-Content-Type-Options', value: 'nosniff' },
    { key: 'X-Frame-Options', value: 'SAMEORIGIN' },
    { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
    { key: 'Permissions-Policy', value: 'camera=(), microphone=(), geolocation=()' },
    { key: 'Strict-Transport-Security', value: 'max-age=63072000; includeSubDomains' },
    { key: 'Cross-Origin-Opener-Policy', value: 'same-origin' },
    {
        key: 'Content-Security-Policy',
        value: "base-uri 'self'; object-src 'none'; frame-ancestors 'self'; form-action 'self'; upgrade-insecure-requests",
    },
]

const nextConfig = {
    trailingSlash: true,
    poweredByHeader: false,
    images: {
        // the images of the blog posts written before the redesign live here
        remotePatterns: [{ hostname: 'wxcdzvfvwxtcamaadfjb.supabase.co', protocol: 'https' }],
    },
    async redirects() {
        return [
            {
                source: '/:path*',
                has: [{ type: 'host', value: 'www.auroratech.me' }],
                destination: 'https://auroratech.me/:path*',
                permanent: true,
            },
            ...moved.flatMap(([from, to]) => [
                { source: from, destination: to, permanent: true },
                { source: `${from}/`, destination: to, permanent: true },
            ]),
            {
                source: '/others/Aurora-Tech-Portfolio.pdf',
                destination: '/assets/docs/Aurora-Tech-Portfolio-2026.pdf',
                permanent: true,
            },
        ]
    },
    async headers() {
        return [
            // css/js URLs carry a ?v=<content hash>, so they can be cached for good
            { source: '/:dir(css|js)/:path*', headers: [{ key: 'Cache-Control', value: 'public, max-age=31536000, immutable' }] },
            { source: '/vendor/:path*', headers: [{ key: 'Cache-Control', value: 'public, max-age=2592000, stale-while-revalidate=86400' }] },
            { source: '/assets/:path*', headers: [{ key: 'Cache-Control', value: 'public, max-age=604800, stale-while-revalidate=2592000' }] },
            { source: '/:path*', headers: security },
        ]
    },
}

export default nextConfig
