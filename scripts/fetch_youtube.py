#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "yt-dlp>=2025.1.1",
#   "youtube-transcript-api>=1.0.0",
# ]
# ///
"""Fetch YouTube video dossier for youtube-heresy-detector.

Pulls video metadata (with YouTube oEmbed resilience on VPN/cloud IPs),
description links (with funnel/affiliate flags), SponsorBlock crowd-sourced
ad/filler segments, DeArrow neutral title hints, pinned + top viewer comments,
and a compact timestamped transcript.

Usage:
    uv run scripts/fetch_youtube.py <youtube_url_or_id>
    uv run scripts/fetch_youtube.py <youtube_url_or_id> --cookies-from-browser firefox
    uv run scripts/fetch_youtube.py <youtube_url_or_id> --cookies cookies.txt
    uv run scripts/fetch_youtube.py <youtube_url_or_id> --json --output dossier.json
"""

from __future__ import annotations

import argparse
import http.cookiejar
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

FUNNEL_PATTERNS = re.compile(
    r"(t\.me/|telegram\.me/|boosty\.to/|patreon\.com/|gumroad\.com/|getcourse|"
    r"taplink|linktr\.ee|bit\.ly/|clck\.ru/|tinyurl\.com/|vk\.cc/|amzn\.to/|"
    r"iherb\.com|utm_source=|utm_campaign=|ref=|aff=|promo|discount|bot\?start=)",
    re.IGNORECASE,
)

URL_REGEX = re.compile(r"https?://[^\s<>()\"'\]]+")

SPONSORBLOCK_CATEGORIES = [
    "sponsor",
    "selfpromo",
    "interaction",
    "intro",
    "outro",
    "preview",
    "filler",
]

CATEGORY_LABELS_RU = {
    "sponsor": "Рекламная интеграция (sponsor)",
    "selfpromo": "Самореклама / прогрев (selfpromo)",
    "interaction": "Призыв к подписке/лайку (interaction)",
    "intro": "Заставка (intro)",
    "outro": "Конечная заставка (outro)",
    "preview": "Анонс / нарезка в начале (preview)",
    "filler": "Вода / отступление (filler)",
}


class _SilentLogger:
    def debug(self, msg: str) -> None:
        pass

    def warning(self, msg: str) -> None:
        pass

    def error(self, msg: str) -> None:
        pass


def configure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")


def extract_video_id(url_or_id: str) -> str:
    candidate = url_or_id.strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", candidate):
        return candidate

    parsed = urllib.parse.urlparse(candidate)
    host = parsed.netloc.lower()
    path = parsed.path

    if "youtu.be" in host:
        vid = path.lstrip("/").split("/")[0]
        if re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
            return vid

    if "youtube.com" in host or "youtube-nocookie.com" in host:
        qs = urllib.parse.parse_qs(parsed.query)
        if "v" in qs and qs["v"]:
            vid = qs["v"][0]
            if re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
                return vid
        for prefix in ("/shorts/", "/live/", "/embed/", "/v/"):
            if path.startswith(prefix):
                vid = path[len(prefix) :].split("/")[0]
                if re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
                    return vid

    match = re.search(r"(?:v=|youtu\.be/|shorts/|live/)([A-Za-z0-9_-]{11})", candidate)
    if match:
        return match.group(1)

    raise ValueError(f"Could not extract an 11-character YouTube video ID from: {url_or_id}")


def format_ts(seconds: float | int | None) -> str:
    if seconds is None or seconds < 0:
        return "00:00"
    total = int(round(seconds))
    hrs, rem = divmod(total, 3600)
    mins, secs = divmod(rem, 60)
    if hrs > 0:
        return f"{hrs:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def extract_links(text: str) -> list[dict[str, Any]]:
    if not text:
        return []
    seen: set[str] = set()
    results: list[dict[str, Any]] = []
    for raw_url in URL_REGEX.findall(text):
        cleaned = raw_url.rstrip(".,;:!?…)")
        if cleaned in seen:
            continue
        seen.add(cleaned)
        results.append(
            {
                "url": cleaned,
                "funnel_signal": bool(FUNNEL_PATTERNS.search(cleaned)),
            }
        )
    return results


