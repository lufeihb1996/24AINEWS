# -*- coding: utf-8 -*-
"""24/7 Live AI Anything-Cinema Queue:
- Zero news! Pure T2VA movie/anime/comedy/sci-fi world generator with stereo Foley soundscapes & trilingual dialogue
- Priority viewer prompt queue (1 prompt = 1 complete 5.17s movie shot directed by in-VRAM Qwen3-VL-32B)
- 4 curated 24/7 cinema channels when no viewer requests are waiting: all | scifi | cute | cinema
"""
from __future__ import annotations

import html
import re
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from typing import Literal

Lang = Literal["zh", "en", "ja"]

STYLE_HINTS: dict[str, str] = {
    "cinema": "Live-action theatrical 35mm cinema look, anamorphic lens, rich natural lighting",
    "anime": "2D Japanese theatrical anime film aesthetic, crisp hand-drawn key animation, vibrant Makoto Shinkai and Ufotable lighting",
    "funny": "Live-action candid handheld smartphone video, crisp natural everyday lighting, comedic timing",
    "scifi": "Epic blockbuster sci-fi and fantasy VFX cinema, volumetric lighting, IMAX clarity",
}

# Hand-crafted 24/7 Blockbuster & Viral World Reel (0.0s LLM overhead, instant T2VA rendering!)
CURATED_SCENES: dict[str, list[dict[str, str]]] = {
    "cute": [
        {
            "category": "🐾 萌宠脑洞",
            "lang": "zh",
            "title": "橘猫宇航员在月球表面吃沸腾红油火锅，辣得哈气：“这锅底够劲！”",
            "prompt": (
                "integrated_multimodal_description: [Shot 1] Live-action cinematic medium shot, eye-level angle, "
                "the camera slides forward 25 cm over three seconds; a chubby orange tabby cat wearing a white NASA spacesuit "
                "with the helmet visor flipped open sits at a small table on the grey lunar craters with blue Earth glowing in the black sky. "
                "Steam and red chili oil bubble vigorously in a copper Sichuan hotpot before it. The cat holds chopsticks in its paw, "
                "blows on a slice of beef, opens its mouth panting happily, and with a cute lively cartoon-boy voice (S1) says: "
                "<d>[Mandarin] 这月球火锅，锅底太够劲了！</d>\n\n"
                "overall_soundscape: Rich bubbling and simmering of spicy hotpot broth, metallic clink of chopsticks, and cute happy cat puffs.\n\n"
                "non_diegetic_music: Playful upbeat pizzicato strings."
            ),
        },
        {
            "category": "🐾 癒し動物",
            "lang": "ja",
            "title": "雪山の露天風呂に浸かる柴犬が頭にタオルを乗せて「極楽だワン…」",
            "prompt": (
                "integrated_multimodal_description: [Shot 1] Live-action 35mm medium close-up, eye-level angle, "
                "the camera holds still; a fluffy golden Shiba Inu sits chest-deep in a steaming natural rock hot spring surrounded by soft falling snow "
                "and cedar trees at dusk, a tiny folded white towel balanced neatly on its head. Warm steam drifts across its relaxed squinted eyes. "
                "The Shiba Inu tilts its head blissfully and with a warm sleepy voice (S1) says: "
                "<d>[Japanese] はぁ、やっぱり温泉は極楽だワン。</d>\n\n"
                "overall_soundscape: Gentletrickling hot spring water, soft winter breeze in pine branches, and a contented dog sigh.\n\n"
                "non_diegetic_music: Calm traditional koto notes."
            ),
        },
        {
            "category": "🐾 CUTE & FUNNY",
            "lang": "en",
            "title": "Tiny baby dragon sneezes a puff of fire onto a birthday cake: 'Oops, happy birthday!'",
            "prompt": (
                "integrated_multimodal_description: [Shot 1] Live-action fantasy movie close-up, eye-level angle, "
                "the camera slides forward 15 cm; an adorable emerald-scaled baby dragon the size of a kitten sits on a wooden dining table "
                "in front of a frosted strawberry birthday cake with unlit candles. Its nostrils wiggle, it lets out a tiny sneeze that shoots "
                "a bright golden puff of flame lighting all the candles at once, blinks wide amber eyes in surprise, and in a squeaky cheerful voice (S1) says: "
                "<d>[English] Oops! Happy birthday!</d>\n\n"
                "overall_soundscape: A cute tiny sneeze, a crisp whoosh of flame igniting birthday candles, and cheerful crackling sparks.\n\n"
                "non_diegetic_music: Whimsical celesta melody."
            ),
        },
        {
            "category": "🐾 职场整活",
            "lang": "zh",
            "title": "穿西装戴眼镜的金毛犬在深夜办公室狂敲机械键盘：“这个需求今晚必改完！”",
            "prompt": (
                "integrated_multimodal_description: [Shot 1] Live-action comedy medium shot, slight side angle, "
                "the camera tracks slowly right 20 cm; a golden retriever wearing a crisp white dress shirt, loosened striped tie, "
                "and round wire-frame glasses sits upright in an ergonomic chair at a glowing dual-monitor desk at night, both furry paws "
                "hammering rapidly on an RGB mechanical keyboard. It turns toward the camera and with an earnest tired male voice (S1) says: "
                "<d>[Mandarin] 别催了老板，这版方案马上改完！</d>\n\n"
                "overall_soundscape: Rapid crisp clacking of mechanical keyboard switches, quiet office AC hum, and a dramatic coffee mug set-down.\n\n"
                "non_diegetic_music: N/A"
            ),
        },
    ],
    "scifi": [
        {
            "category": "🚀 赛博大片",
            "lang": "zh",
            "title": "暴雨夜霓虹东京街头，银色宽体超跑极限漂移过弯，水花与白烟齐飞",
            "prompt": (
                "integrated_multimodal_description: [Shot 1] Live-action blockbuster low-angle tracking shot, "
                "the camera drifts fast alongside a sleek silver futuristic widebody supercar at street level; "
                "under pouring rain in a neon-drenched cyberpunk Tokyo intersection, the supercar kicks its tail out into a dramatic "
                "sideways drift around a wet corner, glowing red taillights slicing through thick tire smoke and sheets of colourful puddle spray.\n\n"
                "overall_soundscape: High-revving twin-turbo engine roar, screaming tires skidding on wet asphalt, and heavy rain pelting metal.\n\n"
                "non_diegetic_music: Driving dark synthwave bassline."
            ),
        },
        {
            "category": "🎌 高燃动漫",
            "lang": "ja",
            "title": "桜吹雪の月夜、白髪の剣士が青く光る刀を一閃：「ここを通すわけにはいかない」",
            "prompt": (
                "integrated_multimodal_description: [Shot 1] 2D Japanese theatrical anime film aesthetic, dynamic medium close-up, "
                "the camera pushes in 30 cm; beneath a giant full moon with pink cherry blossom petals swirling in the wind, "
                "a silver-haired young swordsman in a dark indigo haori draws a katana wreathed in crackling azure lightning, "
                "petals slicing cleanly in half around the glowing blade. With a cool determined anime hero voice (S1) he says: "
                "<d>[Japanese] ここから先は、一歩も通さない。</d>\n\n"
                "overall_soundscape: Sharp metallic katana ring echoing across the valley, crackling electric arcs, and rushing night wind.\n\n"
                "non_diegetic_music: Epic orchestral strings hit."
            ),
        },
        {
            "category": "🚀 SCI-FI",
            "lang": "en",
            "title": "Giant white mecha steps onto an ocean carrier deck in a thunderstorm",
            "prompt": (
                "integrated_multimodal_description: [Shot 1] Live-action IMAX sci-fi wide low-angle shot, "
                "the camera tilts up twenty degrees as rainwater splashes; a towering 40-meter battle-worn white-and-cobalt mecha "
                "locks its heavy hydraulic steel boot onto a storm-lashed aircraft carrier deck, twinamber cockpit visors igniting bright "
                "against lightning forks in dark storm clouds while deck crew wave orange marshalling wands below.\n\n"
                "overall_soundscape: Massive metallic boom of footsteps, whining hydraulic servos, crashing ocean waves, and rolling thunder.\n\n"
                "non_diegetic_music: Deep brass trailer horn."
            ),
        },
        {
            "category": "🌌 奇幻世界",
            "lang": "zh",
            "title": "云海之上的蒸汽朋克浮空列车鸣笛驶过金色夕阳拱桥",
            "prompt": (
                "integrated_multimodal_description: [Shot 1] Live-action fantasy cinema wide aerial tracking shot, "
                "the camera glides smoothly parallel at window height; an ornate brass-and-mahogany steampunk flying locomotive "
                "billowing white steam sails across a monumental stone viaduct suspended above an endless sea of golden sunset clouds, "
                "warm lantern light glowing inside the passenger carriages as brass gears spin along its flank.\n\n"
                "overall_soundscape: Rhythmic chugging of a steam locomotive, a deep resonant brass train whistle, and high-altitude rushing wind.\n\n"
                "non_diegetic_music: Sweeping warm orchestral adventure score."
            ),
        },
    ],
    "cinema": [
        {
            "category": "🌆 深夜食堂",
            "lang": "ja",
            "title": "雨の路地裏の屋台、湯気の立つ豚骨ラーメンを差し出す店主：「お待ちどうさま！」",
            "prompt": (
                "integrated_multimodal_description: [Shot 1] Live-action 35mm film medium shot, eye-level angle, "
                "the camera slides forward 20 cm under warm red paper lanterns; inside a cozy wooden yatai ramen stall on a rainy Tokyo alley night, "
                "a friendly middle-aged chef in a navy headband places a steaming ceramic bowl of rich tonkotsu ramen topped with chashu and soft-boiled egg "
                "onto the wooden counter, smiling warmly, and in a hearty welcoming voice (S1) says: "
                "<d>[Japanese] はい、熱いうちに召し上がれ！</d>\n\n"
                "overall_soundscape: Gentle rain pattering on the canvas awning, sizzling broth, ceramic bowl clinking on wood, and cozy night ambience.\n\n"
                "non_diegetic_music: Mellow acoustic guitar."
            ),
        },
        {
            "category": "🌆 电影大片",
            "lang": "zh",
            "title": "深海发光水母群掠过海底全景玻璃餐厅，鲸鱼低吟回荡",
            "prompt": (
                "integrated_multimodal_description: [Shot 1] Live-action cinema wide shot, slow smooth pan right twenty degrees; "
                "inside a dimly lit luxury underwater restaurant beneath a curved panoramic glass dome, dozens of glowing bioluminescent cyan and magenta "
                "jellyfish drift gracefully past a giant humpback whale gliding through deep sapphire ocean water, casting shimmering caustic ripples "
                "across white tablecloths and wine glasses.\n\n"
                "overall_soundscape: Deep resonant underwater whale song, muffled ocean currents, and soft clink of crystal wine glasses.\n\n"
                "non_diegetic_music: Ethereal ambient piano."
            ),
        },
        {
            "category": "🌆 CINEMA",
            "lang": "en",
            "title": " Dusty server room skeleton waiting at '99%' progress bar — movie trailer narrator!",
            "prompt": (
                "integrated_multimodal_description: [Shot 1] Live-action epic cinema, the camera slides forward 30 cm through a dim dusty server room "
                "draped in cobwebs; an ancient CRT monitor glows at center showing a green progress bar stuck at \"99%\", while a cobwebbed skeleton "
                "slumps in a swivel chair with one bony finger still resting on the mouse as dust motes drift through a cold light beam. "
                "A deep gravelly movie-trailer narrator (S1) says off-screen: <d>[English] In a world where your render outlived you...</d>\n\n"
                "overall_soundscape: Low electrical transformer hum, a creaking swivel chair, and a single dusty cooling fan rattling.\n\n"
                "non_diegetic_music: Ominous low brass and taiko drum build."
            ),
        },
        {
            "category": "🌆 功夫江湖",
            "lang": "zh",
            "title": "翠绿竹林细雨中，戴斗笠的侠客端起青瓷茶杯微微一笑：“请指教。”",
            "prompt": (
                "integrated_multimodal_description: [Shot 1] Live-action wuxia cinema medium close-up, eye-level angle, "
                "the camera pushes in 20 cm; amid a misty emerald bamboo forest in light rain, a poised swordsman in a woven bamboo hat "
                "and dark linen robe sits at a rustic stone table, lifts a steaming celadon teacup as raindrops drip from the brim of his hat, "
                "glances up with sharp eyes, and in a calm magnetic male voice (S1) says: <d>[Mandarin] 远来是客，先喝杯热茶再出招吧。</d>\n\n"
                "overall_soundscape: Raindrops tapping on bamboo leaves and bamboo hat, rustling wind, and hot tea pouring softly.\n\n"
                "non_diegetic_music: Single haunting xiao bamboo flute note."
            ),
        },
    ],
}

