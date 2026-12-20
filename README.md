# Aurora Tech: *Woven Light*

The new auroratech.me is one continuous 3D world you travel through by scrolling. It comes in English (`/`) and Arabic (`/ar/`). Around it are ordinary pages that people and search engines can open directly: seven services, six projects, Snapplyze, about, questions, privacy, a blog and contact, all in both languages.

**The idea.** An aurora is a curtain of vertical rays of light, and a loom's warp is a curtain of vertical threads. The Jacquard loom was also the first programmable machine: Ada Lovelace wrote in 1843 that the Analytical Engine *"weaves algebraical patterns just as the Jacquard loom weaves flowers and leaves."* So the whole site is a loom made of aurora light. A shuttle weaves software, AI and growth out of it, and every chapter is a stage of the weaving.

## How the site is built

The site is a **Next.js 16** app (App Router, React 19) with a **PostgreSQL** database through **Prisma**.

- **Every page is a complete HTML document** rendered by `src/app/[[...path]]/route.ts`, from the templates in `site/`, the texts in `content/pages/` and the rows in the database. The home page is a WebGL world driven by plain JavaScript modules (`public/js/`) that change the page while it runs, so the pages are not React components: React would try to take over the same HTML and throw away what the scripts built.
- **Blog posts and projects (case studies) come from the database** (`prisma/schema.prisma`: `Blog`, `CaseStudy`). Services, Snapplyze, about, questions and privacy are Markdown files in `content/pages/`.
- **Pages are built ahead of time and refreshed every 10 minutes** (ISR, `revalidate` in the route). A new post or project in the database shows up within 10 minutes, without a deploy; a page that doesn't exist yet (a new post) is rendered on its first visit.
- **The renderer** is in `src/site/`: `pages.ts` (every kind of page), `router.ts` (address → page, sitemap, robots, llms.txt), `data.ts` (texts + database), `ld.ts` (structured data), `template.ts` (`{{ … }}` and `{% include %}` in the templates), `md/` (Markdown → page sections). Text from the database may not use template tags: `inert()` makes sure of that.
- `scripts/manifest.mjs` runs before `dev` and `build` and writes `src/site/generated/manifest.json` (not committed): the templates and texts, a content hash for every CSS/JS file (`style.css?v=…`), the import map, the list of modules each page preloads, and picture sizes. So the server never reads files at runtime.
- `src/app/api/contact/route.ts` sends the contact form through Resend.

```
src/app/            routes: every page, sitemap.xml, robots.txt, llms.txt, site.webmanifest, api/contact
src/site/           the renderer (TypeScript)
src/server/db.ts    the Prisma client
site/               page templates (layout, partials, home/contact/blog pages), i18n.json
content/pages/      services, Snapplyze, about, questions, privacy (en + ar)
prisma/             schema.prisma; seed/ holds the redesign's 4 articles and 5 projects
public/             css, js, vendor (three.js, Lenis), assets (models, pictures, PDFs)
scripts/            manifest.mjs, import-content.ts, oracle-check.ts
tools/              Python design tools (pictures, line drawings, share images) and a reference build
blender/, design/   source files for the 3D models and pictures
```

## Running it

```bash
npm install
cp .env.example .env        # then set DATABASE_URL
npm run db:push             # creates/updates the tables
npm run dev                 # http://localhost:3000
```

Without a `DATABASE_URL` the site still runs: it shows no blog posts and only Snapplyze under "work".

- `?debug` exposes `window.__aurora` (rig, worlds, `goto()`, `stop('svc-2')`, `step()`).
- `?stats` shows a live readout: fps, frame and GPU time, the graphics card, the quality level the device settled on, render size and MSAA.
- `?lean` forces the economy mode used on browsers without GPU acceleration.
- `?lite` forces the no-WebGL fallback (also used automatically when WebGL fails or the graphics driver resets).

Checks:

- `npx tsc --noEmit` and `npm run build`.
- `npx tsx scripts/oracle-check.ts` compares the TypeScript Markdown renderer with the Python original (`tools/oracle_dump.py` writes the expected output).
- `python3 tools/build.py && python3 tools/check.py` builds the same site as static files into `dist/` (from the files, not the database) and checks links, pictures, titles, language versions, structured data and the sitemap.

## Editing content