def fetch_json_url(url: str, timeout: float = 5.0) -> Any | None:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "youtube-heresy-detector/2.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                return json.loads(resp.read().decode("utf-8", errors="replace"))
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, ValueError):
        return None
    return None


def fetch_oembed(video_id: str) -> dict[str, Any]:
    watch_url = urllib.parse.quote(f"https://www.youtube.com/watch?v={video_id}", safe="")
    url = f"https://www.youtube.com/oembed?url={watch_url}&format=json"
    data = fetch_json_url(url, timeout=5.0)
    return data if isinstance(data, dict) else {}


def fetch_sponsorblock(video_id: str, duration: int | None) -> dict[str, Any]:
    cats = urllib.parse.quote(json.dumps(SPONSORBLOCK_CATEGORIES))
    url = f"https://sponsor.ajay.app/api/skipSegments?videoID={video_id}&categories={cats}"
    raw = fetch_json_url(url)
    if not isinstance(raw, list) or not raw:
        return {"segments": [], "total_skipped_sec": 0.0, "skipped_pct": None}

    segments: list[dict[str, Any]] = []
    intervals: list[tuple[float, float]] = []
    for item in raw:
        seg = item.get("segment")
        cat = item.get("category", "unknown")
        if isinstance(seg, list) and len(seg) == 2:
            start, end = float(seg[0]), float(seg[1])
            if end > start:
                segments.append(
                    {
                        "category": cat,
                        "label": CATEGORY_LABELS_RU.get(cat, cat),
                        "start": round(start, 1),
                        "end": round(end, 1),
                        "range": f"{format_ts(start)}–{format_ts(end)}",
                        "duration_sec": round(end - start, 1),
                    }
                )
                intervals.append((start, end))

    intervals.sort()
    merged: list[tuple[float, float]] = []
    for start, end in intervals:
        if not merged or start > merged[-1][1]:
            merged.append((start, end))
        else:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))

    total_skipped = round(sum(e - s for s, e in merged), 1)
    pct = round((total_skipped / duration) * 100, 1) if duration and duration > 0 else None
    return {
        "segments": segments,
        "total_skipped_sec": total_skipped,
        "skipped_pct": pct,
    }


def fetch_dearrow_title(video_id: str) -> str | None:
    url = f"https://sponsor.ajay.app/api/branding?videoID={video_id}"
    data = fetch_json_url(url)
    if not isinstance(data, dict):
        return None
    titles = data.get("titles")
    if isinstance(titles, list) and titles:
        for entry in titles:
            if isinstance(entry, dict) and entry.get("title") and (
                entry.get("votes", 0) >= 0 or entry.get("locked")
            ):
                return str(entry["title"]).strip()
    return None


def fetch_ytdlp_metadata(
    video_id: str,
    include_comments: bool = True,
    cookies_from_browser: str | None = None,
    cookies_file: Path | None = None,
) -> dict[str, Any]:
    import yt_dlp  # type: ignore

    url = f"https://www.youtube.com/watch?v={video_id}"
    opts: dict[str, Any] = {
        "skip_download": True,
        "quiet": True,
        "no_warnings": True,
        "logger": _SilentLogger(),
        "extract_flat": False,
        "getcomments": include_comments,
        "extractor_args": {
            "youtube": {
                "max_comments": ["15", "15", "0", "0"],
                "comment_sort": ["top"],
            }
        },
    }
    if cookies_from_browser:
        opts["cookiesfrombrowser"] = (cookies_from_browser,)
    if cookies_file:
        opts["cookiefile"] = str(cookies_file)

    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    return info or {}


def parse_json3_events(data: dict[str, Any]) -> list[dict[str, Any]]:
    snippets: list[dict[str, Any]] = []
    for ev in data.get("events", []):
        segs = ev.get("segs")
        if not segs:
            continue
        text = "".join(s.get("utf8", "") for s in segs).replace("\n", " ").strip()
        if not text:
            continue
        start_ms = ev.get("tStartMs", 0)
        dur_ms = ev.get("dDurationMs", 0)
        snippets.append(
            {
                "start": float(start_ms) / 1000.0,
                "duration": float(dur_ms) / 1000.0,
                "text": text,
            }
        )
    return snippets


