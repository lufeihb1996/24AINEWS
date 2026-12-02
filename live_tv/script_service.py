# -*- coding: utf-8 -*-
"""News RSS fetcher (ZH / EN / JA), strict 5.17s broadcast sentence splitter, and priority viewer shoutout queue."""
from __future__ import annotations

import html
import re
import threading
import time
import urllib.request
import uuid
import xml.etree.ElementTree as ET
from collections import deque
from dataclasses import dataclass, field
from typing import Literal

Lang = Literal["zh", "en", "ja"]

ANCHOR_PROFILES: dict[str, dict[str, str]] = {
    "burgundy": {
        "name": "酒红晚间主播",
        "file": "anchor_burgundy.png",
        "desc": (
            "Live-action prime-time television broadcast 85mm medium close-up chest-up shot, eye-level locked camera. "
            "The glamorous young Korean female news anchor with long silky jet-black waves draped over one shoulder, "
            "natural unretouched fair skin micro-texture, crisp individual eyelashes with sharp studio catchlights in dark brown eyes, "
            "and tiny diamond stud earrings wears a fitted deep wine-burgundy sweetheart-neckline dress against a softly blurred "
            "navy-and-gold Seoul night-cityscape studio background. "
            "She begins and ends with an enchanting, poised closed-lip smile, speaking naturally with gentle expressive head nods and steady eye contact. "
        ),
    },
    "ivory": {
        "name": "奶白甜妹主播",
        "file": "anchor_ivory.png",
        "desc": (
            "Live-action television broadcast 85mm medium close-up chest-up shot, eye-level locked camera. "
            "The charming young Korean female TV anchor with voluminous chestnut-brown loose waves, airy curtain bangs, "
            "natural unretouched skin micro-texture, crisp individual eyelashes with clear studio catchlights, and delicate pearl drop earrings "
            "wears a fitted cream-ivory square-neck ribbed knit top with a tiny clip-on lapel mic against a softly blurred bright Seoul newsroom background. "
            "She begins and ends with a warm, captivating closed-lip smile, speaking naturally with gentle head nods and steady eye contact. "
        ),
    },
}

ANCHOR_DESC = ANCHOR_PROFILES["burgundy"]["desc"]

RSS_FEEDS: dict[str, list[tuple[str, str]]] = {
    "zh": [
        ("科技快讯", "https://36kr.com/feed"),
        ("数字生活", "https://sspai.com/feed"),
        ("国际视野", "https://feeds.bbci.co.uk/zhongwen/simp/rss.xml"),
    ],
    "en": [
        ("WORLD TECH", "https://feeds.bbci.co.uk/news/technology/rss.xml"),
        ("TRENDING", "https://hnrss.org/frontpage?count=12"),
        ("HEADLINES", "https://www.theverge.com/rss/index.xml"),
    ],
    "ja": [
        ("NHKニュース", "https://www3.nhk.or.jp/rss/news/cat0.xml"),
        ("トレンド速報", "https://gigazine.net/news/rss_2.0/"),
    ],
}

# Consumer-friendly, lively, zero-tech-jargon default newsroom scripts (ZH / EN / JA)
FALLBACK_SCRIPTS: dict[str, list[tuple[str, str]]] = {
    "zh": [
        ("直播开场", "各位观众您好，欢迎来到二十四小时全天候互动演播厅。"),
        ("互动邀请", "现在在页面右侧写下任何你想说的话，十几秒后我当场念给你听。"),
        ("三语播报", "无论是中文、英文还是日语，点一下发送就能立刻登上电视直播。"),
        ("科技生活", "全球消费电子市场持续回暖，轻量化智能穿戴设备成为今年黑马。"),
        ("全球热点", "多座国际大都市推出智慧交通计划，早晚高峰通勤时间进一步缩短。"),
        ("趣味互动", "想给朋友送生日祝福、发搞笑段子，还是玩突发新闻整活都可以。"),
        ("财经观察", "全球科技板块交投活跃，创意数字内容与互动娱乐赛道备受关注。"),
        ("文化前沿", "新一代沉浸式线上演播形式走红，让每位观众都能成为节目的导演。"),
        ("生活贴士", "工作再忙也别忘了起身喝杯水、放松眼睛，祝你今天心情愉快。"),
        ("整点预告", "感谢收看本时段实时资讯，精彩新闻与观众点播稍后继续为您送上。"),
    ],
    "en": [
        ("LIVE DESK", "Hello everyone, and welcome to our twenty-four-seven interactive live studio."),
        ("SAY HELLO", "Type anything in English, Chinese, or Japanese and hear it live on air."),
        ("GLOBAL TECH", "Next-generation smart wearables and compact gadgets are stealing the spotlight this season."),
        ("CITY PULSE", "Major cities worldwide are rolling out greener transit corridors for smoother daily commutes."),
        ("YOUR TURN", "Send a shoutout, a birthday wish, or a funny headline in the box beside me."),
        ("CULTURE", "Interactive digital broadcasts are turning everyday viewers into live show producers."),
        ("MARKETS", "Global innovation indices edged higher today led by media and consumer tech leaders."),
        ("UP NEXT", "Stay tuned as fresh headlines and live viewer messages keep rolling in around the clock."),
    ],
    "ja": [
        ("ライブ配信", "こんばんは、二十四時間リアルタイム対話ニューススタジオへようこそ。"),
        ("リクエスト", "画面の横からメッセージを送ると、約十五秒で私がそのまま読み上げます。"),
        ("三か国語", "日本語はもちろん、中国語や英語のリクエストにもリアルタイムでお応えします。"),
        ("トレンド", "最新のスマートデバイスやデジタルカルチャーが世界中で大きな注目を集めています。"),
        ("お楽しみ", "お友達へのサプライズや面白い速報ネタなど、ぜひ気軽に送ってみてください。"),
        ("カルチャー", "視聴者がその場で番組に参加できる新しいライブ体験がどんどん広がっています。"),
        ("ひと息", "お仕事の合間に少し肩の力を抜いて、今日も素敵な一日をお過ごしください。"),
        ("次のお知らせ", "このあとも最新ニュースと皆さまからのメッセージを休まずお届けしてまいります。"),
    ],
}