| What | Where |
|------|-------|
| Blog posts | the `blogs` table (see below) |
| Projects | the `case_studies` table, pictures in `public/assets/work/<slug>/` (see below) |
| Home page copy | `site/pages/en/home.html`, `site/pages/ar/home.html` |
| Services, Snapplyze, about, questions, privacy | `content/pages/{en,ar}/` (Markdown) |
| Contact page, blog templates, 404 | `site/pages/{en,ar}/contact.html`, `blog.html`, `post.html`, `site/pages/en/404.html` |
| Nav, menu, footer, form labels, SEO names | `site/i18n.json` (both languages) |
| Shared markup | `site/layout.html`, `site/partials/`, `site/templates/doc.html` |
| Line drawings and icons of the other pages | `tools/art.py` (run it after a change), `src/site/md/icons.ts` |
| Woven hero words, 3D labels, sound pill text, project gallery text | `public/js/i18n.js` |
| Projects shown in the 3D frame on the home page | `PROJECTS` in `public/js/i18n.js` and the cards in `site/pages/{en,ar}/home.html` |
| Portfolio PDFs (both languages are offered on every page) | `PORTFOLIO` in `src/site/config.ts` |
| Snapplyze sign-up URL, form endpoint | `public/js/config.js` |
| Where each set piece stands, camera keys | `public/js/world/layout.js` |

The Arabic pages are written as Arabic, not machine translated: plain Modern Standard Arabic with the words Egyptian and Gulf clients actually use (تطبيقات الموبايل، شات بوت، السوشيال ميديا). Change both languages when you change the meaning of something. Arabic typography uses Amiri for headings and IBM Plex Sans Arabic for text, with no letter-spacing or capitals; the layout mirrors automatically (`dir="rtl"` and logical CSS properties).

**Pages in `content/pages/`:** one Markdown file per page and language, with the same file name in both. The header holds the name, the title and description for search results, the short `card` text used in lists, and `fact …:` lines for the short facts under the top of the page. `*words*` in `h1` get the aurora colours. Change `updated:` when you change the text: that date appears on the page and in the sitemap. Links are written without the language folder (`/services/ai/`); a link to a page that doesn't exist is shown as plain text.

### Blog posts (database)

One row in `blogs` per article and language. Give the English and the Arabic row the same `slug`, so the two link to each other; the address is `/blog/<slug>/` and `/ar/blog/<slug>/`.

| Column | What |
|--------|------|
| `slug`, `locale` | address and language (`en` or `ar`); together unique |
| `title`, `description`, `keywords` | headline, search description, keywords |
| `content` | the article in Markdown, starting with `# Title`; links without the language folder (`/services/ai/`) |
| `image`, `ogImage` | cover (16:9) and share picture (1200×630); empty → the default pictures |
| `category`, `service`, `cta` | the label, the service linked under the article (`services/ai`), the closing line (mentioning Snapplyze points the button to Snapplyze) |
| `publishedAt` | the date shown; empty → `createdAt` |

Posts written on the old site have no `slug`; their Arabic versions use the English post's id as slug. They keep their old addresses `/blog/<id>/` and `/ar/blog/<id>/` and are read as GitHub-flavoured Markdown (`src/site/md/legacy.ts`), so code blocks and pictures still work.

Covers: save a 16:9 PNG as `design/blog-covers/<slug>.png` and run `python3 tools/images.py`. That writes `public/assets/blog/<slug>.webp` and `<slug>-og.jpg`; commit them and point `image`/`ogImage` at them, or upload pictures elsewhere and use their URLs.

### Projects (database)

One row in `case_studies` per project and language, same `slug` in both: `name`, `card` (short text for lists), `kicker`, `h1`, `title`, `description`, `lede`, `body` (Markdown), `facts` (`[["Industry","…"],…]`), `services` (`["web-development",…]`), `order`, `url` (live link, optional). The pictures live in `public/assets/work/<slug>/`: `cover.webp` (1920×1016), `cover-m.webp` (1000×529) and `1.webp`, `2.webp`… (1600×900); `images` lists them with their alt texts, the first one standing for the cover.

### Importing the redesign's articles and projects

`prisma/seed/` holds the redesign's 4 articles and 5 projects in both languages. To copy them into a database:

```bash
npm run db:push               # adds the new columns and the case_studies table
npm run db:import -- --dry    # shows what it would write
npm run db:import             # writes it
```

It updates rows with the same `slug` and language instead of adding copies, and never deletes anything.

## The other pages

