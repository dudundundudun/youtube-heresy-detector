---
name: youtube-heresy-detector
description: >-
  Dissect YouTube videos to expose clickbait, AI slop, filler, sales funnels,
  and pseudoscience, then deliver a 1-minute essence with timecodes and
  source-backed fact-checking. Use whenever the user shares a YouTube URL
  (youtube.com, youtu.be, shorts, live) and asks to check, dissect, verify,
  summarize, or filter it, or mentions "детектор ереси", "проверь видео",
  "разбери ролик", "стоит ли смотреть", "много ли воды", "прогрев",
  "кликбейт", "слоп", "антинаука", or asks for a bullshit/fact check on a video.
---

# youtube-heresy-detector

Rapidly audit YouTube videos by stripping away clickbait, filler, and sales funnels, condensing the real message into a 1-minute summary with useful timecodes, and verifying bold factual or scientific claims against primary sources. Combines **DeArrow** de-clickbaiting, **SponsorBlock** crowd signals, **Fabric** claim grading, and **SIFT** lateral reading.

## When to Use

- The user shares a YouTube link and wants to know if it is worth watching before spending 20–120 minutes on it.
- The user asks to check a video for pseudoscience, misinformation, distorted studies, financial/tech hype, or factual errors (`антинаучная ересь`, `фактчек`).
- The user wants a 1-minute essence (`выжимка без воды`) and exact timecodes where the real substance starts.
- The user suspects a video is AI slop, clickbait, or a disguised warm-up/sales funnel (`прогрев`, скрытая продажа курса, БАДов, Telegram-бота, рефералки).

## Steps

### 1. Pull the Video Dossier (Metadata, Links, SponsorBlock, Comments, Transcript)

Gather the video data using the first available method in your environment:

1. **Bundled helper script (preferred when shell + `uv` are available):**
   Run [fetch_youtube.py](./scripts/fetch_youtube.py) against the URL or video ID:
   ```bash
   uv run <skill_dir>/scripts/fetch_youtube.py "<youtube_url>" --output dossier.md
   ```
   This pulls `oEmbed` + `yt-dlp` metadata, all description URLs with funnel/affiliate badges, **SponsorBlock** ad/self-promo/filler segments, **DeArrow** community title hints, pinned/top comments, and a compact `[MM:SS]` transcript (plus `manual` vs `auto-generated` quality flags).
   - *VPN / Bot-Check note:* If YouTube blocks anonymous datacenter/VPN IPs, check whether the runtime has a native YouTube MCP / browser tool, or (only if requested/approved by the user) pass `--cookies <file>` or `--cookies-from-browser firefox`.
2. **Native YouTube MCP / built-in connector:**
   If no shell is available (or the script cannot reach transcripts), call any available YouTube tool in the runtime (e.g., `youtube:get_video_information` or a YouTube transcript MCP) to obtain title, channel, duration, description, and transcript.
3. **Honest Fallback (No Transcript Available):**
   If subtitles are disabled or unreachable across all tools, **state this upfront** instead of guessing what the speaker says. Use only verifiable metadata (title, DeArrow/SponsorBlock data, description links, channel search) and clearly mark that full spoken-claim verification was impossible.

### 2. De-Clickbait, Measure Filler, and Compress to 1-Minute Essence

Strip sensationalism first so the user immediately saves time:

- **Honest Title (DeArrow principle):** Rewrite the title into one plain, neutral sentence stating what the video actually covers, without mystery hooks or emotional hype. (If `DeArrow Community Title` is returned, verify it against the transcript and refine/translate as needed.)
- **Core Essence (3–5 sentences):** State the actual thesis and conclusions directly. If a 30-minute video boils down to one obvious tip, give that tip in plain words.
- **Signal-to-Noise & Jump Timecodes:** Combine transcript structure with SponsorBlock segments to estimate real substance vs. padding (intros, storytelling loops, sponsor reads, self-promo, AI-slop repetition). Give a concrete ratio (e.g., `4 минуты сути на 26 минут видео`) and list **`Куда мотать`** timecodes (`MM:SS–MM:SS`) whenever specific segments are genuinely worth watching.

### 3. Audit Factual and Scientific Claims (Fabric + SIFT + Evidence Hierarchy)

Separate falsifiable claims from personal opinions, humor, or artistic taste. Select **1 to 7** load-bearing claims (with their `[MM:SS]` timestamps) that carry the video's main argument. *(If a video contains zero falsifiable factual claims — e.g., pure fiction or subjective vlog — state that explicitly instead of forcing artificial checks.)*

When deeper distortion patterns or genre-specific traps appear (medicine/biohacking, finance/crypto, AI/tech benchmarks, history/geopolitics), consult [heresy-patterns.md](./references/heresy-patterns.md).

For each selected claim:

