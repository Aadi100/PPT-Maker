# Radixyn Slides

An AI presentation maker for Radixyn. Type a topic or upload a PDF, Word, PowerPoint or text file, check the
outline, and get a real, editable PowerPoint (.pptx) with speaker notes and a matching PDF. English, Urdu
(Nastaliq, right to left) and Roman Urdu.

## Why it is different from Gamma and similar tools
- **Native PowerPoint, not a picture of a web page.** Every slide is real text boxes, real bullets, native
  tables and native charts (they open in Excel), and speaker notes. Reviewers' main complaint about Gamma is
  that its PPTX export shifts layouts and swaps fonts; this tool builds the .pptx directly on a 16:9 grid.
- **Text that fits.** Font sizes are measured with real font metrics for every box, and PowerPoint's shrink-on-
  overflow is switched on for later edits.
- **Urdu done properly.** Right-to-left paragraphs, mirrored layouts, Urdu Typesetting font in PowerPoint
  (ships with Windows and Office) and Noto Nastaliq Urdu for the server's PDFs. English words inside an
  Urdu deck stay left-to-right, so "25 yrs" never turns into "yrs 25".
- **The whole web page in Urdu too.** One tap on "اردو" in the top bar switches every menu, button and
  message to Urdu, right to left; "English" switches back. New decks then default to Urdu. The choice is
  remembered in the browser, and the public share page follows it.
- **Honest numbers.** The AI is told not to invent statistics; charts without a source get the caption
  "Illustrative figures: check them before presenting".
- **29 art templates.** Orbit, Blush, Eclipse, Constellation, Starlight, Aurora, Seaglass, Neon Night, Afterglow,
  Evergreen, Skyline, Ember, Frame, Confetti, Mesh, Dune, Lagoon, Meadow, Halo, Bloom, Pixel, Press, Frost, Prism,
  Vector, Sprint, Launchpad, Synth and Gallery: artwork drawn in each template's colours (glass spheres with orbit
  rings, neon light trails, holographic ribbons, line networks, photos cut on a slant, framed titles, scattered
  shapes, colour meshes, layered paper waves, rings, halftone dots, frosted glass cards, slanted colour bands and
  glowing tech grids) on the cover and section slides, and a small piece of it on every slide (`app/art.py`).
  Each one also has its own agenda (the title turned on its side on a colour panel) and photo slides (the photo
  cut into a circle or rounded frame with a colour offset behind it).
- **16 signature themes with designed covers.** Harbor, Ledger, Crossline, Glasswater, Bauhaus, Signal,
  Postcard, Fieldnote, Grove, Noir & Gold, Whitepaper, Launch, Studio, Playground, Clinic and Sabz. Each one has
  its own cover design (photo split, full-bleed photo with a dark wash, a card over the photo, an editorial
  layout with ruled label lines, or geometric Bauhaus tile art), its own display type (condensed or heavy
  capitals, or an elegant serif), small mono label lines at the top and bottom, and matching section slides.
  Words are never split across lines. Auto picks one of these for the topic first.
- **Over 1,000 ready themes, and 172,800 ways to build your own.** 60 original colour palettes in light and
  dark, 12 Office font pairings, 10 slide styles (side bar, top band, corner, frame, underline, soft shapes,
  dots, edge panel, stripes, minimal), solid, gradient or glow backgrounds and 4 card styles. Every theme is
  checked for readable contrast. The gallery has search, colour and light/dark filters, "Describe it" (type
  "dark green and gold, elegant" or "sabz aur sunehra"), "Build your own" (pick colours, or take them from your
  logo) and saved favourites. A theme key describes the whole theme, so nothing extra is stored.
- **A theme that fits the topic.** "Auto" (the default on the create page) picks a gallery theme from the
  topic, audience and tone, at no AI cost: a bakery gets warm colours, a lesson a classroom look, a bank pitch
  calm blues. The same topic always gets the same theme; it can be changed any time in the editor.
- **Slides that don't all look alike.** Common layouts have more than one look: points as a list beside an
  icon, as numbered cards, or beside a colour panel; card grids or an icon list; number cards or a colour band;
  steps as circles or arrows; timelines in a row or alternating above and below; comparisons as two cards or
  two columns with a "vs" badge; a left-aligned or centered cover. When a layout repeats, the next slide gets the next look automatically, and
  "Change look" in the editor cycles through them.
- **Pictures and video clips added for you, licensed only.** Photos come from every free library that is set
  up: Openverse and Wikimedia Commons (no key, CC0, public domain and CC BY only), plus Pexels, Unsplash and
  Pixabay with free keys. If one library fails, the next one is tried. Short stock clips from Pexels or Pixabay
  go on up to 2 picture slides (1 on the free plan) as real PowerPoint videos with a poster frame. CC BY photos
  get a caption; every photo and clip is credited in the notes and on a credits slide. Icons are Lucide (ISC
  license, bundled).