Services, projects, Snapplyze, about, questions, privacy, the blog, contact and the 404 page share one design: the colours, type and aurora of the home page, without its 3D journey. The aurora belongs to the top of the page and stops drawing once you scroll past it. Each service has its own colour and its own line drawing (`public/assets/art/*.svg`, made by `python3 tools/art.py`, or `python3 tools/art.py cta` for one). The drawings are still pictures; on computers `public/js/ui/drawing.js` lets light run along some of their threads, on a small canvas above the picture. Don't animate the SVG files themselves: the browser then paints the whole drawing again for every frame (measured: 86% of the processor instead of 3%).

**You write text, the build picks the component.** Every `## heading` in `content/pages/` becomes a section, and the shape of the text under it decides how it looks (`src/site/md/components.ts`):

| You write | It becomes |
|-----------|------------|
| `### question` and an answer, several times | questions that fold open (also readable without JavaScript) |
| a table whose last column is only links | a list of problems, each leading to the page that solves it |
| any other table | a comparison; Yes and No become marks, a `**bold**` heading makes that column stand out, and on phones every row becomes a card |
| a numbered list, `1. **Title.** Text` | steps along one thread |
| a list, `- :chat: **Title.** Text` | cards with icons (first list on service and company pages) or rows (later lists, and project pages) |
| a list of links to projects | project cards with their pictures |
| a list of short names | chips |
| any other list | check marks |
| `**Mission:** text` paragraphs | large statements side by side |
| paragraphs | plain text beside the heading |

The icon names are the keys of `PATHS` in `src/site/md/icons.ts`; a name that doesn't exist is an error. The styles are in the "INNER PAGES" part of `public/css/style.css`, and `site/templates/doc.html` holds the page around the sections.

## Search engines and AI assistants (SEO + GEO)

What the site takes care of:

- **A real page for every topic.** Each service, project and Snapplyze has its own address in both languages, opens with a one-sentence answer to "what is this?", and is linked from the home page, the footer and related pages. Everything is in the HTML, so it can be read without running the 3D.
- **Per page:** title, description, canonical address, `hreflang` (en, ar, x-default), a share picture, Open Graph and Twitter cards, and permission for large pictures and full-length quotes.
- **Structured data** as one connected graph: the company (`#org`, complete on the home and about pages), the website, the page itself, and its Service, CreativeWork, SoftwareApplication (Snapplyze), BlogPosting, FAQPage and breadcrumb. It repeats only what visitors can read. No invented ratings, prices or addresses: Google penalises those.
- **Honest dates:** `updated:` on each page feeds the visible date, the structured data and the sitemap. They don't change just because the site was rebuilt.
- `sitemap.xml` (both languages, with pictures), `blog/feed.xml` (RSS) and `robots.txt`, which lets in search engines and AI assistants. The names are listed in `ROBOTS` in `src/site/router.ts`, so blocking one is a one-line change. `llms.txt` lists the pages for tools that look for it (Google ignores it).

Share pictures are made by `python3 tools/og.py` (needs Chrome and Pillow). Run it after changing a page's name or card text.

What only the owner can do, and it matters more than any markup:

1. Add it to **Google Search Console** and **Bing Webmaster Tools** and submit `https://auroratech.me/sitemap.xml`. After each bigger update, `python3 tools/indexnow.py --send` tells Bing which pages changed.
2. Create a **Google Business Profile**, and keep the company name, phone and address identical on every profile (LinkedIn, Instagram, Facebook, directories).
3. Get mentioned elsewhere: clients linking to their case study, directory profiles, reviews, articles. AI assistants recommend companies that other sites talk about.
4. Keep publishing articles built on your own experience, with real numbers.

## Deploying (Vercel)

1. Framework preset: **Next.js** (the default). Build command: `npm run build`.
2. *Project → Settings → Environment Variables*: `DATABASE_URL`, `RESEND_API_KEY` and `EMAIL` (e.g. `info@auroratech.me`, verified in Resend). Without the Resend ones the contact form opens the visitor's mail app instead.
3. Before the first deploy of this version, run `npm run db:push` against the production database (it only adds columns and a table), then `npm run db:import` if the redesign's articles and projects should go live.
4. When the Snapplyze sign-up page is live, put its URL in `snapplyzeUrl` in `public/js/config.js`.

`next.config.mjs` sets: addresses ending in `/`; `www.` → the bare domain; the old site's `/our-work`, `/about-us`, `/blogs`, `/privacy-policy` and its PDF → the new pages; caching (CSS/JS for a year, as every URL carries a content hash; assets for a week); and the security headers (HSTS, `nosniff`, `SAMEORIGIN` framing, referrer policy, permissions policy, a small content security policy).

