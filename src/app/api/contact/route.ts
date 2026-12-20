// POST /api/contact: sends a contact-form enquiry through Resend.
// Environment variables (Vercel → Project → Settings → Environment Variables):
//   RESEND_API_KEY  – the Resend API key
//   EMAIL           – the verified sender/recipient address, e.g. info@auroratech.me
// If this fails, the form (public/js/ui/form.js) falls back to opening the visitor's mail app.

export const dynamic = 'force-dynamic'

const esc = (s: unknown) =>
    String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]!)

// every field arrives as untrusted input: force a short, single-line (or multi-line) string
const str = (v: unknown, max: number, multiline = false) => {
    let s = typeof v === 'string' ? v : ''
    if (!multiline) s = s.replace(/[\r\n\t]+/g, ' ')
    return s.trim().slice(0, max)
}

const json = (body: object, status = 200) => Response.json(body, { status })

export async function POST(req: Request) {
    let body: Record<string, unknown> = {}
    try {
        const parsed = await req.json()
        if (parsed && typeof parsed === 'object') body = parsed
    } catch {
        /* empty or malformed body: validation below rejects it */
    }
    // honeypot: people never see this field; bots fill it. Answer "ok" and send nothing.
    if (str(body.website, 200)) return json({ success: true })

    const name = str(body.name, 60)
    const email = str(body.email, 120)
    const phone = str(body.phone, 40)
    const company = str(body.company, 80)
    const message = str(body.message, 3000, true)
    const page = str(body.page, 200)
    const lang = body.lang === 'ar' ? 'ar' : 'en'
    const needs = Array.isArray(body.needs) ? body.needs.slice(0, 10).map((n) => str(n, 40)).filter(Boolean) : []

    const errors: string[] = []
    if (name.length < 2) errors.push('name')
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) errors.push('email')
    if (message.length < 10) errors.push('message')
    if (errors.length) return json({ success: false, error: `Invalid: ${errors.join(', ')}` }, 400)

    const { RESEND_API_KEY, EMAIL } = process.env
    if (!RESEND_API_KEY || !EMAIL) {
        console.error('contact: RESEND_API_KEY or EMAIL is not set')
        return json({ success: false, error: 'Mail is not configured' }, 500)
    }

    const html = `
    <p><b>From:</b> ${esc(name)} &lt;${esc(email)}&gt;${phone ? ` · ${esc(phone)}` : ''}${company ? ` · ${esc(company)}` : ''}</p>
    ${needs.length ? `<p><b>Interested in:</b> ${needs.map(esc).join(', ')}</p>` : ''}
    <p style="white-space:pre-wrap">${esc(message)}</p>
    <p style="color:#888">Sent from ${esc(page)} (${lang === 'ar' ? 'Arabic' : 'English'} site)</p>`

    try {
        const r = await fetch('https://api.resend.com/emails', {
            method: 'POST',
            headers: { Authorization: `Bearer ${RESEND_API_KEY}`, 'Content-Type': 'application/json' },
            body: JSON.stringify({
                from: EMAIL,
                to: EMAIL,
                reply_to: email,
                subject: `New enquiry: ${name}${company ? ` (${company})` : ''} - ${new Date().toLocaleString('en-GB', { timeZone: 'Africa/Cairo' })}`,
                html,
            }),
        })
        if (!r.ok) {
            console.error('contact: Resend responded', r.status, await r.text().catch(() => ''))
            return json({ success: false, error: 'Mail service error' }, 502)
        }
    } catch (err) {
        console.error('contact: could not reach Resend', err)
        return json({ success: false, error: 'Mail service unreachable' }, 502)
    }
    return json({ success: true })
}

export function GET() {
    return json({ success: false, error: 'Method not allowed' }, 405)
}
