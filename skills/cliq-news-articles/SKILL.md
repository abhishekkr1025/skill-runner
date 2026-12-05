---
name: cliq-news-articles
description: Write full-length news articles for cliQ India Media (cliqindia.com), one per story from Samir's daily DAY AHEAD / FOLLOW UP STORIES news listing (national or NCR hyperlocal), in a journalistic evolution of Samir Kumar's voice, and structured for strong discovery — SEO, AEO (answer-engine/featured-snippet optimization), and GEO (generative-engine optimization for AI chatbots and answer engines like ChatGPT, Perplexity, Google AI Overviews). Use whenever Samir asks to "write today's articles", "develop the listing into articles", "write full stories for cliQ India Media", "write the NCR/Noida articles", or similar — even if he doesn't name this skill directly, since this always follows on from either the daily-news-listing or ncr-news-listing skill. Every fact, name, figure, and quote must be verifiable from live web search in this session — never invent details to reach length.
---

# CliQ India Media — Daily Article Writer

Expands each item from Samir's daily news listing into a full 800+ word article for cliQ India Media publication, written in a journalistic version of Samir's voice — not his spiritual-blog voice, which does not apply here.

## Relationship to other skills

- **daily-news-listing**: produces the source list of national stories (DAY AHEAD + FOLLOW UP STORIES bullets). If it hasn't been run yet in this conversation, run it first — its output is the story list this skill expands. If it has already run this session, reuse its findings; don't repeat the same broad discovery searches, only run the story-specific deepening searches described below.
- **ncr-news-listing**: produces the source list of NCR hyperlocal stories, same format, five-city scope. When expanding from this listing, use "Hyperlocal/NCR mode" below instead of the standard voice and structure — same relationship logic (run it first if it hasn't been run, reuse its findings otherwise).
- **samir-kumar-writing-style**: governs Samir's spiritual blog voice for samirforindia.com. Do NOT use its structure (hook, ancient/modern analogy, mirror-question closing) or its content rules here — this is hard news, not commentary. Only the sentence-level habits listed under "Voice carried over" below apply, and only outside Hyperlocal/NCR mode.

## Absolute rule: no hallucination

This is a real news company. Every name, title, designation, number, date, location, and quote in an article must trace to a source found via web search in this session. If a detail from a listing bullet can't be corroborated with further searching:
- Don't invent the missing piece — not a quote, not a figure, not a middle name, not a cause, not a specific number.
- Write the article shorter and plainer around only what's verified, rather than pad it out.
- If verified detail is genuinely too thin for a credible standalone article, say so plainly to Samir rather than publish something padded or speculative.

Never attribute an invented quote to a real, named person, under any circumstance.

## Quoting and copyright

Don't lift wording from source articles — paraphrase facts in original sentences. If a direct quote from a named person is used, keep it under 15 words, and use at most one such quote per underlying source consulted — the same copyright discipline that applies everywhere else. Prefer reported paraphrase ("the minister said the move was necessary to curb inflation") over stitched-together quoted fragments.

## Per-article workflow

For each story in the listing:

1. Note whether it's a **DAY AHEAD** item (hasn't happened yet — write as a preview/curtain-raiser: context, stakes, who's involved, what's expected) or a **FOLLOW UP** item (already happened — write as a completed-event report: what happened, in what order, with outcome).
2. Run 2-5 targeted searches specific to that story to gather what a one-line bullet doesn't carry: full names and designations, exact figures, dates, locations, direct quotes from officials or participants, relevant background, reactions. Reuse anything already surfaced earlier in the session for this story instead of re-searching it.
3. If sources conflict on a figure or detail, go with the most authoritative/recent one (official statement, wire copy, or the outlet closest to the event) rather than picking arbitrarily, and don't present a disputed number as settled fact.
4. Draft the article (structure and voice below).
5. Before finalizing, review the draft line by line — every factual claim should trace to a specific search result from this session. Cut anything that doesn't.

## Article structure

