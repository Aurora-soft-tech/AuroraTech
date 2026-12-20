// Structured data: one graph per page. Everything points at the same two nodes by @id: the company
// (#org) and the website (#site). Only facts that a visitor can also read on the site belong in here.
import { I18N, SITE, type Lang } from './config'
import { docUrl, ofKind, type Doc } from './data'

type Node = Record<string, unknown>
export const ORG = { '@id': `${SITE}/#org` }

export function orgLd(lang: Lang, all: Record<string, Doc>, full = false): Node {
    const org = {
        '@type': 'Organization', '@id': `${SITE}/#org`, name: 'Aurora Tech', alternateName: 'أورورا تك', url: `${SITE}/`,
        logo: { '@type': 'ImageObject', '@id': `${SITE}/#logo`, url: `${SITE}/assets/brand/icon-512.png`, width: 512, height: 512 },
    }
    if (!full) return org
    // the complete profile lives on the home and about pages
    const contact = { '@type': 'ContactPoint', contactType: 'sales', email: 'info@auroratech.me', availableLanguage: ['Arabic', 'English'] }
    return {
        ...org,
        description: I18N[lang].org_description,
        image: SITE + I18N[lang].og_image,
        email: 'info@auroratech.me',
        telephone: '+201033573845',
        contactPoint: [{ ...contact, telephone: '+201033573845' }, { ...contact, telephone: '+201069965752' }],
        address: { '@type': 'PostalAddress', addressCountry: 'EG' },
        areaServed: [{ '@type': 'Country', name: 'Egypt' }, { '@type': 'Place', name: 'Gulf countries' }, { '@type': 'Place', name: 'Worldwide' }],
        knowsLanguage: ['ar', 'en'],
        knowsAbout: ['Artificial intelligence', 'Chatbots', 'AI agents', 'Retrieval-augmented generation', 'Web development', 'E-commerce',
            'Mobile app development', 'User interface design', 'Digital marketing', 'Search engine optimization', 'Data analytics', 'Cloud computing'],
        hasOfferCatalog: {
            '@type': 'OfferCatalog', name: I18N[lang].services_catalog, itemListElement: ofKind(all, 'service').map((d) => ({
                '@type': 'Offer', itemOffered: { '@type': 'Service', '@id': SITE + docUrl(lang, d) + '#service', name: d.name, description: d.card, url: SITE + docUrl(lang, d) },
            })),
        },
        sameAs: [
            'https://www.linkedin.com/company/aurora-software-tech/',
            'https://www.instagram.com/auroratech.me/',
            'https://www.facebook.com/profile.php?id=61551227603812',
        ],
    }
}

export const siteLd = (): Node => ({
    '@type': 'WebSite', '@id': `${SITE}/#site`, url: `${SITE}/`, name: 'Aurora Tech', alternateName: ['أورورا تك', 'auroratech.me'],
    inLanguage: ['en', 'ar'], publisher: ORG,
})

export type Meta = {
    path: string
    title: string
    description: string
    updated: string
    og_image?: string
    og_type?: string
    og_title?: string
    og_alt?: string
    body_class?: string
    noindex?: boolean
    images?: string[]
    font_families?: string[]
    latest_posts?: string
    article?: { date: string; updated: string; section: string }
    entry?: 'main' | 'page'
}

export function webpageLd(lang: Lang, meta: Meta, kind = 'WebPage', extra: Node = {}): Node {
    const pageUrl = SITE + meta.path
    const image = SITE + (meta.og_image || I18N[lang].og_image)
    return {
        '@type': kind, '@id': `${pageUrl}#webpage`, url: pageUrl, name: meta.title, description: meta.description, inLanguage: lang,
        isPartOf: { '@id': `${SITE}/#site` }, publisher: ORG, dateModified: meta.updated,
        primaryImageOfPage: { '@type': 'ImageObject', url: image, width: 1200, height: 630 }, ...extra,
    }
}

export function snapplyzeLd(lang: Lang, all: Record<string, Doc>): Node {
    const d = all.snapplyze
    return {
        '@type': 'SoftwareApplication', '@id': `${SITE}/snapplyze/#app`, name: 'Snapplyze', url: SITE + docUrl(lang, d), sameAs: d.url,
        applicationCategory: 'BusinessApplication', operatingSystem: 'Web', description: d.description,
        screenshot: d.alts.map((_, i) => `${SITE}${d.shots}/${i + 1}.webp`),
        offers: { '@type': 'Offer', description: '14-day free trial, no card needed' }, creator: ORG, publisher: ORG,
    }
}

export function breadcrumb(items: [string, string][]): Node {
    return {
        '@type': 'BreadcrumbList',
        itemListElement: items.map(([name, path], i) => ({ '@type': 'ListItem', position: i + 1, name, item: SITE + path })),
    }
}

// Python's json.dumps(ensure_ascii=False) and JSON.stringify agree on everything used here.
export function ldScript(objs: Node[]): string {
    const graph = JSON.stringify({ '@context': 'https://schema.org', '@graph': objs })
    return '<script type="application/ld+json">' + graph.replace(/<\//g, '<\\/') + '</script>'
}
