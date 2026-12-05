# Hallabol Skill Runner (Phase 1)

Runs one news-listing item through a skill using a self-hosted Ollama model and writes an MD article.
No paid or key-based search: research comes from our own news index (RSS -> SQLite).

## Pipeline (code-orchestrated, not a free tool-calling loop)

1. plan_queries: model proposes 3 search queries
2. gather_sources: search own news index (Google News RSS only to fill gaps), fetch full pages
3. extract_facts: model extracts facts from each source only
4. draft_article: SKILL.md + FACTS only -> markdown
5. verify_article: model flags unsupported sentences, code deletes them

Debug files in output/<model>/debug/ show queries, sources, facts and what the verifier removed.

## Setup on the GPU VM

    pip install -r requirements.txt
    ollama pull qwen2.5:14b-instruct-q4_K_M      # ~9 GB, fits a T4

    python news_index.py check-feeds             # see which feeds in feeds.json work, fix or remove dead ones
    python news_index.py ingest                  # fill the index
    python news_index.py search "parliament winter session"

Keep the index fresh with cron (every 30 minutes):

    */30 * * * * cd ~/skill-runner && /usr/bin/python3 news_index.py ingest >> ingest.log 2>&1

## Run the pipeline

    python run_one.py --listing samples/listing.txt --index 1 \
        --models qwen2.5:7b-instruct-q4_K_M,qwen2.5:14b-instruct-q4_K_M

## Known gaps

- feeds.json URLs were written without being able to test them from here. Run check-feeds first.
- Coverage is only what the feeds carry. Add city or topic feeds for hyperlocal NCR stories.
- Search matches words in titles and short summaries only (no semantic search). Page text is fetched after.
- Google News RSS fallback links are redirects and may not fetch; reuse Hallabol's resolver if you have one.
- Verifier only removes exact-match sentences; check the debug file for misses.
