# -*- coding: utf-8 -*-
"""Zero-GPU Instant Multilingual T2VA Film & Foley Director (hot-reloadable at runtime!)."""
from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request

STYLE_CINEMA_MAP: dict[str, tuple[str, str]] = {
    "cinema": (
        "Live-action theatrical 35mm cinema look, rich natural lighting, shallow depth of field",
        "the camera slides forward 25 cm smoothly",
    ),
    "anime": (
        "2D Japanese theatrical anime film aesthetic, crisp hand-drawn key animation, vibrant Makoto Shinkai and Ufotable lighting",
        "the camera pushes in 25 cm dynamically",
    ),
    "funny": (
        "Live-action candid handheld video, sharp natural lighting, vivid comedic timing",
        "the camera holds a lively medium shot",
    ),
    "scifi": (
        "Epic IMAX sci-fi and fantasy blockbuster VFX cinema, dramatic volumetric lighting",
        "low-angle tracking shot gliding smoothly",
    ),
}

FOLEY_RULES: list[tuple[str, str, str]] = [
    (r"火锅|hotpot|锅|炒|烤|ramen|ラーメン|烧烤|吃|面", "Vigorous bubbling and sizzling of hot broth, clinking chopsticks and tableware, and appetizing kitchen steam.", "Playful warm acoustic notes."),
    (r"雨|雷|暴风|rain|storm|thunder|雨の|嵐", "Heavy rain pattering across wet ground, splashing puddles, and a deep distant rumble of thunder.", "Moody atmospheric synth pad."),
    (r"跑车|飙车|漂移|赛车|car|drift|supercar|車|ドリフト", "High-revving twin-turbo engine roar, screaming tires skidding across asphalt, and rushing wind.", "Driving dark synthwave bassline."),
    (r"剑|刀|武|侠|sword|katana|samurai|剣|刀|戦", "Sharp metallic blade ring echoing clearly, swift cloth whooshes, and rushing wind.", "Tense taiko drum and strings hit."),
    (r"龙|火|爆炸|魔法|dragon|fire|flame|explosion|炎|魔法", "Crisp whoosh of roaring flames, crackling embers, and dramatic fantasy air movement.", "Sweeping orchestral fantasy brass."),
    (r"猫|橘猫|喵|cat|kitten|猫|ネコ", "Cute expressive cat purrs and tiny paws tapping softly against surrounding ambient sounds.", "Whimsical pizzicato strings."),
    (r"狗|柴犬|金毛|汪|dog|shiba|puppy|犬|柴犬", "Happy dog panting, soft paw steps, and warm natural room or outdoor ambience.", "Light cheerful acoustic melody."),
    (r"地铁|公交|早高峰|subway|train|metro|電車|駅", "Rhythmic rumble of subway rails, gentle carriage sway, and muffled commuter crowd ambience.", "N/A"),
    (r"办公|键盘|加班|代码|office|keyboard|パソコン", "Rapid crisp clacking of mechanical keyboard switches, mouse clicks, and quiet office hum.", "N/A"),
    (r"海|鲸|水|潜|ocean|sea|whale|underwater|海|深海", "Deep resonant underwater currents, gentle bubbling water, and distant marine echoes.", "Ethereal ambient piano."),
    (r"太空|月球|宇航|飞船|moon|space|astronaut|宇宙|月面", "Subtle pressurized spacesuit breathing, low spacecraft hum, and crisp close-mic Foley.", "Wondrous sci-fi synth chord."),
]


def _translate_to_en(text: str) -> str:
    try:
        q = urllib.parse.quote(text)
        url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=en&dt=t&q={q}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=3.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        en = "".join(seg[0] for seg in data[0] if seg and seg[0]).strip()
        if en:
            return en
    except Exception:
        pass
    return text


def _extract_dialogue(raw: str) -> tuple[str, str | None]:
    """Extract quoted dialogue (“...”, "...", 「...」, or after 喊/说/道:) while keeping visual context."""
    patterns = [
        r'[“"「『]([^”"」』]{1,65})[”"」』]',
        r'(?:喊道|说道|大喊|大叫|说|喊|says|shouts|yells)[：:]\s*([^\n]{1,60})$',
    ]
    for pat in patterns:
        m = re.search(pat, raw, flags=re.I)
        if m:
            spoken = m.group(1).strip()
            # Keep visual action without raw quote clutter
            visual = (raw[: m.start()] + " " + raw[m.end() :]).strip(" ，,。：:；;")
            visual = re.sub(r"(?:大声)?(?:喊道|说道|大喊|大叫|委屈地说|叹气说|说|喊|says|shouts|言う|と叫ぶ)$", "", visual).strip(" ，,。")
            return (visual or raw), spoken
    return raw, None


def _detect_spoken_tag(text: str) -> tuple[str, str]:
    ja_kana = sum(1 for ch in text if "\u3040" <= ch <= "\u30ff")
    if ja_kana >= 2:
        return "Japanese", "an expressive vivid character voice"
    zh_cnt = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")
    if zh_cnt >= 1:
        return "Mandarin", "an expressive vivid character voice"
    return "English", "an expressive vivid character voice"


def direct_viewer_t2va(user_text: str, style: str = "cinema") -> str:
    """Turn ANY Chinese / Japanese / English viewer prompt into a sharp 55-word H3 T2VA screenplay in ~0.3s!"""
    visual_raw, spoken = _extract_dialogue(user_text)
    en_visual = _translate_to_en(visual_raw).rstrip(".!?")
    # Remove any accidental negative trigger words (H3 Iron Law #2)
    en_visual = re.sub(r"\b(no subtitles|no text|no captions|without)\b", "", en_visual, flags=re.I).strip()

    style_look, cam_move = STYLE_CINEMA_MAP.get(style, STYLE_CINEMA_MAP["cinema"])

    speech_clause = ""
    if spoken:
        lang_tag, voice_desc = _detect_spoken_tag(spoken)
        speech_clause = (
            f" Looking expressively with lively motion, the character with {voice_desc} (S1) says: "
            f"<d>[{lang_tag}] {spoken}</d>"
        )

    soundscape = "Crisp realistic close-up Foley sound effects and rich stereo environmental ambience matching every movement."
    music = "Subtle cinematic underscore."
    for rx, sfx, bgm in FOLEY_RULES:
        if re.search(rx, user_text, flags=re.I) or re.search(rx, en_visual, flags=re.I):
            soundscape = sfx
            music = bgm
            break

    return (
        f"integrated_multimodal_description: [Shot 1] {style_look}, medium cinematic shot, eye-level angle, "
        f"{cam_move}; {en_visual}, with detailed textures, expressive motion, and dynamic lighting.{speech_clause}\n\n"
        f"overall_soundscape: {soundscape}\n\n"
        f"non_diegetic_music: {music}"
    )