## The journey (home page)

| # | Chapter | What you see |
|---|---------|--------------|
| 00 | **Woven light** (hero) | A curtain of aurora threads over a mirror lake. Words appear *in* the threads: inside a calm window of the curtain, every thread that falls on a letter lights up, like a Jacquard loom lifting the warp threads a pattern needs (WEBSITES, AI AGENTS, CHATBOTS… or مواقع، وكلاء أذكياء… in Arabic). When the word changes, its light drains down the threads and the next word climbs up into place. Running the cursor (or a finger) across the curtain plucks the threads like a harp, and the letters ripple with them. |
| 01 | **Where it began** (origin) | The first program: a large punched card whose holes form a picture. A reading bar scans it row by row, the threads under each hole lift and glow, and the same row is woven in colour into the cloth below, so you watch holes become a picture. The card then flips to the next design (a flower, our logo, a mobile app, an AI chat), and the copy names what is being woven. |
| 02 | **Services** | Seven spools stand in an arc, and all their threads meet in one brass eye. The camera stops at each spool. The one in focus lifts and spins up under a column of light, its winding glows from inside, its rim lights up, rings of light ripple across the water and its thread pulses to the eye; it draws its own emblem in the air (neural net, browser, phone, bezier pen, megaphone, chart, cloud) and plays its note. The other six step back into the dark. |
| 03 | **AI** | Five layers of woven light, like the layers of a neural network. The layer nearest the camera comes into focus, and the 14 AI disciplines glow as labelled nodes. |
| 04 | **Snapplyze** | A tangle of raw data passes through the analyst's reed (a Blender turbine ring) and comes out combed into a woven bar chart with a trend line. Includes an illustrative analyst chat. |
| 05 | **Our work** | One live loom frame between two Blender brass rods. Arriving at a project weaves it: the previous cloth unravels (its weft slips out sideways, bottom row first), then the new screenshot is woven from the top down, each weft row shooting across as a streak of light. Once woven, the project is the real screenshot at full resolution and true colour (drawn after tone mapping and bloom via `stage.overlays`); hovering magnifies it under a lens; clicking opens the gallery; the beads under the frame (one per project) jump between projects. |
| 06 | **How we work** | A full Blender floor loom actually weaves. Each of the four steps (Discover, Design, Build, Grow) dims the loom and lights up the parts that step is about: warp, heddles and treadles, shuttle and reed, cloth beam. |
| 07 | **Blog + contact** | The three latest articles, then the Aurora Tech mark in woven light and the contact form. |

**Sound** is on by default, but browsers only allow audio after a click, tap or key press, so it starts with the visitor's first one (the hero pill says so). The nav toggle turns it off, and that choice is remembered. Everything is synthesised in the browser (no audio files), in one key that follows the chapter you're in: a very quiet pad plus a slow, fixed music-box pattern; a soft, deep rush of air that follows your real scroll speed and direction (silent at rest); a felt "settle" and one bell note when you land on a section, taken from that chapter's melody, so stepping through cards walks up and down a tune; aurora strings that only play notes of the current chord; a note per service spool; a weaving run for each project; the loom's clack. All levels are in `LEVEL` at the top of `public/js/ui/audio.js`; `LEVEL.master` is the overall volume.

**One rule decides the layout, at every window size.** Either the text stands beside the 3D scene, or (phones, upright tablets, any window about as tall as it is wide) it sits in a card under it. The rule is written twice, in `public/js/core/viewport.js` for the camera and in `public/css/style.css` (search for "stacked") for the page: change both together, or the scene moves away from text that isn't there. Everything else is measured: on load and after every resize `public/js/core/rig.js` works out which part of the screen the text leaves free, and the word in the threads (`placeWords` in `public/js/main.js`) and the project frame (`fit` in `public/js/world/layout.js`) are sized to that space. On the other pages the menu bar, the content and the footer share the same edges. After a layout change, drag a window through in-between sizes (about 600 to 1300 px wide, short and tall), not only a phone and a laptop.

**Scrolling snaps, gently.** Every `[data-cam]` block on the home page is a stop. Scrolling itself is never touched; only after you let go does the page finish the move you started: a short push (one wheel notch, a small swipe) carries on to the next section, a tiny nudge settles back, and a long scroll finishes in the direction you were going. The glide starts at the speed the page is already moving, so it feels like momentum, and any new input takes over instantly. Tall blocks (forms, long lists) and the footer scroll freely. Arrow keys, Page Up/Down, Space, Home and End jump stop to stop. The logic is in `public/js/core/snap.js`.