DIRECTOR_SYSTEM_PROMPT = """You are an expert film & sound director for the MiniMax-H3 real-time audio-video model.
Convert the viewer's raw idea (which may be in Chinese, Japanese, or English) into ONE vivid 5-second single-shot screenplay using this EXACT 3-section format:

integrated_multimodal_description: [Shot 1] <visual style>, <shot size & angle>, <concrete camera movement such as 'the camera holds still' or 'the camera slides forward 25 cm' or 'low-angle tracking shot'>; <45 to 65 English words describing vivid visible subjects, lighting, environment, and continuous physical action>. <ONLY IF the user's request includes or implies someone speaking, append: A <voice tone description> (S1) says: <d>[Mandarin|Japanese|English] exact natural spoken line in that language</d>>

overall_soundscape: <15 to 28 English words describing crisp realistic Foley sound effects and stereo environment ambience matching the action>

non_diegetic_music: <short musical mood in 3-7 English words, or N/A>

STRICT RULES:
- Output ONLY the 3 sections starting immediately with 'integrated_multimodal_description: [Shot 1]'.
- NEVER output negative words like 'no subtitles', 'no text', 'without'.
- Keep [Shot 1] visual description concise (45-65 English words) so 2-step generation stays sharp and fluid.
- If the user wrote dialogue in Chinese, use <d>[Mandarin] ...</d>; if Japanese, <d>[Japanese] ...</d>; if English, <d>[English] ...</d>."""