- **Verify in parallel:** Run web search / URL fetch calls in parallel (or fan out across research subagents on long podcasts with 5+ claims). If specialized scientific databases are available in your environment (PubMed, Europe PMC, OpenAlex, ClinicalTrials.gov), prefer them for biomedical and scientific claims.
- **Enforce the Evidence Hierarchy:**
  1. Systematic reviews, meta-analyses (Cochrane, peer-reviewed meta-analyses), and official clinical/institutional guidelines or national statistics.
  2. Randomized controlled trials (RCTs) in humans and primary archival/technical benchmarks.
  3. Observational cohorts, animal/*in vitro* studies, and preprints (`arXiv`, `bioRxiv`, `medRxiv`).
  - **Never** mark a scientific or medical claim `Подтверждено` based solely on media articles, pop-science blogs, or Wikipedia rewrites.
- **Trace the original study (SIFT rule):** Check whether an animal/*in vitro* experiment was sold as a human cure, correlation framed as causation, relative risk (`+100%`) used to hide tiny absolute risk (`0.01% -> 0.02%`), sample size was tiny, or the paper was retracted or funded by the supplement/product vendor.
- **Assign one of five grades:**
  - `Подтверждено` — solid consensus or accurate citation of primary data.
  - `Частично / Преувеличено` — real kernel of truth, but overstated or missing key caveats.
  - `Искажено / Вырвано из контекста` — real study, quote, or statistic twisted to mean something else.
  - `Ересь / Ложь` — contradicts strong evidence or is fabricated.
  - `Непроверяемо` — unfalsifiable, too vague, or lacks public data.
- **Attach real clickable links** to every external source cited. Never invent URLs or rely on memory alone.

### 4. Detect Sales Funnels ("Прогревы"), Manipulation, and AI Slop

Inspect **all three layers** — spoken transcript, description links, and pinned/author comments:

- **Warm-up and Sales Funnels (`Прогрев`):** Flag fear-mongering (`врачи скрывают`, `ты теряешь деньги прямо сейчас`), artificial urgency, and funnels leading to Telegram bots, paid courses, coaching, supplements (`iHerb`/БАД promo codes), crypto/broker referrals, or SaaS affiliate links.
- **Rhetorical Tricks & Fallacies:** Cite concrete manipulation tactics with `[MM:SS]` and short quotes (appeal to nature, false dichotomy, survivorship bias, cherry-picked timeframes/benchmarks, anecdote as proof, *authority halo*).
- **AI Slop Signals:** Flag circular paraphrasing designed to stretch watch time past 8 minutes, phantom citations (`учёные из Гарварда доказали` with no real paper), robotic translationese, and severe title/content mismatch.
- **Author Credentials & Viewer Corrections:** Check speaker qualifications/conflicts of interest when authoritative medical, scientific, or financial advice is given. Use top viewer comments as *leads* for timestamped errors, but verify them independently before citing.

### 5. Deliver the Verdict

Respond in the user's language (default to Russian when the user writes in Russian). Keep the tone sharp, evidence-driven, and objective. Match the density and formatting shown in [sample-verdict.md](./examples/sample-verdict.md).

## Output Format

Use this scannable structure:

1. **Вердикт:** One clear label (`Смотреть стоит` / `Хватит выжимки` / `В утиль`) + a punchy one-line explanation.
2. **Честный заголовок:** Neutral DeArrow-style rewrite of what the video is actually about.
3. **Суть за 1 минуту:** 3–5 sentences capturing all real takeaways without fluff.
4. **Вода и кликбейт:** Substance-to-runtime ratio (incorporating SponsorBlock data if available), thumbnail/title honesty, and **`Куда мотать`** (`MM:SS–MM:SS`) if specific moments are worth watching.
5. **Проверка фактов:** Markdown table with columns `Тезис из видео` (prefixed with `[MM:SS]`), `Оценка`, and `Что говорят источники` (with inline clickable primary-source links).
6. **Прогрев, манипуляции и слоп:** Concise bullet list covering sales funnels (in speech, description, or pinned comment), rhetorical tricks, conflicts of interest, and AI-slop markers — or state explicitly if the video is clean.

End with a brief one-line offer to inspect any specific claim, study, or timestamp in detail.

## Gotchas

- **Anti-sycophancy (avoid confirmation bias):** Even if the user asks to "expose heresy", if the video is accurate, nuanced, and honest, say `Смотреть стоит` and praise its rigor. Never invent flaws to please the user.
- **Guard against ASR subtitle hallucinations:** Auto-generated YouTube captions (`ASR`) often mishear drug names, foreign surnames, units (`мг` vs `мкг`), and numbers (`15%` vs `50%`). Cross-check odd phrases against the video description, chapters, and phonetic similarity before accusing the creator of `Ересь / Ложь`.
- **Opinions ≠ false claims:** Fact-check falsifiable statements; label subjective tastes, value judgments, or open forecasts as opinions.
- **Always check description AND pinned comment:** Creators frequently keep the spoken script clean while placing the Telegram funnel, course link, or affiliate code in the description or pinned comment.
- **Long podcasts (60–180+ min):** Focus on structural arcs (opening hook, mid-roll sponsor/funnel at ~20% and ~80%, core claims) rather than chronological minute-by-minute narration. Pass `--max-chars 0` to `fetch_youtube.py` if a truncated middle section contains key claims.
