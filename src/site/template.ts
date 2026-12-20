// The templates in site/ use two tags: {{ some.key }} and {% include "partials/x.html" %}.
import { MANIFEST } from './config'
import { PATHS, icon } from './md/icons'

// every template can use {{ icon.mail }} and {{ art.faq }} (the address of a picture in public/assets/art)
const SHARED = {
    icon: Object.fromEntries(Object.keys(PATHS).map((name) => [name, icon(name)])),
    art: Object.fromEntries(Object.entries(MANIFEST.art).map(([name, src]) => [name.replace(/-/g, '_'), src])),
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- template values: strings, numbers, nested objects
export type Ctx = Record<string, any>

function lookup(ctx: Ctx, key: string): string {
    let cur: unknown = { ...SHARED, ...ctx }
    for (const part of key.split('.')) {
        if (cur && typeof cur === 'object' && part in cur) cur = (cur as Ctx)[part]
        else throw new Error(`template key not found: ${key}`)
    }
    return String(cur)
}

export function template(name: string): string {
    const tpl = MANIFEST.templates[name]
    if (tpl === undefined) throw new Error(`template not found: ${name}`)
    return tpl
}

export function render(tpl: string, ctx: Ctx, depth = 0): string {
    if (depth > 8) throw new Error('include depth')
    tpl = tpl.replace(/{%\s*include\s+"([^"]+)"\s*%}/g, (_, name) => render(template(name), ctx, depth + 1))
    return tpl.replace(/{{\s*([\w.]+)\s*}}/g, (_, key) => lookup(ctx, key))
}

/** Text from the database goes into templates as it is: keep it from being read as template tags. */
export const inert = (html: string) => html.replace(/{{/g, '&#123;&#123;').replace(/{%/g, '&#123;%')