def fetch_transcript(
    video_id: str,
    ytdlp_info: dict[str, Any] | None = None,
    cookies_file: Path | None = None,
    preferred_langs: tuple[str, ...] = ("ru", "en"),
) -> dict[str, Any]:
    # Tier 1: youtube-transcript-api (fast, distinguishes manual vs auto-generated)
    try:
        import requests  # type: ignore
        from youtube_transcript_api import YouTubeTranscriptApi  # type: ignore

        chosen = None
        if hasattr(YouTubeTranscriptApi, "list"):
            http_client = None
            if cookies_file and cookies_file.exists():
                sess = requests.Session()
                jar = http.cookiejar.MozillaCookieJar(str(cookies_file))
                jar.load(ignore_discard=True, ignore_expires=True)
                sess.cookies = jar  # type: ignore[assignment]
                http_client = sess
            ytt = YouTubeTranscriptApi(http_client=http_client) if http_client else YouTubeTranscriptApi()
            tlist = ytt.list(video_id)
        else:
            tlist = YouTubeTranscriptApi.list_transcripts(  # type: ignore[attr-defined]
                video_id,
                cookies=str(cookies_file) if cookies_file else None,
            )

        try:
            chosen = tlist.find_manually_created_transcript(list(preferred_langs))
        except Exception:
            manual_tracks = [t for t in tlist if not getattr(t, "is_generated", True)]
            if manual_tracks:
                chosen = manual_tracks[0]
            else:
                try:
                    chosen = tlist.find_generated_transcript(list(preferred_langs))
                except Exception:
                    all_tracks = list(tlist)
                    if all_tracks:
                        chosen = all_tracks[0]

        if chosen is not None:
            raw_items = chosen.fetch()
            snippets: list[dict[str, Any]] = []
            for item in raw_items:
                if isinstance(item, dict):
                    text = str(item.get("text", "")).replace("\n", " ").strip()
                    start = float(item.get("start", 0.0))
                    dur = float(item.get("duration", 0.0))
                else:
                    text = str(getattr(item, "text", "")).replace("\n", " ").strip()
                    start = float(getattr(item, "start", 0.0))
                    dur = float(getattr(item, "duration", 0.0))
                if text:
                    snippets.append({"start": start, "duration": dur, "text": text})
            if snippets:
                return {
                    "available": True,
                    "source": "youtube-transcript-api",
                    "language": getattr(chosen, "language_code", "unknown"),
                    "is_auto_generated": bool(getattr(chosen, "is_generated", False)),
                    "snippets": snippets,
                }
    except Exception as exc:
        yt_api_error = re.sub(r"\s+", " ", str(exc)).strip()[:300]
    else:
        yt_api_error = "No transcript tracks returned"

    # Tier 2: Fallback to yt-dlp subtitle URLs (json3 format, especially when --cookies-from-browser is used)
    if ytdlp_info:
        for bucket_name, is_auto in (("subtitles", False), ("automatic_captions", True)):
            bucket = ytdlp_info.get(bucket_name) or {}
            if not isinstance(bucket, dict) or not bucket:
                continue
            orig_lang = ytdlp_info.get("language")
            lang_order = list(preferred_langs)
            if orig_lang and orig_lang not in lang_order:
                lang_order.insert(0, orig_lang)
            for k in bucket:
                if k.endswith("-orig") and k not in lang_order:
                    lang_order.insert(0, k)
                elif k not in lang_order:
                    lang_order.append(k)

            for lang in lang_order:
                formats = bucket.get(lang)
                if not isinstance(formats, list):
                    continue
                json3_url = next(
                    (f.get("url") for f in formats if isinstance(f, dict) and f.get("ext") == "json3"),
                    None,
                )
                if json3_url:
                    payload = fetch_json_url(json3_url, timeout=8.0)
                    if isinstance(payload, dict):
                        snippets = parse_json3_events(payload)
                        if snippets:
                            return {
                                "available": True,
                                "source": f"yt-dlp:{bucket_name}",
                                "language": lang,
                                "is_auto_generated": is_auto,
                                "snippets": snippets,
                            }

    return {
        "available": False,
        "error": yt_api_error,
        "snippets": [],
    }