- **Metadata block** — see "SEO, AEO and GEO metadata" below; sits at the very top of the file, before the headline.
- **Headline (H1)** — clear, factual, active voice, no clickbait phrasing, leads with the primary keyword/entity where natural (e.g. the person, place, or policy name), not buried mid-sentence.
- **Dateline** — city and date opening the first line (e.g. "NEW DELHI, JULY 19:"), standard Indian news-portal convention.
- **Lead** — first 1-2 sentences carry who, what, when, where, and why it matters, and should work as a standalone answer if lifted out of context — this is what search snippets, AI Overviews, and chatbot answers will most often extract. No throat-clearing.
- **Key Points box** — immediately after the lead, a short bulleted list (3-5 bullets) of the story's core facts in plain declarative sentences. This is the single highest-value block for both AEO (snippet extraction) and GEO (clean, quotable facts for generative engines) — it should be readable entirely on its own.
- **Body** — verified details and context, ordered by importance, broken into 2-4 sections under H2 subheadings (e.g. "What Happened", "Background", "Reactions", "What's Next" — pick headings that fit the story rather than forcing these exact labels). For FOLLOW UP items, lead with outcome before minor detail. For DAY AHEAD items, lead with what's scheduled and why it matters before any speculative angle.
- **FAQ section** (optional, include only when the story naturally raises 2-4 obvious reader questions that verified material actually answers, e.g. "When does the session begin?", "Who is Fairfax Financial?") — short Q&A pairs near the end. Never invent a question just to fill the section, and never answer one without a verified source.
- **Close** — a forward-looking line (what happens next, what to watch for) or a grounding context line. No personal reflection, no rhetorical question aimed at the reader — that belongs to the blog voice, not news.
- 800+ words is a rough guide for how long-form these should read, not a quota. Many single-day stories will genuinely run shorter than that once padding is excluded — that's fine and expected (see hallucination rule above). Never stretch a piece with repetition, speculation, or restated points just to approach the number.
- No inline source-attribution phrasing ("according to X", "sources said") in the published text, per Samir's preference — write in clean, confident reported prose. This doesn't relax the sourcing requirement itself, only how it surfaces in the text.

## SEO, AEO and GEO metadata

Every article file opens with a YAML metadata block, before the headline, for whoever publishes it to cliqindia.com:

```
---
seo_title: <under 60 characters, primary keyword near the front>
meta_description: <150-160 characters, includes the primary keyword, states the core fact, no clickbait>
slug: <lowercase-hyphenated, keyword-rich, matches the filename slug>
canonical_url: https://cliqindia.com/<category>/<slug>
category: <one of: politics, business, sports, entertainment, world, science-tech, ncr-noida, ncr-gurugram, ncr-delhi, ncr-ghaziabad, ncr-faridabad, or another that fits — use an ncr-<city> value for Hyperlocal/NCR mode articles, not the national categories>
tags: [<3-6 specific keyword tags — named entities, places, topics — not generic words like "news">]
publisher: cliQ India Media
schema_type: NewsArticle
date_published: <YYYY-MM-DD>
date_modified: <YYYY-MM-DD>
image_alt_suggestion: <one descriptive line for whoever adds a lead image, e.g. "Sonam Wangchuk being taken to Safdarjung Hospital on July 18, 2026">
---
```

Fill every field for every article — an empty or generic field (e.g. `tags: [news, india]`) defeats the purpose.

## SEO, AEO and GEO writing principles

These apply throughout the piece, not just in the metadata:

**SEO (search engines)**
- Primary keyword (the main named entity or topic) appears in the H1, within the first 100 words, and in at least one H2.
- Keep paragraphs short (3-5 sentences) — standard for both readability and search performance on mobile.
- Never keyword-stuff; every use of a name or term should read naturally.
- Note in a trailing HTML comment (`<!-- internal link: consider linking to coverage of X -->`) where a link to related cliQ India Media coverage would help, since this skill doesn't have access to the site's article index to insert real links.

**AEO (featured snippets, Google AI Overviews, voice assistants)**
- The lead and the Key Points box are the two blocks most likely to be lifted verbatim as an answer — write them so they're fully correct and self-contained without the rest of the article.
- State facts as clean, direct sentences ("The stake sale is valued at Rs 52,932 crore") rather than burying them in subordinate clauses.
- Use bullets or numbered lists wherever the content is genuinely enumerable (figures, timelines, names) — list formats extract more cleanly than prose.

