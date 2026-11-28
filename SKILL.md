---
name: youtube-heresy-detector
description: Dissect YouTube videos to expose clickbait, AI slop, filler, sales funnels, and pseudoscience, then deliver a 1-minute essence and source-backed fact-check. Use whenever the user shares a YouTube URL and asks to check, dissect, verify, summarize, or filter it, or mentions "детектор ереси", "проверь видео", "разбери ролик", "стоит ли смотреть", "много ли воды", "прогрев", "кликбейт", "слоп", "антинаука", or asks for a bullshit/fact check on a YouTube video.
allowed-tools: youtube google
---

# youtube-heresy-detector

Rapidly audit YouTube videos by stripping away clickbait, filler, and sales funnels, condensing the real message into a 1-minute summary, and verifying bold factual or scientific claims against primary sources. Combines DeArrow-style de-clickbaiting, Fabric claim grading, and SIFT lateral reading.

## When to Use

- The user shares a YouTube link and wants to know if it is worth watching before spending 20-60 minutes on it.
- The user asks to check a video for pseudoscience, misinformation, distorted studies, or factual errors ("антинаучная ересь", "фактчек").
- The user wants a 1-minute essence ("выжимка без воды") of a long video.
- The user suspects a video is AI slop, clickbait, or a disguised warm-up/sales funnel ("прогрев", скрытая продажа курса, БАДов, канала).

## Steps

### 1. Pull Video Metadata and Transcript

Call `youtube:get_video_information` on the provided video URL or ID to get the title, channel name, duration, description (check links, affiliate codes, courses, and sponsors here), and full transcript.

If the transcript is unavailable or disabled, say so upfront instead of guessing what the video says. Use the title, description, and a targeted web search about the video or channel only for what is verifiable, and clearly mark that full transcript analysis was impossible.

### 2. De-Clickbait and Compress to 1-Minute Essence

Strip sensationalism before judging anything else so the user immediately saves time.

- **Honest Title (DeArrow principle):** Rewrite the video title into one plain, neutral sentence stating what the video actually covers, without mystery hooks or hype.
- **Core Essence (3-5 sentences):** Summarize the actual main thesis and conclusions in plain language. If a 30-minute video boils down to one obvious tip, state that tip directly.
- **Signal-to-Noise / Water Estimate:** Estimate roughly how much of the runtime is actual substance versus padding (repetitive intros, dramatic storytelling, recycled AI-slop phrasing, sponsor reads, engagement bait). Give a concrete ratio (e.g., "2 минуты сути на 28 минут видео").

### 3. Audit Factual and Scientific Claims (Fabric + SIFT Method)

Separate verifiable factual claims from personal opinions or entertainment. Select the 3 to 7 boldest or most load-bearing claims in the video (especially medical, scientific, historical, financial, or statistical claims).

For each selected claim:

- **Search laterally with `google:search`** (and `google:browse` when snippets omit methodology or numbers) to locate primary sources: peer-reviewed papers, systematic reviews, official statistics, or authoritative institutional guidance.
- **Trace the original study (SIFT rule):** When a video says "scientists proved X", check what the actual study tested. Watch for classic distortions: mouse/in-vitro studies presented as human cures, small observational correlations framed as causation, cherry-picked outliers, outdated or retracted papers, and misquoted percentages.
- **Assign a clear grade:**
  - `Подтверждено` (solid consensus or accurate citation)
  - `Частично / Преувеличено` (real kernel, but overstated or missing key caveats)
  - `Искажено / Вырвано из контекста` (real study or fact twisted to mean something else)
  - `Ересь / Ложь` (contradicts strong evidence or fabricated)
  - `Непроверяемо` (vague claim or no public data available)
- **Attach real clickable links** to every external source used for verification. Never fabricate citations or rely on memory alone when a claim can be checked.

### 4. Detect Manipulation, AI Slop, and Sales Funnels

Inspect both the transcript and the video description for hidden incentives and low-effort production patterns:

- **Warm-up and Sales Funnel ("Прогрев"):** Flag fear-mongering ("врачи/учёные скрывают", "ты теряешь деньги прямо сейчас"), artificial urgency, emotional priming leading into a paid course, supplement, coaching, crypto/trading group, or Telegram funnel, and undisclosed native ads.
- **Logical Fallacies and Rhetoric:** Note concrete manipulation tactics with short verbatim quotes from the transcript (e.g., appeal to nature, false dichotomy, strawman, cherry-picking, anecdotal evidence sold as proof, authority halo).
- **AI Slop Signals:** Flag telltale signs of automated slop production: generic stock-style narration, circular repetition padding watch time, fabricated or suspiciously generic "expert" quotes, and mismatched sensational titles.
- **Channel / Author Context:** If the author makes authoritative scientific, medical, or financial claims, run a quick search on who they are and whether they have relevant credentials or a known conflict of interest.

### 5. Deliver the Verdict

Present the analysis in the user's language (default to Russian if the user writes in Russian) using the compact structure below. Keep tone sharp, objective, and grounded in evidence rather than snarky for its own sake.

## Output Format

Use this scannable structure:

1. **Вердикт:** One clear label (`Смотреть стоит` / `Хватит выжимки` / `В утиль`) plus a one-line explanation.
2. **Честный заголовок:** Neutral DeArrow-style rewrite of what the video is actually about.
3. **Суть за 1 минуту:** 3-5 sentences capturing all real takeaways.
4. **Вода и кликбейт:** Runtime vs real substance ratio, plus whether the title/thumbnail match the content.
5. **Проверка фактов:** Compact Markdown table with columns `Тезис из видео`, `Оценка`, and `Что говорят источники` (with inline clickable source links).
6. **Прогрев, манипуляции и слоп:** Concise bullet list of detected sales funnels, rhetorical tricks, conflicts of interest, or AI-slop markers (or state explicitly if the video is clean).

End with a brief offer for a deeper check on any specific claim or study if needed.

## Gotchas

- **Avoid confirmation bias (anti-sycophancy):** The user may suspect a video is trash, but if a video is actually accurate and well-sourced, say so clearly. Do not invent flaws to please the user.
- **Do not confuse opinions with false claims:** Fact-check only falsifiable claims. Label subjective opinions, tastes, or forecasts as opinions rather than falsehoods.
- **Always check the description:** Sales funnels, affiliate links, and paid courses often hide in the video description even when the script sounds neutral.
- **Do not over-verify trivial facts:** Spend search calls on the 3-7 claims that actually matter to the video's thesis, not on obvious background trivia.
- **Handle long transcripts cleanly:** Focus on claim extraction and structural arcs (hook, filler loops, pitch moment, climax) rather than summarizing chronologically minute by minute.
