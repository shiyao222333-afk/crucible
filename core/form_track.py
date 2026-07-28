"""Albedo (Lian Zhen) · 形式线流水线 (v0.4.0)

形式线(Track B)与内容线(讲了什么)正交，管"怎么讲的"：
  钩子 / 叙事结构 / 节奏 / 人设 / 修辞话术 / 可复制模板 / 情绪曲线(弱代理) / 说服包装强度。
对应研究 docs/RESEARCH-FORM-TRACK-2026-07-16。

分层（用户拍板：全做 / 所有类型 / 修辞合并到形式线 / 情绪弹幕代理）：
  FT0 节奏+时长分层（纯函数零成本）
  FT1 钩子类型+首句强度
  FT2 叙事结构分段（带时间戳+每节目的）
  FT3 人设（信任基石/视角/标签）
  FT4 修辞话术 22 种全检（带 span）→ 同时是验真线的"单一来源"（truth_track 消费其规则库）
  FT5 可复制模板（标题公式+骨架，机器可读供凝华未来消费）
  FT6 评论情感代理（馏析只爬原始评论，炼真实算；中文词典弱代理，诚实标 weak_signal）
  FT7 教程专属维度（仅教学类：知识脚手架/坑预判/演示比；复用 content_type 不增殖）
  G1 说服包装强度（persuasion_polish，反向喂验真）
  G2 形式分析保真自检（form_faithfulness，复用 NLI 思路，防 LLM 编结构）

OCR 跨模态、跨视频人设累积：列入路线图（字段预留，逻辑未做）。

设计铁律（沿用内容线/验真线）：
  - 确定性：call_llm_json temperature=0 + 固定 JSON schema 枚举
  - 全程 try/except 包裹每步，失败→安全默认续跑，绝不整条中断
  - 纯函数步骤（FT0/FT6）不调 LLM，零成本
"""
from __future__ import annotations

import re
from typing import Optional

from core.llm import call_llm_json
from core.models import FormTrack


# ───────────────────────────────────────────────────────────────────────────
# 修辞规则库（单一来源：truth_track 也 import 此库消费，避免重复维护正则）
# ───────────────────────────────────────────────────────────────────────────
# 绝对化骗局话术（与验真线历史 _RED_FLAGS 同源，现归形式线）
_RED_FLAGS = [
    ("zero_basis_income", re.compile(r"零基础.{0,8}月入\s*\d+\s*万|月入\s*\d+\s*万.{0,8}零基础|小白.{0,8}月入\s*\d+\s*万")),
    ("guarantee", re.compile(r"(保证.{0,4}(赚|回本|过)|百分百|稳赚|包过|包教包会|稳赚不赔|躺赚)")),
    ("quick_result", re.compile(r"(\d+(?:\.\d+)?)\s*(天|周)\s*(?:内|就|可|能|便|左右)*\s*(?:见效|学会|出单|回本|赚)")),
    ("miracle_claim", re.compile(r"(永动机|一夜暴富|轻松月入|被动收入.{0,6}(万|元)|睡后收入)")),
]
# 水词（无出处权威暗示）
_WEASEL = [
    re.compile(r"(研究|调查|数据|实验|统计)\s*(表明|显示|证明|发现)"),
    re.compile(r"(专家|学者|教授|医生|业内人士|内部)\s*(说|指出|认为|透露)"),
    re.compile(r"(大多数|很多人|不少人|众人|大家|网友)\s*(都|普遍)?\s*(说|认为|表示|同意)"),
    re.compile(r"(据说|听闻|听说|网上说|网传|传言|据传)"),
    re.compile(r"(科学|权威|官方)\s*(证明|认证|推荐|认可)"),
]
# 模糊语（低承诺、可赖账）
_HEDGE_STRONG = re.compile(r"(可能|也许|或许|大概|应该|估计|说不定|疑似|据说|传言|网传|大概率是|八成)")
_HEDGE_WEAK = re.compile(r"(比较|相对|往往|一般来说|通常|一定程度上|大致|基本上|多半|倾向于|差不多|还算)")

# 轻量中文数字归一化（"十万"→"10万"）
_CN_NUM = {
    "一": "1", "二": "2", "两": "2", "三": "3", "四": "4",
    "五": "5", "六": "6", "七": "7", "八": "8", "九": "9", "十": "10",
}


def _norm_cn(text: str) -> str:
    return "".join(_CN_NUM.get(ch, ch) for ch in text)


def apply_rhetoric_rules(quote: str, blob: str = "") -> tuple:
    """共享修辞规则库（单一来源）：返回 (red_flags:list, weasel:bool, hedge_level:int)。

    形式线 FT4 用其兜底捕获绝对化骗局话术；验真线 truth_track.detect_rhetoric
    直接 import 本函数消费（避免两边各维护一套正则）。
    """
    q = _norm_cn(quote or "")
    b = _norm_cn(blob or "")
    red_flags = []
    for label, pat in _RED_FLAGS:
        if pat.search(q) or pat.search(b):
            red_flags.append(label)
    weasel = any(p.search(q) for p in _WEASEL)
    lvl = 0
    if _HEDGE_STRONG.search(q):
        lvl = 2
    elif _HEDGE_WEAK.search(q):
        lvl = 1
    return red_flags, weasel, lvl


def _ts_to_sec(ts: str) -> float:
    if not ts:
        return 0.0
    m = re.match(r"(\d{1,2}):(\d{2})", ts)
    if not m:
        return 0.0
    return int(m.group(1)) * 60 + int(m.group(2))


def _sec_to_ts(sec: float) -> str:
    sec = int(round(sec))
    return f"{sec // 60:02d}:{sec % 60:02d}"