- **Cheap to run.** About 3 AI calls per deck. With DeepSeek's deepseek-flash that is roughly $0.005 per deck
  ($0.01 in DeepSeek's busy hours). Long documents are shrunk on the server first (key sentences, numbers kept).

## Web app
- Design system: a print-studio look of warm paper, black ink and one vermilion mark; Instrument Serif headlines,
  IBM Plex Sans and Plex Mono (all bundled, SIL Open Font License); hairline rules instead of shadows. Earlier: a 4 px spacing grid, shared tokens for colour, radius and shadow, light and dark
  modes, Lucide icons, keyboard focus rings, and layouts for desktop, tablet and phone.
- The editor shows the real slides (drawn from the .pptx by LibreOffice), so what you see is what you download.
  Edits save a moment after you stop typing; Undo and Redo cover every change, AI rewrites included.
- Present mode plays the deck full screen in the browser.
- Share links: anyone with the link can view the slides in a browser (no account), with speaker notes and full-
  screen presenting. The owner can allow downloading the PowerPoint, see how often it was opened, and turn the
  link off. Shared pages carry a "Made with Radixyn Slides, try it free" line that brings new users.
- `scripts/ui_check.mjs` clicks through the whole app in a headless browser and saves screenshots.

## Editor features
- Outline step: change titles and layouts, reorder, add or remove slides before the AI writes them.
- Edit any slide by hand, change its layout, reorder, duplicate or delete slides, and edit speaker notes.
- Ask the AI to change one slide ("make it shorter", "turn it into steps", "translate to Urdu").
- Add a new slide with AI anywhere in the deck.
- Start from a template: startup pitch, business plan, class lesson, project report, marketing plan or
  thesis. Each is a proven slide order; the AI keeps it and writes the content for your topic.
- Paste a table straight from Excel or Google Sheets into a chart or table slide. A first row of names
  makes a chart with several series.
- Present full screen, or open the presenter view (the notebook button next to Present, or press P):
  your speaker notes in large text, a timer you can pause, the clock and the next slide. "Open audience
  window" puts the slides alone in a second window for the projector; both stay in step. B blacks out
  the screen.
- Version history: a copy is kept when a deck is made, every 10 minutes while editing, and before an AI
  or picture change. "History" in the editor brings back any of the last 30; what you had is kept too.
- Make a copy of the deck in another language (English, Urdu, Roman Urdu). Layouts, pictures and chart
  numbers are kept exactly; only the words change.
- Deck check: flags slides with too much text, small text, empty space, repeated titles or no notes.
- Search free photos or upload your own for any slide; exact preview of the real slide.

## What is in the box
| Part | Where |
|---|---|
| Web app (create, outline editor, slide editor, my decks, pricing) | `web/` |
| API server (FastAPI) | `app/main.py` |
| Outline then slides pipeline | `app/generator.py`, `app/prompts.py` |
| AI providers: DeepSeek, offline mock | `app/llm.py`, `app/mockwriter.py` |
| Layout clean-up (counts, splitting long slides, variety) | `app/designer.py` |
| PowerPoint renderer, 16 layouts, signature themes | `app/render_pptx.py`, `app/themes.py` |
| Text fitting | `app/textfit.py` |
| PDF and preview images (LibreOffice, poppler) | `app/export.py` |
| Photos and icons | `app/images.py`, `app/icons.py` |
| Shared Radixyn account (same code as the summarizer): login, API keys, plans, usage, Paddle and Gumroad | `app/shared/` |
| Slide maker's side: guests, per-deck limits, brand kit | `app/accounts.py`, `app/billing.py` |
| Deck check (quality report) | `app/quality.py` |
| Tests (37) | `tests/` |

Layouts (19): cover, agenda, section, bullets, bullets with picture, full picture, two columns, comparison,
icon cards, big numbers, steps, timeline, quote, big statement, team, pricing, table, chart (column, bar, line,
pie, doughnut), closing.

Themes: the 16 signature themes above, over 1,000 gallery themes and your own. Older theme keys (radixyn, midnight,
sunrise and others) still open. Pro users can set
their own colours and logo (brand kit). The logo is trimmed and goes on the cover and in the
corner of every slide; a dark logo gets a light backing on dark slides and photos.

## Plans (one Radixyn account and plan for every tool; slide limits in `app/shared/plans.py`)
| | Free | Pro ($5/month) | Max ($12/month) |
|---|---|---|---|
| Decks a month | 5 | 60 | 300 |
| Slides per deck | 10 | 30 | 40 |
| Upload size / pages | 5 MB / 15 | 25 MB / 150 | 50 MB / 400 |
| "Made with Radixyn Slides" line | yes | no | no |
| Brand colours and logo | no | yes | yes |
| API | no | yes | yes |

Plan names and prices match the summarizer, because one payment unlocks all Radixyn tools; each tool keeps
its own limits and meters its own usage. Visitors can try the slide maker without an account (3 decks a day
per internet address); signing up or logging in keeps those decks.

## API
Interactive docs at `/api/docs`. Pro and Max users create keys on the Pricing page. A key works in every
Radixyn tool. `X-API-Key: rdx_...` is also accepted.

```bash
curl -s -X POST https://slides.radixyn.com/api/v1/generate \
  -H "Authorization: Bearer rdx_..." -H "Content-Type: application/json" \
  -d '{"topic": "Solar power for small shops", "slides": 10, "language": "ur", "theme": "sabz"}'
# -> {"job_id": "...", "deck_id": "..."}
curl -s https://slides.radixyn.com/api/v1/jobs/JOB_ID -H "Authorization: Bearer rdx_..."
# when "status" is "done": download pptx_url and pdf_url with the same header
```

## Run the tests
```bash
pip install -r requirements.txt pytest
python -m pytest -q
```
The tests use the offline mock writer and fake photos; they need no keys and no internet.