def group_transcript_blocks(
    snippets: list[dict[str, Any]],
    window_sec: float = 30.0,
) -> list[dict[str, Any]]:
    if not snippets:
        return []
    blocks: list[dict[str, Any]] = []
    block_start = snippets[0]["start"]
    buf: list[str] = []

    for snip in snippets:
        if buf and (snip["start"] - block_start) >= window_sec:
            blocks.append(
                {
                    "start": round(block_start, 1),
                    "timestamp": format_ts(block_start),
                    "text": re.sub(r"\s+", " ", " ".join(buf)).strip(),
                }
            )
            block_start = snip["start"]
            buf = [snip["text"]]
        else:
            buf.append(snip["text"])

    if buf:
        blocks.append(
            {
                "start": round(block_start, 1),
                "timestamp": format_ts(block_start),
                "text": re.sub(r"\s+", " ", " ".join(buf)).strip(),
            }
        )
    return blocks


def build_dossier(
    url_or_id: str,
    window_sec: float = 30.0,
    max_chars: int = 80000,
    include_comments: bool = True,
    cookies_from_browser: str | None = None,
    cookies_file: Path | None = None,
) -> dict[str, Any]:
    video_id = extract_video_id(url_or_id)
    canonical_url = f"https://www.youtube.com/watch?v={video_id}"

    oembed = fetch_oembed(video_id)
    info: dict[str, Any] = {}
    metadata_error: str | None = None
    try:
        info = fetch_ytdlp_metadata(
            video_id,
            include_comments=include_comments,
            cookies_from_browser=cookies_from_browser,
            cookies_file=cookies_file,
        )
    except Exception as exc:
        metadata_error = re.sub(r"\s+", " ", str(exc)).strip()[:300]

    duration = info.get("duration")
    description = str(info.get("description") or "")

    chapters = []
    for ch in info.get("chapters") or []:
        if isinstance(ch, dict):
            chapters.append(
                {
                    "start": format_ts(ch.get("start_time")),
                    "end": format_ts(ch.get("end_time")),
                    "title": ch.get("title", ""),
                }
            )

    raw_comments = info.get("comments") or []
    pinned_comments: list[dict[str, Any]] = []
    top_comments: list[dict[str, Any]] = []
    for c in raw_comments:
        if not isinstance(c, dict):
            continue
        text = str(c.get("text") or "").strip()
        if not text:
            continue
        entry = {
            "author": c.get("author", ""),
            "is_uploader": bool(c.get("author_is_uploader")),
            "is_pinned": bool(c.get("is_pinned")),
            "likes": c.get("like_count", 0) or 0,
            "text": text[:600],
            "links": extract_links(text),
        }
        if entry["is_pinned"] or entry["is_uploader"]:
            pinned_comments.append(entry)
        else:
            top_comments.append(entry)

    top_comments.sort(key=lambda x: int(x.get("likes") or 0), reverse=True)
    top_comments = top_comments[:10]

    sponsorblock = fetch_sponsorblock(video_id, duration)
    dearrow_title = fetch_dearrow_title(video_id)
    transcript_info = fetch_transcript(
        video_id,
        ytdlp_info=info,
        cookies_file=cookies_file,
    )
    blocks = group_transcript_blocks(transcript_info.get("snippets", []), window_sec=window_sec)

    transcript_lines = [f"[{b['timestamp']}] {b['text']}" for b in blocks]
    full_transcript_text = "\n".join(transcript_lines)
    truncated = False
    if max_chars > 0 and len(full_transcript_text) > max_chars:
        head_budget = int(max_chars * 0.55)
        tail_budget = max_chars - head_budget
        full_transcript_text = (
            full_transcript_text[:head_budget]
            + "\n\n... [ТРАНСКРИПТ СОКРАЩЁН ИЗ-ЗА ДЛИНЫ РОЛИКА; ИСПОЛЬЗУЙ --max-chars 0 ДЛЯ ПОЛНОГО ТЕКСТА] ...\n\n"
            + full_transcript_text[-tail_budget:]
        )
        truncated = True

    return {
        "video_id": video_id,
        "url": canonical_url,
        "metadata_error": metadata_error,
        "title": info.get("title") or oembed.get("title"),
        "dearrow_community_title": dearrow_title,
        "channel": info.get("channel") or info.get("uploader") or oembed.get("author_name"),
        "channel_url": info.get("channel_url") or info.get("uploader_url") or oembed.get("author_url"),
        "channel_subscribers": info.get("channel_follower_count"),
        "upload_date": info.get("upload_date"),
        "duration_sec": duration,
        "duration_formatted": format_ts(duration) if duration else None,
        "view_count": info.get("view_count"),
        "like_count": info.get("like_count"),
        "description": description,
        "description_links": extract_links(description),
        "chapters": chapters,
        "sponsorblock": sponsorblock,
        "pinned_or_author_comments": pinned_comments,
        "top_viewer_comments": top_comments,
        "transcript": {
            "available": transcript_info.get("available", False),
            "source": transcript_info.get("source"),
            "language": transcript_info.get("language"),
            "is_auto_generated": transcript_info.get("is_auto_generated"),
            "error": transcript_info.get("error"),
            "truncated": truncated,
            "block_count": len(blocks),
            "formatted_text": full_transcript_text,
        },
    }