@dataclass
class BroadcastItem:
    item_id: str
    lang: Lang
    line: str  # Human-readable title / user prompt shown on UI dock & playlist
    category: str = "🎬 万物影院"
    breaking: bool = False
    style: str = "cinema"
    h3_prompt: str = ""  # Pre-built or Qwen-directed full T2VA prompt
    created_at: float = field(default_factory=time.time)
    source: str = "cinema"
    retries: int = 0


def detect_lang(text: str) -> Lang:
    ja_kana = sum(1 for ch in text if "\u3040" <= ch <= "\u30ff")
    if ja_kana >= 2:
        return "ja"
    zh_cnt = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")
    if zh_cnt >= 1:
        return "zh"
    return "en"


def _clean_text(raw: str) -> str:
    s = html.unescape(raw or "")
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"https?://\S+", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def build_fallback_t2va_prompt(user_text: str, lang: Lang, style: str = "cinema") -> str:
    """1:1 raw prompt pass-through — no translation or template wrapping."""
    _ = (lang, style)
    return (user_text or "").strip()


class ScriptService:
    """Thread-safe 24/7 AI Cinema queue: instant viewer prompt preemption + curated 4-channel movie reel."""

    VALID_MODES = ("all", "scifi", "cute", "cinema")

    def __init__(self, mode: str = "all") -> None:
        self._lock = threading.Lock()
        self.mode: str = self._normalize_mode(mode)
        self._breaking: deque[BroadcastItem] = deque()
        self._normal: deque[BroadcastItem] = deque()
        # Stores up to the 5 most recently submitted viewer prompts in reverse chronological order (newest first!)
        self._recent_viewer: deque[dict[str, str]] = deque(maxlen=5)
        self._cursor: int = 0
        self.ticker_headlines: list[str] = []
        self._seed_initial()

    @classmethod
    def _normalize_mode(cls, mode: str) -> str:
        if mode in cls.VALID_MODES:
            return mode
        # Map legacy modes ('trilingual', 'zh', 'ja', 'en') cleanly to 'all'
        return "all"

    def _pool_for_mode(self) -> list[dict[str, str]]:
        # Once any viewer prompt has been submitted, loop ONLY the latest 5 viewer prompts in reverse order!
        if self._recent_viewer:
            return list(self._recent_viewer)
        if self.mode in CURATED_SCENES:
            return CURATED_SCENES[self.mode]
        # Interleave cute, scifi, cinema on cold start before first viewer prompt
        out: list[dict[str, str]] = []
        max_len = max(len(v) for v in CURATED_SCENES.values())
        for i in range(max_len):
            for k in ("cute", "scifi", "cinema"):
                bank = CURATED_SCENES[k]
                if i < len(bank):
                    out.append(bank[i])
        return out

    def recent_viewer_prompts(self) -> list[dict[str, str]]:
        with self._lock:
            return list(self._recent_viewer)

    def _seed_initial(self) -> None:
        self._refill_from_curated(count=8)
        self._rebuild_ticker()

    def set_mode(self, mode: str) -> str:
        norm = self._normalize_mode(mode)
        with self._lock:
            self.mode = norm
            self._normal.clear()
            self._refill_from_curated(count=8)
            self._rebuild_ticker()
        return norm

    def inject_breaking(
        self,
        text: str,
        lang: str = "auto",
        category: str = "🎬 观众导演",
        style: str = "cinema",
    ) -> list[BroadcastItem]:
        raw_full = (text or "").strip()
        if not raw_full:
            return []
        use_lang: Lang = lang if lang in ("zh", "en", "ja") else detect_lang(raw_full)
        cat_clean = _clean_text(category)[:26] or "🎬 观众导演"
        use_style = style if style in STYLE_HINTS else "cinema"

        # Allow multi-shot ONLY if user explicitly wrote '||' separator (up to 2 shots max for fairness)
        raw_shots = [s.strip() for s in raw_full.split("||") if s.strip()][:2] or [raw_full]
        items: list[BroadcastItem] = []
        for shot_txt in raw_shots:
            # Pass 100% raw prompt (including newlines & <d>...</d> tags) straight to H3!
            display_line = re.sub(r"\s+", " ", shot_txt).strip()[:140]
            items.append(
                BroadcastItem(
                    item_id=uuid.uuid4().hex[:10],
                    lang=use_lang,
                    line=display_line,
                    category=cat_clean,
                    breaking=True,
                    style=use_style,
                    h3_prompt=shot_txt,
                    source="viewer",
                )
            )
        with self._lock:
            for it in items:
                self._breaking.append(it)
                # Insert at index 0 (newest first); deduplicate if identical prompt was already in recent 5
                existing = [p for p in self._recent_viewer if p["prompt"] != it.h3_prompt]
                self._recent_viewer.clear()
                self._recent_viewer.append(
                    {
                        "category": f"🔁 最近点播 · {it.category}",
                        "lang": it.lang,
                        "title": it.line,
                        "prompt": it.h3_prompt,
                        "style": it.style,
                    }
                )
                for prev in existing:
                    if len(self._recent_viewer) < 5:
                        self._recent_viewer.append(prev)

            # Wipe all old normal queue items and refill strictly from the reverse-ordered last-5 viewer prompts!
            self._normal.clear()
            # Since index 0 (newest) is already in _breaking to air immediately, start normal loop at index 1!
            self._cursor = 1 if len(self._recent_viewer) > 1 else 0
            self._refill_from_curated(count=5)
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
                it = self._breaking.popleft()
                self._rebuild_ticker()
                return it
            if len(self._normal) < 4:
                self._refill_from_curated(count=6)
            it = self._normal.popleft()
            self._rebuild_ticker()
            return it

    def pop_normal_batch(self, max_n: int = 4) -> list[BroadcastItem]:
        with self._lock:
            if self._breaking:
                it = self._breaking.popleft()
                self._rebuild_ticker()
                return [it]
            if len(self._normal) < max_n:
                self._refill_from_curated(count=max_n + 2)
            batch: list[BroadcastItem] = []
            while self._normal and len(batch) < max_n:
                batch.append(self._normal.popleft())
            self._rebuild_ticker()
            return batch

    def peek_upcoming(self, limit: int = 10) -> list[dict]:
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

    def _refill_from_curated(self, count: int = 6) -> None:
        pool = self._pool_for_mode()
        is_viewer_loop = len(self._recent_viewer) > 0
        for _ in range(count):
            sc = pool[self._cursor % len(pool)]
            self._cursor += 1
            self._normal.append(
                BroadcastItem(
                    item_id=uuid.uuid4().hex[:10],
                    lang=sc["lang"],  # type: ignore[arg-type]
                    line=sc["title"],
                    category=sc["category"],
                    breaking=False,
                    style=sc.get("style", "cinema"),
                    h3_prompt=sc["prompt"],
                    source="viewer_loop" if is_viewer_loop else "cinema_reel",
                )
            )

    def _rebuild_ticker(self) -> None:
        lines: list[str] = []
        for it in list(self._breaking)[:5]:
            lines.append(f"⚡【{it.category}】{it.line}")
        for it in list(self._normal)[:6]:
            lines.append(f"🎬 {it.category}：{it.line}")
        self.ticker_headlines = lines

    def refresh_rss(self) -> int:
        # Legacy no-op endpoint compatibility
        return 0