@dataclass
class BroadcastItem:
    item_id: str
    lang: Lang
    line: str
    category: str = "实时快讯"
    breaking: bool = False
    created_at: float = field(default_factory=time.time)
    source: str = "studio"
    retries: int = 0


def detect_lang(text: str) -> Lang:
    # Hiragana (\u3040-\u309f) or Katakana (\u30a0-\u30ff) strongly indicate Japanese
    ja_kana = sum(1 for ch in text if "\u3040" <= ch <= "\u30ff")
    if ja_kana >= 2:
        return "ja"
    zh_cnt = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")
    if zh_cnt >= max(2, len(text) // 6):
        return "zh"
    return "en"


def build_h3_prompt(line: str, lang: Lang, anchor_id: str = "burgundy") -> str:
    anchor_desc = ANCHOR_PROFILES.get(anchor_id, ANCHOR_PROFILES["burgundy"])["desc"]
    if lang == "ja":
        tag = "Japanese"
        voice = "The news anchor with a clear, sweet, standard Japanese television broadcast voice (S1) says: "
    elif lang == "en":
        tag = "English"
        voice = "The news anchor with a clear, warm, captivating broadcast voice (S1) says: "
    else:
        tag = "Mandarin"
        voice = "The news anchor with a clear, warm, sweet standard Mandarin broadcast voice (S1) says: "
    return (
        f"integrated_multimodal_description: [Shot 1] {anchor_desc}"
        f"{voice}<d>[{tag}] {line}</d> "
        "After finishing the sentence she gently closes her lips into a poised warm smile facing the camera.\n\n"
        "overall_soundscape: Clean studio broadcast microphone voice with subtle silent studio room tone.\n\n"
        "non_diegetic_music: N/A"
    )


def _clean_text(raw: str) -> str:
    s = html.unescape(raw or "")
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"https?://\S+", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def split_broadcast_lines(text: str, lang: Lang | None = None) -> list[tuple[Lang, str]]:
    """Split arbitrary user or RSS text into H3-safe 5.17s broadcast bites.
    ZH: 14-22 chars; JA: 16-30 chars; EN: 8-15 words.
    """
    cleaned = _clean_text(text)
    if not cleaned:
        return []
    use_lang: Lang = lang or detect_lang(cleaned)
    out: list[tuple[Lang, str]] = []

    if use_lang in ("zh", "ja"):
        max_len = 28 if use_lang == "ja" else 22
        soft_len = 24 if use_lang == "ja" else 19
        comma = "、" if use_lang == "ja" else "，"
        period = "。"

        cleaned = re.sub(r"[【】\[\]|丨#*_~`<>「」『』]", " ", cleaned)
        cleaned = re.sub(r"\s+", comma, cleaned).strip("，。、；！？!?;, ")
        clauses = [c.strip() for c in re.split(r"[。！？!?；;\n]+", cleaned) if c.strip()]
        for clause in clauses:
            if len(clause) <= max_len:
                out.append((use_lang, clause if clause[-1] in "。！？" else clause + period))
                continue
            subs = [s.strip() for s in re.split(r"[，,、：:]+", clause) if s.strip()]
            buf = ""
            for s in subs:
                if len(s) > soft_len:
                    if buf:
                        out.append((use_lang, buf + period))
                        buf = ""
                    step = 22 if use_lang == "ja" else 16
                    for k in range(0, len(s), step):
                        chunk = s[k : k + step].strip()
                        if chunk:
                            out.append((use_lang, chunk + period))
                    continue
                cand = f"{buf}{comma}{s}" if buf else s
                if len(cand) <= soft_len:
                    buf = cand
                else:
                    if buf:
                        out.append((use_lang, buf + period))
                    buf = s
            if buf:
                out.append((use_lang, buf + period))
        # Merge tiny trailing fragments
        merged: list[tuple[Lang, str]] = []
        min_frag = 7 if use_lang == "ja" else 6
        for lg, line in out:
            pure = line.rstrip("。！？")
            if merged and len(pure) < min_frag and len(merged[-1][1]) + len(pure) <= max_len + 2:
                prev = merged[-1][1].rstrip("。！？")
                merged[-1] = (lg, f"{prev}{comma}{pure}{period}")
            else:
                merged.append((lg, line))
        return merged

    # English
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", cleaned) if s.strip()]
    for sent in sentences:
        words = sent.split()
        if len(words) <= 15:
            if len(words) >= 2:
                out.append(("en", sent if sent[-1] in ".!?" else sent + "."))
            continue
        for k in range(0, len(words), 13):
            chunk_words = words[k : k + 13]
            if len(chunk_words) < 3 and out:
                prev = out[-1][1].rstrip(".!?")
                out[-1] = ("en", prev + " " + " ".join(chunk_words) + ".")
            else:
                chunk = " ".join(chunk_words).strip(" ,;:-")
                if chunk:
                    out.append(("en", chunk if chunk[-1] in ".!?" else chunk + "."))
    return out


class ScriptService:
    """Thread-safe newsroom queue supporting breaking-news preemption and ZH/EN/JA RSS auto-refill."""

    def __init__(self, mode: str = "zh") -> None:
        self._lock = threading.Lock()
        self.mode: str = mode  # "zh" | "en" | "ja" | "trilingual"
        self._breaking: deque[BroadcastItem] = deque()
        self._normal: deque[BroadcastItem] = deque()
        self._seen_titles: set[str] = set()
        self._fallback_idx: dict[str, int] = {"zh": 0, "en": 0, "ja": 0}
        self.ticker_headlines: list[str] = []
        self.last_rss_refresh: float = 0.0
        self.rss_status: str = "init"
        self._seed_initial()

    def _mode_langs(self) -> list[Lang]:
        if self.mode == "zh":
            return ["zh"]
        if self.mode == "en":
            return ["en"]
        if self.mode == "ja":
            return ["ja"]
        return ["zh", "ja", "en"]

    def _seed_initial(self) -> None:
        self._refill_from_fallback(count=9)
        self._rebuild_ticker()

    def set_mode(self, mode: str) -> str:
        if mode == "bilingual":
            mode = "trilingual"
        if mode not in ("zh", "en", "ja", "trilingual"):
            raise ValueError(f"Invalid mode: {mode}")
        with self._lock:
            self.mode = mode
            self._normal.clear()
            self._refill_from_fallback(count=9)
            self._rebuild_ticker()
        threading.Thread(target=self.refresh_rss, daemon=True).start()
        return mode

    def inject_breaking(self, text: str, lang: str = "auto", category: str = "观众点播") -> list[BroadcastItem]:
        lg = None if lang == "auto" else (lang if lang in ("zh", "en", "ja") else None)
        parts = split_broadcast_lines(text, lang=lg)
        if not parts:
            return []
        cat_clean = _clean_text(category)[:24] or "观众点播"
        items: list[BroadcastItem] = []
        for seg_lang, line in parts[:4]:  # Cap single viewer submission at 4 clips (~20s) to keep queue fair
            items.append(
                BroadcastItem(
                    item_id=uuid.uuid4().hex[:10],
                    lang=seg_lang,
                    line=line,
                    category=cat_clean,
                    breaking=True,
                    source="viewer",
                )
            )
        with self._lock:
            # FIFO among concurrent viewers: append to breaking queue so each viewer gets fair turn!
            for it in items:
                self._breaking.append(it)
            self._rebuild_ticker()
        return items

    def requeue_retry(self, item: BroadcastItem) -> None:
        item.retries += 1
        with self._lock:
            self._breaking.appendleft(item)

    def has_breaking(self) -> bool:
        with self._lock:
            return len(self._breaking) > 0

    def breaking_count(self) -> int:
        with self._lock:
            return len(self._breaking)

    def pop_next(self) -> BroadcastItem:
        with self._lock:
            if self._breaking:
                return self._breaking.popleft()
            if len(self._normal) < 4:
                self._refill_from_fallback(count=6)
            return self._normal.popleft()

    def pop_normal_batch(self, max_n: int = 6) -> list[BroadcastItem]:
        with self._lock:
            if self._breaking:
                return [self._breaking.popleft()]
            if len(self._normal) < max_n:
                self._refill_from_fallback(count=max_n)
            batch: list[BroadcastItem] = []
            while self._normal and len(batch) < max_n:
                batch.append(self._normal.popleft())
            return batch

    def peek_upcoming(self, limit: int = 12) -> list[dict]:
        with self._lock:
            combined = list(self._breaking) + list(self._normal)
            return [
                {
                    "id": it.item_id,
                    "lang": it.lang,
                    "line": it.line,
                    "category": it.category,
                    "breaking": it.breaking,
                    "source": it.source,
                }
                for it in combined[:limit]
            ]

    def _refill_from_fallback(self, count: int = 6) -> None:
        langs = self._mode_langs()
        for i in range(count):
            lg = langs[i % len(langs)]
            bank = FALLBACK_SCRIPTS[lg]
            idx = self._fallback_idx[lg] % len(bank)
            self._fallback_idx[lg] += 1
            cat, line = bank[idx]
            self._normal.append(
                BroadcastItem(
                    item_id=uuid.uuid4().hex[:10],
                    lang=lg,
                    line=line,
                    category=cat,
                    breaking=False,
                    source="studio_desk",
                )
            )

    def _rebuild_ticker(self) -> None:
        lines: list[str] = []
        for it in list(self._breaking)[:5]:
            lines.append(f"【{it.category}】{it.line}")
        for it in list(self._normal)[:8]:
            lines.append(f"· {it.category}：{it.line}")
        if not lines:
            lines = [f"· {c}：{l}" for c, l in FALLBACK_SCRIPTS["zh"][:6]]
        self.ticker_headlines = lines

    def refresh_rss(self) -> int:
        langs = self._mode_langs()
        added = 0
        ok_sources: list[str] = []
        for lg in langs:
            for src_name, url in RSS_FEEDS.get(lg, []):
                try:
                    req = urllib.request.Request(
                        url,
                        headers={"User-Agent": "Mozilla/5.0 (compatible; LiveAITV/2.0)"},
                    )
                    with urllib.request.urlopen(req, timeout=8) as resp:
                        xml_bytes = resp.read()
                    root = ET.fromstring(xml_bytes)
                    titles: list[str] = []
                    for elem in root.iter():
                        tag = elem.tag.split("}")[-1].lower()
                        if tag in ("item", "entry"):
                            t_el = None
                            for child in elem:
                                if child.tag.split("}")[-1].lower() == "title" and child.text:
                                    t_el = child.text
                                    break
                            if t_el:
                                titles.append(_clean_text(t_el))
                            if len(titles) >= 6:
                                break
                    if titles:
                        ok_sources.append(src_name)
                    with self._lock:
                        for t in titles:
                            if not t or t in self._seen_titles:
                                continue
                            self._seen_titles.add(t)
                            bites = split_broadcast_lines(t, lang=lg)
                            if not bites:
                                continue
                            b_lang, b_line = bites[0]
                            # Merge short leading fragment with next bite so RSS lines sound natural
                            if len(bites) > 1 and (
                                (b_lang == "zh" and len(b_line) < 12)
                                or (b_lang == "ja" and len(b_line) < 14)
                                or (b_lang == "en" and len(b_line.split()) < 6)
                            ):
                                sep = "、" if b_lang == "ja" else ("，" if b_lang == "zh" else ": ")
                                combined = f"{b_line.rstrip('。！？.!?')}{sep}{bites[1][1]}"
                                if b_lang == "en":
                                    b_line = " ".join(combined.split()[:15])
                                else:
                                    cap = 28 if b_lang == "ja" else 22
                                    b_line = combined[:cap].rstrip("，、") + "。"
                            valid = (
                                (b_lang == "zh" and len(b_line) >= 10)
                                or (b_lang == "ja" and len(b_line) >= 12)
                                or (b_lang == "en" and len(b_line.split()) >= 5)
                            )
                            if valid:
                                self._normal.append(
                                    BroadcastItem(
                                        item_id=uuid.uuid4().hex[:10],
                                        lang=b_lang,
                                        line=b_line,
                                        category=src_name,
                                        breaking=False,
                                        source=src_name,
                                    )
                                )
                                added += 1
                except Exception:
                    continue
        with self._lock:
            self.last_rss_refresh = time.time()
            self.rss_status = "live" if ok_sources else "studio"
            self._rebuild_ticker()
        return added
