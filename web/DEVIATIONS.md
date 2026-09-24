# Deviations from the "Lumora" template

The visual language (tokens, pills, eyebrow, rows, rounded cards, stats panel, footer watermark, the
four-pill band, header + full-screen menu) comes from Lumora. These are the places we changed it, and why.

## Required by the product rules

1. **Light scheme everywhere.** Lumora's black surfaces (loader, nav overlay, portfolio cards, stats
   panel, footer) are light: white or `#f1f0ee` with dark text and, for cards, a 1px `#e6e5e2` border.
   The only dark element is the primary pill button, so "tap here" stays the one strong cue on a screen.
   *Why:* the user asked for a light colour scheme; bright screens are also easier to read outdoors on
   dim phone displays.
2. **No vw-based root font-size / adaptive grid.** `html { font-size: 100% }` and everything in `rem`.
   *Why:* a vw root size overrides the phone's font-size setting (WCAG 1.4.4 Resize Text). The layout
   was checked at 200% text size at 375px with no sideways scrolling. (The one `vw` left is the size of
   the decorative, `aria-hidden` footer watermark.)
3. **No Lenis smooth scroll, no page loader, no canvas liquid-reveal hero, no remote hero images.**
   The hero is a CSS gradient panel; motion is limited to short colour/transform transitions and the
   spinner, all switched off under `prefers-reduced-motion`.
   *Why:* weight and CPU on low-end Android phones and slow data; a loader delays the first useful paint.
4. **Fonts:** one stack `'Onest','Noto Sans Devanagari',system-ui,sans-serif`; headings line-height
   1.25–1.3 (template .98 clips Devanagari matras), body 1.6. Negative letter-spacing (−0.02em) only on
   `:lang(en)` headings, because tightening Devanagari joins letters awkwardly.
5. **Contrast.** Template greys (`#8d8d8d`, `rgba(17,17,17,.45)`) fail AA, so muted text is `#5c5b58`
   (≥4.5:1 on white and on `#f1f0ee`). Accent used as text or focus ring is `#97501f` (6.4:1).
   Form controls use a `#8a8986` border (≥3:1 non-text contrast) instead of the `#e6e5e2` hairline.
6. **Sizes.** Nothing meaningful below 16px (template uses 12–14px labels). Every button, link-as-button,
   radio/checkbox row (the whole row is the `<label>`), menu row and city option is at least 48px tall.
7. **"Free" badge is green** (`#1d6b3f` on `#e5f1e9`), not accent orange, so free is unmistakable and
   never reads like a warning. Paid prices use the accent tint.
8. **Mobile first at 360–390px**, then centred content with a reading max-width (40rem for forms/text)
   and grids at 40rem/48rem/64rem (roadmap becomes two columns on desktop).

## Other deviations

9. **Four-pill band** ("Answer questions → Get roadmap → Learn → Get job"): the gradient pill uses a
   darkened gradient `#a85a28 → #7a4018` because white text on the template's `#cf8047` is only ~3:1.
   The template's dark pill in the band became `#e3e2df` with dark text, so no non-button looks like the
   primary button. On phones the band stacks vertically with downward arrows.
10. **Header controls** are bordered light buttons with visible text ("English"/"हिन्दी", "मेन्यू"/"Menu")
    rather than icon-only, for first-time web users. The language button is labelled in the *target*
    language and carries `lang` for correct pronunciation.
11. **Menu overlay** is a real modal dialog (focus moved in, Tab trapped, Esc closes, focus returned) with
    the language switch repeated inside; no staggered text animation.
12. **Services-style rows** keep the hover fill, but also work without hover (touch) and show an arrow.
13. **Portfolio cards** became the role cards and course cards: each role card is a radio `<label>` so the
    whole card is one big target; the selected card gets a 2px dark border (not colour alone).
14. **Checked choice rows** show a 2px dark border plus the native radio/checkbox (tinted with
    `accent-color`), so the state is not shown by colour alone.
15. **Stats panel** content is product facts (₹0 first, 2 languages, 5 minutes), not vanity numbers.
16. **Footer watermark** uses `--surface-2` on `--surface` (purely decorative, `aria-hidden`).
17. **Light pills on light panels** get a white fill and a visible border, otherwise they vanish.
18. **Plain-language copy** replaces the template's marketing tone; terms like OTP and guest mode are
    explained where they appear.

## Assumptions in the product flow (not visual, recorded here for review)

- The degree-subject question is asked only for **Graduate** and **Postgraduate**. Engineering already
  implies the subject; Class 12 / ITI / Diploma have no degree subject. "Teaching qualifications" is asked
  only when that subject is Education.
- The **trade / branch** question is asked only for **ITI** (list of ITI trades) and **Diploma** (list of
  branches), straight after the qualification. It has "Something else", no free-text box: a typed trade could
  not be matched to jobs anyway. Only a few options carry a second line (e.g. COPA spelled out); the rest are
  short enough to read at a glance.
- Minimum age 14, maximum 80 for the year of birth; under 18 = parent consent (year-only, see README).
- Content in mock fixtures (role names, course titles, reasons) is bilingual `{hi, en}` data rather than
  locale-file strings, because in production it comes from the back end.