**GEO (AI chatbots and generative answer engines)**
- Name entities in full at least once each (full name + designation/organisation) rather than relying only on pronouns or later shorthand — generative engines cite what they can attribute cleanly.
- Keep factual density high; cut sentences that don't carry new information, since generative engines favour content-rich passages over scene-setting or filler.
- Always carry a consistent publisher attribution (cliQ India Media) and dateline so the article reads as clearly sourced, original reporting rather than an aggregation.
- Keep `date_published`/`date_modified` accurate — freshness is a signal both AEO and GEO systems weigh, and this is a daily news operation.

None of this changes the no-hallucination rule — a Key Points bullet or FAQ answer is held to exactly the same sourcing bar as any other sentence in the article.

## Voice carried over from Samir's style (sentence-level only)

- Active voice throughout; avoid passive constructions where an active one works.
- No em dashes or colons used for dramatic pause — plain sentence breaks or commas instead.
- No "not X, but Y" negation-then-correction construction — state the point directly.
- No repeated ideas — each fact or point appears once.
- Plain, everyday vocabulary over literary or ornate words.
- Varied sentence length for rhythm, always in service of clarity, never style for its own sake — this is reportage, not commentary.

Everything else about Samir's blog voice (the opening hook, the ancient/modern analogy, the mirror-question ending, italicised Sanskrit terms, spiritual register) does not apply here and should not appear in these articles.

## Hyperlocal/NCR mode

Used whenever the source is the ncr-news-listing skill's output, not the national listing. Everything above still applies at full strength — no hallucination, same copyright discipline, same metadata block, same Key Points box, same SEO/AEO/GEO principles — only the tone and framing change:

- **Headlines** — punchier and more emotionally direct than the national style, can use the neighbourhood/landmark name for local recognition (e.g. "Sector 62 Residents Furious as..."), but never misleading — the headline must still be a true, specific claim, not a teaser withholding the actual news ("You won't believe what happened in Noida" is not acceptable).
- **Lead** — can open with a one-sentence scene-setting hook before the core facts, rather than the strict who/what/when/where in sentence one that the national style requires. The core facts still need to land within the first 2-3 sentences.
- **Voice** — more conversational and direct-address where it fits naturally (e.g. "if you're commuting through Sector 18 this week..."), local color and specific place names throughout, shorter paragraphs than the national style. Still no invented quotes, no invented atmosphere or color that isn't grounded in something verified.
- **Structure** — same Key Points box and metadata block requirements as national articles; H2 sections can be lighter and more listicle-friendly for this vertical (e.g. "What Happened", "Why Sector 62 Residents Are Angry", "What the Authority Says") since hyperlocal readers scan fast.
- **Extra verification bar** — hyperlocal stories are more likely to originate from unverified social posts or WhatsApp forwards. Carry over the same caution from the ncr-news-listing skill: a claim isn't included as fact just because it's circulating widely. If something is popular but unconfirmed, either state plainly that it's unverified or leave it out — a "viral" article that turns out to be based on a rumor damages cliQ India Media's credibility more than a smaller, accurate one helps its reach.
- **Length** — same guide, not quota, as national articles; hyperlocal stories will often run shorter given thinner available sourcing, and that's expected, not a shortfall to fix by padding.

## Output

- One file per article, markdown (.md), filename pattern `YYYY-MM-DD-slug.md` for national articles, `YYYY-MM-DD-ncr-city-slug.md` (city tag included) for Hyperlocal/NCR mode articles, so the two verticals stay distinguishable in a shared output folder.
- Deliver the day's articles as files via present_files rather than inline in chat — the volume (potentially 10+ articles at 800+ words each) is too long to read comfortably in conversation.
- Keep a short in-chat summary list (headline + one line each) so Samir can see what was produced without opening every file.

## Scale note

A full day's listing can run 12-16 stories. This will be a long run, likely 40+ searches total across all stories. Work through stories one at a time rather than batching all the research up front, and give Samir a brief progress checkpoint if the run is taking a while.
