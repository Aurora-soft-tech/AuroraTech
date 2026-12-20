// Site-wide settings. The texts of both languages live in site/i18n.json.
import i18n from '../../site/i18n.json'
import manifestJson from './generated/manifest.json'

export const SITE = 'https://auroratech.me'
export const INDEXNOW_KEY = '6765dff526d27dd87e52357379604391' // public by design: see tools/indexnow.py

export type Lang = 'en' | 'ar'
export const LANG_LIST: Lang[] = ['en', 'ar']

export const LANGS = {
    en: { prefix: '', dir: 'ltr', locale: 'en_US', hreflang: 'en' },
    ar: { prefix: '/ar', dir: 'rtl', locale: 'ar_EG', hreflang: 'ar' },
} as const

export const FONTS: Record<Lang, string> = {
    en: 'https://fonts.googleapis.com/css2?family=Bodoni+Moda:ital,opsz,wght@0,6..96,400..600;1,6..96,400..500&family=IBM+Plex+Mono:wght@400;500&family=Instrument+Sans:wght@400..600&display=swap',
    ar: 'https://fonts.googleapis.com/css2?family=Amiri:ital,wght@0,400;0,700;1,400&family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&display=swap',
}

// the company portfolio; every page offers both languages
export const PORTFOLIO = { en: '/assets/docs/Aurora-Tech-Portfolio-2026.pdf', ar: '/assets/docs/Aurora-Tech-Portfolio-2026-AR.pdf' }

// i18n.json is deep and loosely shaped (labels, lists, nested sections)
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type Texts = Record<string, any>
export const I18N = i18n as unknown as Record<Lang, Texts>

/** Written by scripts/manifest.mjs before every `next dev` / `next build`. */
export const MANIFEST = manifestJson as unknown as {
    css: string
    entries: Record<'main' | 'page', string>
    importmap: string
    modules: Record<'main' | 'page', string[]>
    art: Record<string, string>
    sizes: Record<string, [number, number]>
    files: string[]
    templates: Record<string, string>
    pages: Record<string, string>
}

export const url = (lang: Lang, path: string) => LANGS[lang].prefix + path
export const hasFile = (p: string) => MANIFEST.files.includes(p)
export const today = () => new Date().toISOString().slice(0, 10)