def render_markdown(d: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append(f"# YouTube Video Dossier: {d.get('title') or d['video_id']}")
    lines.append("")
    lines.append("## 1. Metadata")
    lines.append(f"- **URL:** {d['url']}")
    lines.append(f"- **Original Title:** {d.get('title') or 'Unknown'}")
    if d.get("dearrow_community_title"):
        lines.append(f"- **DeArrow Community Title:** {d['dearrow_community_title']}")
    channel_line = f"- **Channel:** {d.get('channel') or 'Unknown'}"
    if d.get("channel_url"):
        channel_line += f" ({d['channel_url']})"
    if d.get("channel_subscribers"):
        channel_line += f" — {d['channel_subscribers']:,} subs"
    lines.append(channel_line)
    lines.append(f"- **Duration:** {d.get('duration_formatted') or 'Unknown'} ({d.get('duration_sec') or '?'} sec)")
    lines.append(
        f"- **Upload Date:** {d.get('upload_date') or 'Unknown'} | "
        f"**Views:** {d['view_count']:,}"
        if d.get("view_count")
        else f"- **Upload Date:** {d.get('upload_date') or 'Unknown'}"
    )
    if d.get("metadata_error"):
        lines.append(f"- **YouTube Player Warning:** {d['metadata_error']}")

    sb = d["sponsorblock"]
    lines.append("")
    lines.append("## 2. SponsorBlock Community Segments (Ads / Filler / Self-Promo)")
    if sb["segments"]:
        pct_str = f" ({sb['skipped_pct']}% хронометража)" if sb["skipped_pct"] is not None else ""
        lines.append(f"- **Total Non-Substance Marked:** {format_ts(sb['total_skipped_sec'])}{pct_str}")
        for seg in sb["segments"]:
            lines.append(f"  - `{seg['range']}` ({seg['duration_sec']}s) — {seg['label']}")
    else:
        lines.append("- Разметка SponsorBlock пока отсутствует для этого видео (оценивай воду и интеграции по тексту).")

    lines.append("")
    lines.append("## 3. Description & Extracted Links")
    desc_links = d["description_links"]
    if desc_links:
        lines.append("### Links in Description:")
        for lnk in desc_links:
            badge = " ⚠️ **[FUNNEL / AFFILIATE SIGNAL]**" if lnk["funnel_signal"] else ""
            lines.append(f"- {lnk['url']}{badge}")
    else:
        lines.append("- Ссылок в описании не обнаружено (или описание недоступно без авторизации).")

    if d.get("description"):
        lines.append("")
        lines.append("### Raw Description (first 2500 chars):")
        lines.append("```text")
        lines.append(d["description"][:2500])
        lines.append("```")

    if d["chapters"]:
        lines.append("")
        lines.append("## 4. Video Chapters")
        for ch in d["chapters"]:
            lines.append(f"- `{ch['start']}–{ch['end']}` {ch['title']}")

    lines.append("")
    lines.append("## 5. Pinned / Author Comments & Top Viewer Signals")
    if d["pinned_or_author_comments"]:
        lines.append("### Pinned / Creator Comments (check for hidden sales funnels!):")
        for c in d["pinned_or_author_comments"]:
            funnel_flag = (
                " ⚠️ **[FUNNEL LINK]**"
                if any(l["funnel_signal"] for l in c["links"])
                else ""
            )
            lines.append(f"- **{c['author']}** (pinned={c['is_pinned']}, 👍 {c['likes']}){funnel_flag}: {c['text']}")
    else:
        lines.append("- Закреплённых комментариев автора не обнаружено.")

    if d["top_viewer_comments"]:
        lines.append("")
        lines.append("### Top Viewer Comments (check for expert corrections / timecodes):")
        for c in d["top_viewer_comments"][:8]:
            lines.append(f"- **{c['author']}** (👍 {c['likes']}): {c['text']}")

    tr = d["transcript"]
    lines.append("")
    lines.append("## 6. Transcript")
    if tr["available"]:
        asr_note = (
            "⚠️ AUTO-GENERATED (ASR) — возможны ошибки распознавания фамилий, терминов и цифр! Перепроверяй по описанию и контексту."
            if tr["is_auto_generated"]
            else "✅ MANUAL SUBTITLES (высокая точность текста)"
        )
        lines.append(f"- **Source:** `{tr['source']}` | **Language:** `{tr['language']}` | **Quality:** {asr_note}")
        if tr["truncated"]:
            lines.append("- **Note:** Транскрипт был сокращён под лимит `--max-chars`.")
        lines.append("")
        lines.append(tr["formatted_text"])
    else:
        lines.append(f"- ❌ **TRANSCRIPT UNAVAILABLE:** {tr.get('error') or 'Subtitles disabled or unreachable.'}")
        lines.append(
            "- 💡 **VPN / Bot-Check Hint:** Если YouTube заблокировал анонимный IP VPN-сервера, пользователь может передать `--cookies-from-browser firefox` (или `--cookies cookies.txt`), либо используй подключённый YouTube MCP / браузерный инструмент. Никогда не выдумывай содержание видео по одному заголовку!"
        )

    return "\n".join(lines) + "\n"


def main() -> int:
    configure_utf8_stdio()
    parser = argparse.ArgumentParser(description="Fetch YouTube video dossier for heresy detection.")
    parser.add_argument("video", help="YouTube video URL or 11-char video ID")
    parser.add_argument("--json", action="store_true", help="Output structured JSON instead of Markdown")
    parser.add_argument("--window", type=float, default=30.0, help="Seconds per grouped transcript block (default: 30)")
    parser.add_argument("--max-chars", type=int, default=80000, help="Max transcript characters (0 for unlimited)")
    parser.add_argument("--no-comments", action="store_true", help="Skip fetching comments for faster execution")
    parser.add_argument(
        "--cookies-from-browser",
        metavar="BROWSER",
        help="Optional browser name for yt-dlp auth when behind VPN bot-check (e.g. firefox, edge, brave)",
    )
    parser.add_argument(
        "--cookies",
        type=Path,
        metavar="FILE",
        help="Optional Netscape cookies.txt file path for YouTube auth behind VPN",
    )
    parser.add_argument("--output", "-o", type=Path, help="Optional file path to save UTF-8 output")
    args = parser.parse_args()

    try:
        dossier = build_dossier(
            args.video,
            window_sec=args.window,
            max_chars=args.max_chars,
            include_comments=not args.no_comments,
            cookies_from_browser=args.cookies_from_browser,
            cookies_file=args.cookies,
        )
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    rendered = json.dumps(dossier, ensure_ascii=False, indent=2) if args.json else render_markdown(dossier)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
        print(f"Saved dossier to {args.output} ({len(rendered):,} chars)")
    else:
        print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