**On phones and tablets** the browser's own scroll snapping takes over (`html.touch-snap` in `public/css/style.css`): one swipe moves one section, however hard it is, and the page never rests between two. Sections taller than the screen, and the footer, scroll freely. A thin chapter rail at the edge of the screen (tap it, or slide a thumb along it) jumps straight to a chapter; far jumps dip to dark for a moment instead of flying through every scene.

**The menu goes to the same place from everywhere.** Every entry opens its own page, on the home page too, and the pages fade into each other while the menu bar stays put. On the home page you still reach the chapters by scrolling, with the arrow keys or with the chapter rail. The links are listed once, in `navHtml` in `src/site/pages.ts`.

## Performance

- glTF models are meshopt-compressed (4.3 MB down to 1 MB). Screenshots and covers are WebP. Unused three.js addons are pruned (`python3 tools/prune_vendor.py --apply`, 7.2 MB down to 1.1 MB).
- The first frame needs only the curtain. The other chapters stream in behind it, in the order you meet them, and are compiled before they're shown so scrolling never stalls.
- Lights come from a fixed pool (8 point + 2 spot, fewer on phones), so shaders never recompile mid-scroll. Chapters outside the camera's reach aren't drawn.
- Quality adapts to the device instead of guessing: `public/js/core/stage.js` measures real frame intervals (and real GPU time through `EXT_disjoint_timer_query_webgl2` where available) and settles on the richest of four levels the device holds at its refresh rate (up to 120 Hz). It starts conservatively (strong GPUs at 1.25× with 4× MSAA), drops quickly if frames slip, and only climbs when the GPU timer proves there is headroom. Steps have hysteresis and a ceiling, so it never flip-flops. Every thread is anti-aliased analytically in its shader (exact pixel coverage), so lines stay smooth at any level.
- Phones aim for a steady 60 fps and drop to about 30 once nothing has been touched for a moment, which keeps them cool. While the menu or a project gallery covers the page, the 3D behind it stops drawing. The limit is `due()` in `public/js/main.js`.
- Background spools use a light version of the model with the same outline (`public/js/gl/lod.js`). Phones also get fewer lights, smaller project covers and a lake reflection that refreshes every second frame.
- Every page preloads all the modules it needs (module graphs in `scripts/manifest.mjs`), so the browser fetches them together instead of discovering them one level at a time.
- The cursor is the system cursor (needle's-eye images in `public/assets/brand/cursor*.png`), so it never lags behind the hand; the canvas only draws the thread trailing it.
- Freshly streamed worlds are drawn once off-screen right after loading, so their buffers and textures upload before you reach them (no first-sight stalls). The lake reflection resolution follows the quality level.
- The HTML layer never forces a layout inside the frame loop: label widths and chapter positions are measured once (and on resize), progress bars move with transforms, and styles are only written when they change. There is no `backdrop-filter` anywhere, because blurring a canvas that changes every frame costs the compositor a full extra pass per element; the glass panels use deeper tinted backgrounds instead.
- On phones and portrait tablets, the 3D scene frames itself in the top part of the screen and the copy sits in a card below it. The camera's lens shift is measured from the actual text block, so nothing important hides behind the copy.

## The Blender side

All objects were modelled in Blender 5.2 and exported as meshopt-compressed glTF (`assets/models/*.glb`):

| File | Object |
|------|--------|
| `shuttle.glb` | Weaving shuttle: ebony body, brass ferrules, glowing pirn |
| `spool.glb` | Flanged spool with brass rims and wound thread |
| `loom.glb` | Floor loom with named, animatable parts (`Shaft_0..3`, `Beater`, `Treadle_0..3`, rolls) |
| `snapring.glb` | The analyst's reed: turbine ring of brass blades |
| `rod.glb` | Tapestry rod with finials |
| `logo.glb` | The Aurora Tech mark, three bevelled pieces |

The source file is `blender/aurora_assets.blend`. Each asset sits in its own collection with an empty as its root. Re-export with *File → Export → glTF 2.0*: *Selected objects*, *Apply modifiers*, root at the origin, and *Compression → Meshopt* on. The **Covers** scene in the same file renders the blog covers (EEVEE with bloom) into `design/`.