# ───────────────────────────────────────────────────────────────────────────
# FT0 节奏 + 时长分层（纯函数，零成本）
# ───────────────────────────────────────────────────────────────────────────
def analyze_pacing(subtitle_lines: list) -> dict:
    """从字幕时间戳算语速/停顿/时长分层 + 节奏拐点(纯函数零成本)。无字幕→全默认。"""
    subs = [s for s in (subtitle_lines or []) if isinstance(s, dict) and s.get("text")]
    if not subs:
        return {"speech_rate_wpm": 0.0, "pause_count": 0, "avg_pause_s": 0.0,
                "length_tier": "unknown", "duration_s": 0.0, "n_lines": 0, "rhythm_turns": []}
    subs_sorted = sorted(subs, key=lambda s: (s.get("start") or 0.0))
    total_chars = sum(len(s.get("text", "")) for s in subs_sorted)
    starts = [s.get("start") or 0.0 for s in subs_sorted]
    duration = max(starts) if starts else 0.0
    speech_rate = round(total_chars / (duration / 60.0), 1) if duration > 0 else 0.0
    # 停顿：相邻 start 间隔 > 3s 计为一次停顿
    gaps = [starts[i] - starts[i - 1] for i in range(1, len(starts))]
    pauses = [g for g in gaps if g > 3.0]
    avg_pause = round(sum(pauses) / len(pauses), 1) if pauses else 0.0
    # 时长分层
    if duration < 180:
        tier = "short"
    elif duration < 900:
        tier = "mid"
    else:
        tier = "long"
    # 节奏拐点（#268，纯函数）：每 30s 分桶算桶语速，相邻桶语速突变(≥80字/分)记拐点
    buckets = {}
    for s in subs_sorted:
        b = int((s.get("start") or 0.0) // 30)
        buckets[b] = buckets.get(b, 0) + len(s.get("text", ""))
    bucket_rates = []
    for b in sorted(buckets):
        lo = b * 30.0
        bucket_dur = min(30.0, max(0.0, duration - lo)) / 60.0
        rate = round(buckets[b] / bucket_dur, 1) if bucket_dur > 0 else 0.0
        bucket_rates.append((lo, rate))
    turns = []
    for i in range(1, len(bucket_rates)):
        prev_lo, prev_rate = bucket_rates[i - 1]
        lo, rate = bucket_rates[i]
        diff = rate - prev_rate
        if abs(diff) >= 80:
            turns.append({
                "t_sec": int(lo),
                "from_rate": prev_rate,
                "to_rate": rate,
                "direction": "faster" if diff > 0 else "slower",
            })
    return {
        "speech_rate_wpm": speech_rate,
        "pause_count": len(pauses),
        "avg_pause_s": avg_pause,
        "length_tier": tier,
        "duration_s": round(duration, 1),
        "n_lines": len(subs_sorted),
        "rhythm_turns": turns,
    }


# ───────────────────────────────────────────────────────────────────────────
# FT1 钩子类型 + 首句强度
# ───────────────────────────────────────────────────────────────────────────
_HOOK_SYSTEM = """你是视频钩子分析师。给定视频【前10秒】的字幕原文，判断开场钩子。
输出 JSON（不要解释）：
{
  "hook_type": "question|shock|statement|personal_story|contrarian|value_promise|curiosity_gap|other",
  "strength": 1-5 的整数（按"能否在前3秒摁住注意力"评，1弱5强）,
  "hook_text": "<必须取自给定前10秒字幕原文的某一句或拼接，逐字，不得编造>",
  "hook_pattern": "<可复用的开场模板类型,通用词不写产品名,如 '痛点提问→价值承诺'/'反常识断言→好奇'>",
  "mid_retention_hook": "<中段用什么钩子留住人,一句话,通用词>",
  "ending_cta": "<结尾号召动作,一句话,通用词>"
}
规则：hook_text 必须能在提供的字幕里找到（逐字或近义），严禁虚构；hook_pattern/mid_retention_hook/ending_cta 用通用词，不写具体产品名。"""


def extract_hook(subtitle_lines: list, title: str, llm_kwargs: dict = None) -> dict:
    subs = [s for s in (subtitle_lines or []) if isinstance(s, dict)]
    first10 = [s for s in subs if (s.get("start") or 0.0) <= 10.0]
    if not first10:
        first10 = subs[:3]
    if not first10:
        return {"hook_type": "", "strength": 0, "hook_text": "", "ts": ""}
    sub_text = "\n".join(f"[{s.get('ts', '')}] {s.get('text', '')}" for s in first10)
    user = f"视频标题：{title}\n\n前10秒字幕：\n{sub_text}"
    try:
        data = call_llm_json(
            [{"role": "system", "content": _HOOK_SYSTEM},
             {"role": "user", "content": user}],
            max_tokens=800, **(llm_kwargs or {}),
        )
        return {
            "hook_type": _str(data.get("hook_type")),
            "strength": _int(data.get("strength"), 0),
            "hook_text": _str(data.get("hook_text")),
            "hook_pattern": _str(data.get("hook_pattern")),
            "mid_retention_hook": _str(data.get("mid_retention_hook")),
            "ending_cta": _str(data.get("ending_cta")),
            "ts": first10[0].get("ts", ""),
        }
    except Exception:
        return {"hook_type": "", "strength": 0, "hook_text": "", "hook_pattern": "",
                "mid_retention_hook": "", "ending_cta": "", "ts": first10[0].get("ts", "")}


# ───────────────────────────────────────────────────────────────────────────
# FT2 叙事结构分段
# ───────────────────────────────────────────────────────────────────────────
_NARR_SYSTEM = """你是叙事结构分析师。给定字幕(带时间戳)，把视频切成 3-7 个叙事段落。
输出 JSON（不要解释）：
{
  "segments": [
    {"ts": "mm:ss（该段起始字幕的真实时间戳）", "title": "<段落标题>", "purpose": "<一句话说明这节在干嘛>", "function_role": "<本段功能角色,必须从受控词选一：value_promise(价值铺垫)/demo(演示实操)/result(成果展示)/cta(号召行动)/transition(转折衔接)/knowledge(知识讲解)/story(故事引入)/other>", "arc_note": "<本段如何衔接上下段/整体弧线,一句话>"},
    ...
  ]
}
规则：ts 必须取自真实字幕时间戳；段落按时间顺序；purpose 用大白话；function_role 用受控词(不写具体产品名)。"""


def segment_narrative(subtitle_lines: list, content_type: str, llm_kwargs: dict = None) -> list:
    subs = [s for s in (subtitle_lines or []) if isinstance(s, dict) and s.get("text")]
    if not subs:
        return []
    sub_text = "\n".join(f"[{s.get('ts', '')}] {s.get('text', '')}" for s in subs)
    ctype = content_type or "generic"
    user = f"内容类型：{ctype}\n\n字幕全文：\n{sub_text}"
    try:
        data = call_llm_json(
            [{"role": "system", "content": _NARR_SYSTEM},
             {"role": "user", "content": user}],
            max_tokens=1500, **(llm_kwargs or {}),
        )
        segs = []
        for i, s in enumerate(data.get("segments") or []):
            if not isinstance(s, dict):
                continue
            ts = _str(s.get("ts"))
            segs.append({
                "ts": ts,
                "title": _str(s.get("title")),
                "purpose": _str(s.get("purpose")),
                "function_role": _str(s.get("function_role")),
                "arc_note": _str(s.get("arc_note")),
            })
        return segs
    except Exception:
        return []


# ───────────────────────────────────────────────────────────────────────────
# FT3 人设
# ───────────────────────────────────────────────────────────────────────────
_PERSONA_SYSTEM = """你是人设分析师。给定视频字幕/标题，分析创作者人设。
输出 JSON（不要解释）：
{
  "trust_base": "<观众为什么信他：专业背书|亲身实战|第三方权威|情感共鸣|不明>",
  "perspective": "<视角：第一人称经验分享|客观评测|行业内部|旁观吐槽>",
  "tags": ["<人设标签1>", "<标签2>"],
  "archetype": "<人设原型,从受控词选一：expert(专家权威)/practitioner(实战派)/companion(陪伴者)/storyteller(讲故事者)/critic(吐槽避雷)/reviewer(客观评测)/unknown>"
}"""


def detect_persona(subtitle_lines: list, title: str, clean_text: str, llm_kwargs: dict = None) -> dict:
    sub_text = "\n".join(f"[{s.get('ts', '')}] {s.get('text', '')}"
                          for s in (subtitle_lines or []) if isinstance(s, dict))[:1500]
    user = f"标题：{title}\n\n字幕片段：\n{sub_text}\n\n全文片段：\n{(clean_text or '')[:800]}"
    try:
        data = call_llm_json(
            [{"role": "system", "content": _PERSONA_SYSTEM},
             {"role": "user", "content": user}],
            max_tokens=800, **(llm_kwargs or {}),
        )
        tags = data.get("tags") or []
        return {
            "trust_base": _str(data.get("trust_base")),
            "perspective": _str(data.get("perspective")),
            "tags": [_str(t) for t in tags if _str(t)],
            "archetype": _str(data.get("archetype")),
        }
    except Exception:
        return {"trust_base": "", "perspective": "", "tags": [], "archetype": ""}


# ───────────────────────────────────────────────────────────────────────────
# FT4 修辞话术 22 种全检（带 span）+ 规则兜底绝对化骗局话术
# ───────────────────────────────────────────────────────────────────────────
_RHETORIC_SYSTEM = """你是修辞话术分析师。给定字幕(带时间戳)，识别视频使用的说服/修辞技巧。
从常见技巧中选（可多条）：反问、排比、夸张、对比、故事化、权威引用、数据堆砌、
恐惧诉求、稀缺 urgency、从众、锚定、互惠、承诺一致、喜好、社会认同、类推、比喻、
情绪共鸣、身份认同、对立框架、设问、悬念。
输出 JSON（不要解释）：
{
  "devices": [
    {"type": "<技巧名>", "span_text": "<字幕里的原句>", "ts": "mm:ss（该句时间戳，无则空）", "why_effective": "<一句话认知原理:为什么这招有效,如'对比让观众自摆现在与更好'>", "layer": "<normal(正常说服)/scam(绝对化骗局话术)>"},
    ...
  ]
}
规则：span_text 必须取自字幕原文；ts 取自真实字幕时间戳；why_effective 讲认知原理(可学习)，layer 标 normal/scam。"""


def detect_rhetoric_devices(subtitle_lines: list, clean_text: str, llm_kwargs: dict = None) -> list:
    """检测修辞话术（形式特征），返回 list[{type, span_text, ts}]。

    含两层：① LLM 识别 22 种说服技巧（形式/表达维度）② 规则兜底捕获绝对化骗局话术
    （apply_rhetoric_rules，truth_track 也消费此规则库）。两者合并，单一来源。
    """
    devices = []
    # ② 规则兜底：绝对化骗局话术（从 clean_text 抽片段）
    blob = clean_text or ""
    for label, pat in _RED_FLAGS:
        m = pat.search(_norm_cn(blob))
        if m:
            span = m.group(0)
            # 取匹配前后各 12 字作为上下文片段
            start = max(0, m.start() - 12)
            end = min(len(blob), m.end() + 12)
            devices.append({"type": f"绝对化话术:{label}", "span_text": blob[start:end], "ts": ""})
    weasel = any(p.search(_norm_cn(blob)) for p in _WEASEL)
    if weasel:
        devices.append({"type": "水词(无出处权威暗示)", "span_text": "", "ts": ""})

    # ① LLM 识别 22 种说服技巧
    subs = [s for s in (subtitle_lines or []) if isinstance(s, dict) and s.get("text")]
    if subs:
        sub_text = "\n".join(f"[{s.get('ts', '')}] {s.get('text', '')}" for s in subs)
        user = f"字幕全文：\n{sub_text}"
        try:
            data = call_llm_json(
                [{"role": "system", "content": _RHETORIC_SYSTEM},
                 {"role": "user", "content": user}],
                max_tokens=1800, **(llm_kwargs or {}),
            )
            for d in (data.get("devices") or []):
                if not isinstance(d, dict):
                    continue
                t = _str(d.get("type"))
                if not t:
                    continue
                devices.append({
                    "type": t,
                    "span_text": _str(d.get("span_text")),
                    "ts": _str(d.get("ts")),
                    "why_effective": _str(d.get("why_effective")),
                    "layer": _str(d.get("layer")),
                })
        except Exception:
            pass
    return devices


# ───────────────────────────────────────────────────────────────────────────
# FT5 可复制模板（机器可读，供凝华未来消费）
# ───────────────────────────────────────────────────────────────────────────
_TEMPLATE_SYSTEM = """你是内容结构模板提取器。给定视频(标题+结构分段(已含功能角色)+人设)，产出"可复制骨架"
——让别人能照着这个结构做同类视频，且不依赖具体产品/工具名。
输出 JSON（不要解释）：
{
  "title_formula": "<标题公式,用通用词不写具体产品名,如 '数字+痛点+结果'>",
  "section_functions": ["<每段功能角色,与分段 function_role 同受控词: value_promise/demo/result/cta/transition/knowledge/story/other>"],
  "section_skeleton": [{"ts": "mm:ss（真实字幕时间戳）", "purpose": "<这节干嘛,大白话,去产品名>"}],
  "persona_tags": ["<可复用的人设标签,通用词>"]
}
规则：section_functions 必须与分段 function_role 一致(同一套受控词)；section_skeleton 的 ts 取真实字幕时间戳；机器可读，供下游自动生成视频脚本消费。"""


def build_reusable_template(title: str, segments: list, persona: dict, llm_kwargs: dict = None) -> dict:
    seg_text = "\n".join(
        f"[{s.get('ts', '')}] {s.get('title', '')}：{s.get('purpose', '')}（功能角色：{_str(s.get('function_role'))}）"
        for s in (segments or []))
    persona_tags = persona.get("tags") or [] if isinstance(persona, dict) else []
    user = f"标题：{title}\n\n结构分段：\n{seg_text}\n\n人设标签：{', '.join(persona_tags)}"
    try:
        data = call_llm_json(
            [{"role": "system", "content": _TEMPLATE_SYSTEM},
             {"role": "user", "content": user}],
            max_tokens=1200, **(llm_kwargs or {}),
        )
        skeleton = []
        for s in (data.get("section_skeleton") or []):
            if not isinstance(s, dict):
                continue
            skeleton.append({"ts": _str(s.get("ts")), "purpose": _str(s.get("purpose"))})
        sec_funcs = [_str(x) for x in (data.get("section_functions") or []) if _str(x)]
        return {
            "title_formula": _str(data.get("title_formula")),
            "section_functions": sec_funcs,
            "section_skeleton": skeleton,
            "persona_tags": [_str(t) for t in (data.get("persona_tags") or []) if _str(t)],
        }
    except Exception:
        return {"title_formula": "", "section_skeleton": [], "persona_tags": []}


# ───────────────────────────────────────────────────────────────────────────
# FT6 评论情感代理（决策②：馏析只爬原始评论，炼真实算；中文词典弱代理）
# ───────────────────────────────────────────────────────────────────────────
# AI 设计决策（非用户指令，待确认）：采用中文情感词典做 best-effort 三向分类
# （正向/负向/疑问/中性）+ 主导情绪 + 非中性样例。词典法为弱代理，非真实语义
# 情感模型；诚实标 weak_signal，仅作受众情绪反应参考，不冒充留存/真实性。
# 注：Nigredo 只爬原始评论（comments_top / comments_pinned），分析由炼真实算。
_POS_WORDS = (
    "赞", "支持", "喜欢", "谢谢", "感谢", "学到了", "收藏", "牛", "强", "棒", "有用",
    "认同", "共鸣", "感动", "厉害", "宝藏", "干货", "受教", "顶", "爱了", "绝了",
    "清晰", "通透", "醍醐", "涨知识", "太好了", "真不错", "好评", "nice", "666",
    "受益匪浅", "醍醐灌顶", "实用", "靠谱", "优质",
)
_NEG_WORDS = (
    "坑", "骗", "垃圾", "差评", "失望", "退款", "坑人", "割韭菜", "假", "错",
    "不行", "拉胯", "糊", "离谱", "劝退", "智商税", "坑爹", "翻车", "虚假",
    "忽悠", "误导", "糟", "烂", "雷", "踩雷", "退坑", "别买", "水", "敷衍",
    "标题党", "套路", "割韭菜",
)
_Q_MARKS = (
    "?", "？", "怎么", "如何", "为什么", "为啥", "求", "问", "不懂", "啥", "哪里",
    "怎样", "请问", "吗", "吗？", "吗?", "是不是", "有无", "有没有",
)


def _classify_comment(text: str) -> str:
    """best-effort 三向分类：疑问 > 负向 > 正向 > 中性（优先级避免疑问被正/负词淹没）。"""
    t = (text or "").lower()
    if any(q in t for q in _Q_MARKS):
        return "question"
    if any(w in t for w in _NEG_WORDS):
        return "negative"
    if any(w in t for w in _POS_WORDS):
        return "positive"
    return "neutral"


def analyze_comment_sentiment(comments_top: list, comments_pinned: list = None) -> dict:
    """FT6 评论情感代理（炼真实算，弱代理）。

    把高赞/置顶评论按中文情感词典分 正向/负向/疑问/中性，给分布、主导情绪与
    非中性样例。无评论→标 weak_signal+空。诚实声明：词典法弱代理，非真实语义模型。
    """
    comments_pinned = comments_pinned or []
    all_c = []
    for c in (comments_top or []):
        if isinstance(c, dict):
            all_c.append(_str(c.get("text")))
    for c in comments_pinned:
        if isinstance(c, dict):
            all_c.append(_str(c.get("text")))
    all_c = [t for t in all_c if t]
    if not all_c:
        return {"weak_signal": True, "n_comments": 0,
                "distribution": {}, "dominant": "", "samples": {},
                "note": "无评论数据，评论情感无法代理"}
    dist = {"positive": 0, "negative": 0, "question": 0, "neutral": 0}
    samples = {"positive": [], "negative": [], "question": []}
    for t in all_c:
        cat = _classify_comment(t)
        dist[cat] += 1
        if cat in samples and len(samples[cat]) < 3:
            samples[cat].append(t[:60])
    total = len(all_c)
    dominant = max(dist, key=dist.get) if total else ""
    return {
        "weak_signal": True,
        "n_comments": total,
        "distribution": dist,
        "dominant": dominant,
        "samples": samples,
        "note": "评论情感词典弱代理（非真实语义模型，仅受众情绪反应参考）",
    }


# ───────────────────────────────────────────────────────────────────────────
# FT7 教程专属维度（仅教学类：知识脚手架 / 坑预判 / 演示:讲解比）
# ───────────────────────────────────────────────────────────────────────────
# AI 设计决策（非用户指令，待确认）：仅当 content_type ∈ {tutorial, tool_review,
# knowledge} 时调用（复用现有 content_type，不增殖新轴）；非教学类返回 applicable=False
# 不跑 LLM、不渲染，避免浪费与污染。demo_explain_ratio 为弱估算(非逐秒精确)。
_TUTORIAL_SYSTEM = """你是教学视频结构分析师。给定字幕(带时间戳)与标题，评估"教程类内容"的教学完成度。
只有确实是教学/操作/知识讲解类才填下面字段；若内容不是教学类(如纯评测观点/娱乐叙事)，is_tutorial=false 且其余留空。
输出 JSON（不要解释）：
{
  "is_tutorial": true/false,
  "knowledge_scaffold": {
    "problem_defined": true/false,
    "prerequisites": true/false,
    "steps_broken": true/false,
    "verified_result": true/false,
    "transferable": true/false,
    "missing": ["<缺失的环节名,如 '前置条件'>"]
  },
  "pitfall_preemption": {
    "has_pitfall_warning": true/false,
    "examples": ["<预判的坑,如 '版本不匹配会报错'>"]
  },
  "demo_explain_ratio": {
    "demo_pct": 50,
    "explain_pct": 50,
    "note": "<估算依据一句话>"
  }
}
规则：仅教学类填实质内容；demo_explain_ratio 为弱估算(非逐秒精确)，诚实标估算。"""


def detect_tutorial_affordance(subtitle_lines: list, title: str, llm_kwargs: dict = None) -> dict:
    """FT7 教程专属维度（仅教学类）。

    评估知识脚手架完整性 / 是否提前讲坑 / 演示:讲解比估算。非教学类由调用方
    直接短路 applicable=False；本函数假定已确认是教学类内容（仍有 is_tutorial 兜底）。
    """
    subs = [s for s in (subtitle_lines or []) if isinstance(s, dict) and s.get("text")]
    if not subs:
        return {"applicable": True, "is_tutorial": False, "note": "无字幕，教程维度无法评估"}
    sub_text = "\n".join(f"[{s.get('ts', '')}] {s.get('text', '')}" for s in subs)
    user = f"标题：{title}\n\n字幕全文：\n{sub_text}"
    try:
        data = call_llm_json(
            [{"role": "system", "content": _TUTORIAL_SYSTEM},
             {"role": "user", "content": user}],
            max_tokens=900, **(llm_kwargs or {}),
        )
        return {
            "applicable": True,
            "is_tutorial": bool(data.get("is_tutorial")),
            "knowledge_scaffold": data.get("knowledge_scaffold") or {},
            "pitfall_preemption": data.get("pitfall_preemption") or {},
            "demo_explain_ratio": data.get("demo_explain_ratio") or {},
        }
    except Exception:
        return {"applicable": True, "is_tutorial": False, "note": "教程维度分析失败"}


# ───────────────────────────────────────────────────────────────────────────
# G1 说服包装强度（反向喂验真）
# ───────────────────────────────────────────────────────────────────────────
def persuasion_polish(rhetoric_devices: list, persona: dict) -> float:
    """修辞越丰富 + 人设权威感越强 → 包装强度越高(0-1)。
    高包装 + 弱证据 = 验真线应额外加疑（真相错觉防御）。
    """
    n_dev = len(rhetoric_devices or [])
    trust = (persona or {}).get("trust_base", "")
    if trust in ("专业背书", "第三方权威"):
        authority = 1.0
    elif trust in ("亲身实战",):
        authority = 0.5
    else:
        authority = 0.3
    score = min(1.0, n_dev / 8.0 * 0.6 + authority * 0.4)
    return round(score, 2)


# ───────────────────────────────────────────────────────────────────────────
# G2 形式分析保真自检（防 LLM 编结构/hook）
# 方案 A（2026-07-25）：复用 mDeBERTa-XNLI 蕴含判定（与 claims 验真同一判官、同一逻辑），
# 取代此前字符覆盖率法。覆盖率法仅测逐字重合，与「钩子允许近义改写」的契约冲突，且阈值为拍脑袋。
# NLI 在语义层判定，近义改写不会误杀；模型本地确定性、不飘；模型不可用→降级不误杀。
# ───────────────────────────────────────────────────────────────────────────
def _ts_to_sec(ts) -> Optional[float]:
    """把字幕时间戳解析成秒（容 '[00:01]'/'00:01'/'61' 等格式）。无法解析返回 None。"""
    if not ts:
        return None
    s = _str(ts)
    m = re.search(r"(\d{1,2}):(\d{2})", s)
    if m:
        return int(m.group(1)) * 60 + int(m.group(2))
    m2 = re.search(r"(\d+)", s)
    if m2:
        return float(m2.group(1))
    return None


def _build_faith_premise(subtitle_lines: list, window_sec: int = 12) -> str:
    """构造 G2 保真自检的证据语料：优先取「前 window_sec 秒」字幕（FT1 钩子来自前 10 秒），

    不足 2 条则退回全量字幕，避免窗口过窄导致模型无依据可判（宁漏不误杀）。
    """
    subs = [s for s in (subtitle_lines or []) if isinstance(s, dict) and _str(s.get("text", "")).strip()]
    if not subs:
        return ""
    windowed = [s for s in subs if (_ts_to_sec(s.get("ts")) or 0) <= window_sec]
    use = windowed if len(windowed) >= 2 else subs
    return "\n".join(f"[{_str(s.get('ts', ''))}] {_str(s.get('text', ''))}" for s in use)


def form_faithfulness(hook: dict, segments: list, subtitle_lines: list) -> dict:
    """G2 形式保真自检：钩子是否被字幕原文支撑（防 LLM 编结构），复用 mDeBERTa-XNLI 蕴含判定。

    与 claims 验真（minicheck_verify.verify_claims）同一判官、同一逻辑：
      premise = 前 ~12 秒字幕（钩子来源），hypothesis = hook_text，
      entailment(被字幕支持) → 有据；contradiction / neutral(字幕无依据) → 未锚定（标出）。
    钩子契约允许「逐字或近义」，NLI 在语义层判定，不吃字面，故近义改写不会误杀。
    段落 ts 另做数字归一化比对（结构性检查，不需要 NLI）。
    nli_entail 返回 None 有两种不同根因，必须区分（否则会误报「模型未加载」式降级）：
      - 模型未加载 / 推理失败 → method="nli_unavailable"（真降级，宁漏不误杀）
      - 钩子有文本但首段字幕无可用依据文本（premise 为空）→ method="nli_no_premise"（非模型问题、非降级，仅无从核查）
    无字幕 → checked=0。
    """
    from core.minicheck_verify import nli_entail  # 延迟导入，无 torch 时仍可不崩
    subs = [s for s in (subtitle_lines or []) if isinstance(s, dict)]
    if not subs:
        return {"checked": 0, "ungrounded": [], "method": "no_subtitles", "nli_checked": False}
    ungrounded = []
    hook_text = _str((hook or {}).get("hook_text", ""))
    nli_checked = False
    if hook_text:
        premise = _build_faith_premise(subs)
        if premise:
            r = nli_entail(premise, hook_text)
            if r is not None:
                nli_checked = True
                if r["label"] != "supported":
                    ungrounded.append({
                        "what": "hook_text", "text": hook_text,
                        "nli": {"label": r["label"], "ent": r["ent"], "con": r["con"], "neu": r["neu"]},
                    })
                method = "nli_entail"
            else:
                # nli_entail 返回 None：模型未加载 / 推理失败（真降级），不是「无依据可查」
                method = "nli_unavailable"
        else:
            # 钩子有文本，但首段字幕无任何可用依据文本 → 无从核查（非模型问题、非降级）
            method = "nli_no_premise"
    else:
        method = "segment_only"
    # 段落 ts 结构性核对（保留，数字归一化容格式差）
    subs_blob = "\n".join(f"[{s.get('ts', '')}] {s.get('text', '')}" for s in subs)
    subs_norm = "".join(ch for ch in subs_blob if ch.isalnum())
    for seg in (segments or []):
        ts = _str((seg or {}).get("ts", ""))
        if not ts:
            continue
        ts_norm = "".join(ch for ch in ts if ch.isdigit())
        if not ts_norm or ts_norm not in subs_norm:
            ungrounded.append({"what": "segment_ts", "text": ts})
    checked = (1 if hook_text else 0) + len(segments or [])
    return {"checked": checked, "ungrounded": ungrounded, "method": method, "nli_checked": nli_checked}


# ───────────────────────────────────────────────────────────────────────────
# 表达力评分（三轴结论卡用）
# ───────────────────────────────────────────────────────────────────────────
def _compute_form_score(hook: dict, segments: list, persona: dict, pacing: dict) -> float:
    score = 0.0
    strength = (hook or {}).get("strength", 0) or 0
    score += min(strength, 5) / 5.0 * 0.3          # 钩子强度 30%
    if len(segments or []) >= 3:
        score += 0.3                                 # 结构完整 30%
    elif len(segments or []) > 0:
        score += 0.15
    if (persona or {}).get("trust_base"):
        score += 0.2                                 # 人设清晰 20%
    tier = (pacing or {}).get("length_tier", "")
    if tier in ("short", "mid", "long"):
        score += 0.2                                 # 有效节奏数据 20%
    return round(min(1.0, score), 2)


# ───────────────────────────────────────────────────────────────────────────
# 格式签名（分析①：可比较/可聚类的通用词指纹，非散文）
# ───────────────────────────────────────────────────────────────────────────
# AI 设计决策（非用户指令，待确认）：以下受控词表把形式轴归一为通用词（不写产品名），
# 使不同视频的签名可比较/可聚类。segment_functions 的通用角色提取为 best-effort 关键词
# 映射，精准提取（功能角色化、去产品名）留 #259/#260；persona_archetype 精修留 #272。
_HOOK_TYPES = {
    "question", "shock", "statement", "personal_story",
    "contrarian", "value_promise", "curiosity_gap", "other",
}
_SEGMENT_ROLE_KEYWORDS = [
    ("value_promise", ("价值", "痛点", "为什么", "好处", "优势", "能", "解决")),
    ("demo", ("演示", "实操", "步骤", "怎么", "如何", "配置", "安装", "部署", "写", "做", "操作")),
    ("result", ("成果", "效果", "展示", "跑通", "实测", "完成", "出来", "对比图")),
    ("cta", ("关注", "点赞", "订阅", "去看", "下载", "源码", "链接", "记得", "后台", "评论区")),
    ("transition", ("接下来", "然后", "再说", "回到", "不过", "但是", "另一方面")),
    ("knowledge", ("原理", "概念", "知识点", "解释", "是什么", "讲讲", "底层")),
    ("story", ("我", "当时", "有一次", "经历", "故事", "那会儿")),
]
_SEGMENT_ROLES = {r for r, _ in _SEGMENT_ROLE_KEYWORDS} | {"other"}
_PERSONA_ARCHETYPE_KEYWORDS = {
    "expert": ("专家", "专业", "教程", "官方", "背书", "系统"),
    "practitioner": ("实战", "亲身", "踩坑", "经验", "我做了", "我自己"),
    "companion": ("陪伴", "一起", "咱们", "朋友", "小伙伴"),
    "storyteller": ("故事", "经历", "我当时", "那次"),
    "critic": ("吐槽", "避雷", "劝退", "别", "坑", "翻车"),
    "reviewer": ("评测", "横评", "对比", "客观", "中立"),
}
_PERSONA_ARCHETYPES = set(_PERSONA_ARCHETYPE_KEYWORDS.keys()) | {"unknown"}
_RHYTHM_TYPES = {"fast_dense", "steady", "slow_deliberate", "unknown"}
_TRANSCRIPT_SOURCES = {"cc", "ai", "whisper", "unknown"}


def _infer_segment_role(text: str) -> str:
    """best-effort 关键词→通用功能角色；无命中→other。精修留 #259/#260。"""
    t = (text or "").lower()
    for role, kws in _SEGMENT_ROLE_KEYWORDS:
        if any(kw in t for kw in kws):
            return role
    return "other"


def _infer_persona_archetype(persona: dict) -> str:
    """best-effort：trust_base/perspective/tags→人设原型。精修留 #272。"""
    p = persona or {}
    blob = " ".join([
        _str(p.get("trust_base")), _str(p.get("perspective")),
        *[_str(t) for t in (p.get("tags") or [])],
    ]).lower()
    best, best_hits = "unknown", 0
    for arch, kws in _PERSONA_ARCHETYPE_KEYWORDS.items():
        hits = sum(1 for kw in kws if kw in blob)
        if hits > best_hits:
            best, best_hits = arch, hits
    return best


def _infer_rhythm_type(pacing: dict) -> str:
    """由语速/停顿推节奏型（受控词表）。无数据→unknown。"""
    p = pacing or {}
    wpm = p.get("speech_rate_wpm") or 0
    pauses = p.get("pause_count") or 0
    if not wpm:
        return "unknown"
    if wpm >= 220 and pauses <= 3:
        return "fast_dense"
    if wpm <= 130 or pauses >= 8:
        return "slow_deliberate"
    return "steady"


def _build_platform_signals(engagement: dict) -> dict:
    """#269：把 B站互动指标蒸馏为平台信号维度（格式签名的 platform_signals 层）。

    仅搬运非 null 的客观计数/比率，不重算（Nigredo 已算好百分比，避免漂移）。
    这些是「平台信号」维度的天然聚类字段——不同视频可横向对比互动结构。
    AI 设计决策（非用户指令，待确认）：仅收 B站已知字段，其他平台未来加映射即可。
    """
    if not engagement:
        return {}
    ps = {}
    for k in ("view_count", "like_count", "coin_count", "favorite_count",
              "share_count", "comment_count", "danmaku_count"):
        v = engagement.get(k)
        if v is not None:
            ps[k] = v
    for k in ("like_rate", "favorite_rate", "coin_rate"):
        v = engagement.get(k)
        if v is not None:
            ps[k] = v
    return ps


def build_format_signature(
    hook: dict, segments: list, persona: dict,
    devices: list, pacing: dict, transcript_source: str = "",
    engagement: dict = None,
) -> dict:
    """分析①+②：把形式轴蒸馏成可比较/可聚类的「格式签名」。

    通用词、不写产品名；各槽受控词表（见模块顶部 *_VALUES）。签名拆为两层：
      - generic_form：跨内容适用的通用形式（钩子/结构/修辞/人设/节奏），小红书笔记与
        B站教程可共享同一套，是 FT5/FT2/FT1/FT4/FT3 的统一落点（盒子）；
      - platform_signals：B站专属信号块（互动计数/比率），#269 填充（来源 signals.engagement）。
    各 FT 维度的精准生成由 #259-262/#272 填槽精进。
    AI 设计决策（非用户指令，待确认）：segment_functions/persona_archetype 的提取为
    best-effort 关键词映射，后续任务会替换为更准的 LLM/规则识别。
    """
    hook_type = _str(hook.get("hook_type"))
    if hook_type not in _HOOK_TYPES:
        hook_type = "other"
    hook_pattern = _str(hook.get("hook_pattern"))
    seg_funcs = []
    for s in (segments or []):
        if not isinstance(s, dict):
            continue
        role = _str(s.get("function_role"))
        if role not in _SEGMENT_ROLES:
            # AI 设计决策（非用户指令）：LLM 未给受控角色时回退关键词映射（best-effort）
            role = _infer_segment_role(f"{_str(s.get('title'))} {_str(s.get('purpose'))}")
        seg_funcs.append(role)
    rhetoric = sorted({_str(d.get("type")) for d in (devices or []) if _str(d.get("type"))})
    arch = _str(persona.get("archetype"))
    if arch not in _PERSONA_ARCHETYPES:
        # AI 设计决策（非用户指令）：LLM 未给原型时回退关键词映射（best-effort）
        arch = _infer_persona_archetype(persona)
    rhythm = _infer_rhythm_type(pacing)
    src = _str(transcript_source)
    if src not in _TRANSCRIPT_SOURCES:
        src = "unknown"
    platform_signals = _build_platform_signals(engagement)
    # AI 设计决策（非用户指令，待确认）：拆为「通用形式」(跨内容适用，可复用)
    # 与「平台信号」(B站专属互动信号，#269 填充)。transcript_source 为中性可靠标记，留顶层。
    return {
        "generic_form": {
            "hook_type": hook_type,
            "hook_pattern": hook_pattern,
            "segment_count": len(segments or []),
            "segment_functions": seg_funcs,
            "rhetoric": rhetoric,
            "persona_archetype": arch,
            "rhythm_type": rhythm,
            "rhythm_turns": [
                {"t_sec": _int(t.get("t_sec"), 0), "direction": _str(t.get("direction"))}
                for t in (pacing.get("rhythm_turns") or []) if isinstance(t, dict)
            ],
        },
        "platform_signals": platform_signals,   # #269：B站互动计数/比率信号
        "transcript_source": src,
    }


# ───────────────────────────────────────────────────────────────────────────
# 编排入口
# ───────────────────────────────────────────────────────────────────────────
def _run_form_track(
    inp,
    *,
    subtitle_lines: list = None,
    clean_text: str = "",
    key_sentences: list = None,
    content_type: str = "",
    llm_kwargs: dict = None,
) -> dict:
    """形式线主流程（所有视频类型通用）。

    参数：
      subtitle_lines: 字幕原文（FT0/FT1/FT2/FT4 锚定用；无则部分步骤降级）
      clean_text: 净化后全文（FT4 规则兜底话术）
      key_sentences: 内容线关键原话（预留，当前未用）
      content_type: 内容类型（FT2 分段策略参考）
    返回 FormTrack 字段对应的 dict。整体不抛。
    """
    subtitle_lines = subtitle_lines or []
    pacing = analyze_pacing(subtitle_lines)
    hook = extract_hook(subtitle_lines, getattr(inp, "title", "") or "", llm_kwargs)
    segments = segment_narrative(subtitle_lines, content_type, llm_kwargs)
    persona = detect_persona(subtitle_lines, getattr(inp, "title", "") or "", clean_text, llm_kwargs)
    devices = detect_rhetoric_devices(subtitle_lines, clean_text, llm_kwargs)
    template = build_reusable_template(getattr(inp, "title", "") or "", segments, persona, llm_kwargs)
    # 决策②：评论情感由炼真实算（馏析只爬原始评论，不分析）
    emotion = analyze_comment_sentiment(
        getattr(inp, "comments_top", []) or [],
        getattr(inp, "comments_pinned", []) or [],
    )
    polish = persuasion_polish(devices, persona)
    faith = form_faithfulness(hook, segments, subtitle_lines)
    form_score = _compute_form_score(hook, segments, persona, pacing)
    transcript_source = getattr(inp, "subtitle_source", "") or ""
    engagement = (getattr(inp, "signals", {}) or {}).get("engagement") or {}
    sig = build_format_signature(hook, segments, persona, devices, pacing, transcript_source, engagement)
    # #270 教程专属维度：仅教学相关类型跑(复用现有 content_type，不增殖新轴)
    _TUTORIAL_CT = {"tutorial", "tool_review", "knowledge"}
    if content_type in _TUTORIAL_CT:
        tut = detect_tutorial_affordance(subtitle_lines, getattr(inp, "title", "") or "", llm_kwargs)
    else:
        tut = {"applicable": False, "note": "非教学类内容，跳过教程专属分析"}
    return {
        "pacing": pacing,
        "hook": hook,
        "narrative_segments": segments,
        "persona": persona,
        "rhetoric_devices": devices,
        "reusable_template": template,
        "emotion_proxy": emotion,
        "persuasion_polish": polish,
        "form_faithfulness": faith,
        "form_score": form_score,
        "format_signature": sig,
        "tutorial_affordance": tut,
    }


# ── 小工具 ──
def _str(v) -> str:
    if v is None:
        return ""
    if isinstance(v, str):
        return v.strip()
    return str(v).strip()


def _int(v, default):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default
