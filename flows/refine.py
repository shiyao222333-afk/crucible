"""Albedo (Lian Zhen) · 流水线编排 (v0.2.0 切片 A 收口)

refine() 是 v0.2.0 的完整对外入口，串联：
  C2 净化      purify()
  #690 数值自洽 check_numeric_consistency() → hint（注入真实性 Prompt）
  C3 真实性     assess_truthfulness()（hint 辅助；失败时降级 suspect，不阻断）
  #691 变现     assess_monetization()（护栏：related 仅标注，不因此判假）
  A0 摘要       summarize_content()
  A1 优点       analyze_merits()
  A2 结构       analyze_structure()
  A3 溯源       build_provenance()
  A4 报告       render_report() → 写入 out.report
组装完整 RefinedKnowledgeObject 返回。

AI 设计决策（A5，非用户指令，待确认）：
  - 全程 try/except 包裹每步 LLM，失败→安全默认续跑，绝不整条中断
  - assess.py（C3 数值 / 变现 / 真实性）v0.2.0 作为 MVP 占位，验真结论改由 truth_track 证据链推导（§6.2，取代自由 LLM）
  - 顺序：purify → 数值 hint → assess → A0 → A1 → A2 → A3 → A4
"""
from __future__ import annotations

from typing import Optional

from core.models import (
    AlbedoInput,
    RefinedKnowledgeObject,
    FormTrack,
    Quality,
    Truthfulness,
    Monetization,
    Status,
)
from core.verdict import compute_verdict
from core.purify import purify
from core.assess import (
    assess_truthfulness,
    check_numeric_consistency,
    assess_monetization,
)
from core.summary import summarize_content
from core.merit import analyze_merits
from core.structure import analyze_structure
from core.provenance import build_provenance
from core.report import render_report
from core.classify import classify_content
from core.content_track import (
    extract_key_sentences,
    build_highlight_blocks,
    extract_by_type,
)
from core.grounding import check_grounding
from core.truth_track import _run_truth_track
from core.form_track import _run_form_track
from core.claim_cache import load_claim_cache, compute_form_sig  # CE4 缓存：复查复用冻结的 form_track（v0.4.6.1）；compute_form_sig 防缓存掩盖新信号（v0.4.9 ①②）
from core.judgment import judge_document  # §6.2 证据链判定（取代 assess 自由 LLM label）


# 维度① 真实性 label → 入库 status 映射
_LABEL_TO_STATUS = {
    "true": Status.ACCEPTED.value,
    "suspect": Status.SUSPECT.value,
    "false": Status.REJECTED.value,
}


def _build_context(inp: AlbedoInput) -> dict:
    """从 AlbedoInput 抽取评估上下文（平台 / 作者 / 标题），注入真实性 Prompt。

    平台信息优先取 signals.platform（Nigredo 归一化信号包），缺省标「未知」。
    """
    signals = inp.signals or {}
    return {
        "platform": signals.get("platform") or "未知",
        "up_name": inp.up_name or "未知",
        "title": inp.title or "未知",
    }


def _context_str(inp: AlbedoInput) -> str:
    """可读上下文字符串，传给 A0/A1/A2（它们接受 str 补充背景）。

    缺失字段自动省略，避免向模型喂无意义占位。
    """
    signals = inp.signals or {}
    parts = []
    platform = signals.get("platform")
    if platform:
        parts.append(f"来源平台：{platform}")
    if inp.up_name:
        parts.append(f"作者：{inp.up_name}")
    if inp.title:
        parts.append(f"标题：{inp.title}")
    return "；".join(parts)


def refine(
    inp: AlbedoInput,
    *,
    llm_kwargs: Optional[dict] = None,
    cache_enabled: bool = True,
) -> RefinedKnowledgeObject:
    """认知精炼主入口：净化 + 多维评估 + 摘要/优点/结构/溯源 + 报告组装。

    参数:
      inp:        对齐 Nigredo 的生料对象（text / text_type / 上下文信号）
      llm_kwargs: 可选透传 base_url / api_key / model 给 LLM（便于测试或本机指定 key）
                  不传则走 llm.py 的环境变量约定（KB_LLM_*，自动读 .env）

    返回:
      完整 RefinedKnowledgeObject（含 report 字段，即对外主交付物）
    """
    llm_kwargs = llm_kwargs or {}

    # ── C2 净化（仅规整，保留卖课话术作为真实性证据）──
    clean_text = purify(inp.text, inp.text_type)

    # ── #690 数值自洽预检 → 生成 hint（注入真实性 Prompt）──
    num_check = check_numeric_consistency(clean_text)
    numeric_hint = num_check.summary

    # ── C3 真实性评估（LLM 单源；hint 作为补充证据；失败降级 suspect 不阻断）──
    try:
        truthfulness = assess_truthfulness(
            clean_text,
            context=_build_context(inp),
            numeric_hint=numeric_hint,
            **llm_kwargs,
        )
    except Exception:
        truthfulness = Truthfulness(
            label="suspect",
            score=50,
            reasoning="（真实性评估未能生成，已降级为存疑）",
            evidence_grade="L1",
        )

    # ── #691 变现检测（护栏：related 仅标注，不因此判假）──
    try:
        monetization = assess_monetization(clean_text)
    except Exception:
        monetization = Monetization(related=False)

    # ── 内容线默认（字幕未结构化时走通用路径）──
    content_type = ""
    key_sentences = []
    content_extract = {}
    highlight_blocks = []
    grounding = {}
    ct = None  # 内容线结果（B 任务：进缓存复用）
    # ── 提前加载缓存（B 任务：内容萃取也进缓存复用，须早于内容线）──
    _vid = getattr(inp, "video_id", "") or ""
    _cache_blob = load_claim_cache(_vid) if (cache_enabled and _vid) else None
    _cached_ct = _cache_blob.get("content_track") if isinstance(_cache_blob, dict) else None
    use_content_track = (inp.text_type == "subtitle" and bool(inp.subtitle_lines))
    if use_content_track:
        # 字幕输入 → 内容线：分类 / 关键句+摘要 / 高光块 / 按类型萃取 / 保真自检
        # 缓存命中复用冻结的内容萃取结果，根治干货度/摘要/关键原话轮间漂移（B 任务 #161）
        ct = _cached_ct if _cached_ct else _run_content_track(inp, llm_kwargs)
        summary = ct["summary"]
        merits = {}  # 内容线不单独产 merits，优点已融入各类型萃取
        content_type = ct["content_type"]
        key_sentences = ct["key_sentences"]
        content_extract = ct["content_extract"]
        highlight_blocks = ct["highlight_blocks"]
        grounding = ct["grounding"]
        # sop/outline 字段映射（旧报告路径兼容；内容线报告优先读 content_extract）
        if content_type == "tutorial" and isinstance(content_extract, dict):
            sop = {k: v for k, v in content_extract.items()
                   if k not in ("kind", "_meta", "migration_cost", "differentiation")}
            structure_type = "sop"
            outline = {}
        elif content_type == "narrative" and isinstance(content_extract, dict):
            outline = {k: v for k, v in content_extract.items() if k not in ("kind", "_meta")}
            structure_type = "narrative"
            sop = {}
        else:
            sop = {}
            outline = {}
            structure_type = content_type or ""
    else:
        # ── 旧通用路径 A0/A1/A2（非字幕输入）──
        ctx_str = _context_str(inp)
        summary = summarize_content(clean_text, ctx_str)

        # ── A1 优点（内部已降级，不抛）──
        merits = analyze_merits(clean_text, ctx_str)

        # ── A2 结构（内部已降级，不抛）──
        structure = analyze_structure(clean_text, ctx_str)
        structure_type = structure.get("structure_type", "") or ""
        sop = structure.get("sop") or {}
        outline = structure.get("outline") or {}

    # ── 形式线（v0.4.0, Track B）：管"怎么讲的"（钩子/结构/节奏/人设/修辞/模板）──
    # 缓存命中时跳过 _run_form_track，复用冻结的 form_track（含 persuasion_polish），
    # 避免 LLM 形式线方差导致信任分(trust_score)在复查时微抖（v0.4.6.1 修复）。
    # v0.4.9 修复 ①②：命中且 form_sig 一致才复用冻结的 form_track；否则（评论/来源/
    # 互动信号变化）重算，避免「旧快照掩盖新评论/转录来源」导致 FT6 情感空、来源不展示。
    _cache_form_sig = _cache_blob.get("form_sig") if isinstance(_cache_blob, dict) else None
    if (isinstance(_cache_blob, dict) and _cache_blob.get("form_track") is not None
            and _cache_form_sig == compute_form_sig(inp)):
        ft = _cache_blob["form_track"]
    else:
        ft = _run_form_track(
            inp, subtitle_lines=inp.subtitle_lines, clean_text=clean_text,
            key_sentences=key_sentences, content_type=content_type, llm_kwargs=llm_kwargs,
        )
    ft = {k: v for k, v in ft.items() if k in FormTrack.__dataclass_fields__}
    form_track = FormTrack(**ft)
    form_score = ft.get("form_score", 0.0)

    # ── 验真环节（v0.3.0）：逐条断言验真（Layer0.5 防瞎编 + Layer1 不联网快筛；
    #    Layer2 联网深验 MiniCheck 沙箱标 unverified，待本机部署启用）──
    tt = _run_truth_track(
        inp, key_sentences=key_sentences, subtitle_lines=inp.subtitle_lines,
        clean_text=clean_text, llm_kwargs=llm_kwargs,
        persuasion_polish=ft.get("persuasion_polish", 0.0),
        video_id=_vid,
        cache_enabled=cache_enabled,
        form_track=ft,
        content_track=ct,
    )
    claim_verifications = tt["claims"]
    truth_track = tt["truth_track"]

    # ── §6.2 判定方法论重做：用证据链(D-S融合)推导 truth_label，取代 assess 自由 LLM ──
    # assess.py 退为"参考"（数值/变现/启发式评分），判定结论改由确定性证据链给出，
    # 根治"同输入三轮翻盘 suspect/suspect/true"。
    try:
        dv = judge_document(
            claim_verifications,
            persuasion_polish=ft.get("persuasion_polish", 0.0),
        )
        truthfulness.label = dv.truth_label
        truthfulness.score = int(dv.confidence * 100)
        truthfulness.reasoning = dv.reasoning
        truthfulness.evidence_grade = "L4" if dv.layer2_active else "L1"
        truthfulness.verification_level = dv.verification_level
    except Exception:
        # 判定模块异常不阻断，回退 assess 的降级结果
        pass

    # ── §2.6 单一信任出口：整合算法推导 0-5 信任分 + epistemic_status + severity ──
    # 取代旧 truth_track.aggregate 的 0-1 散分 + truthfulness.label 双源（🔴B2 已废弃）。
    v = compute_verdict(
        claim_verifications,
        truthfulness,
        ft.get("persuasion_polish", 0.0),
        ctx={
            # T6：抽取稳定性从 truth_track 接入公式（→ 不确定性，治伪稳定）
            "self_consistency": truth_track.get("self_consistency", 1.0),
            "doc_grade": truthfulness.evidence_grade,
            # T7：B站弱先验信号（馏析已采 frontmatter，极小权重护栏）
            "platform": {
                "completion_rate": (inp.play_analysis or {}).get("completion_rate"),
                "like_rate": ((inp.signals or {}).get("engagement") or {}).get("like_rate"),
            },
        },
    )

    # ── A3 溯源（纯函数，缺字段留空不抛）──
    provenance = build_provenance(inp)

    # ── 由真实性 label 推入库 status ──
    # 仅当判定为「真(accepted)」但验真检出矛盾/话术信号(alert/warn)时，保守下调为存疑；
    # 已判「假(rejected)」不被反向降级（保持 rejected 结论）。
    status = _LABEL_TO_STATUS.get(truthfulness.label, Status.SUSPECT.value)
    if status == Status.ACCEPTED.value and v["severity"] in ("alert", "warn"):
        status = Status.SUSPECT.value

    # ── 组装完整精炼对象（v0.2.0 字段全填；copywriting/structure/logic 留默认 DimensionScore）──
    out = RefinedKnowledgeObject(
        input_ref=inp,
        clean_text=clean_text,
        summary=summary,
        quality=Quality(truthfulness=truthfulness),
        merits=merits,
        sop=sop,
        structure_type=structure_type,
        outline=outline,
        provenance=provenance,
        status=status,
        monetization=monetization,
        content_type=content_type,
        key_sentences=key_sentences,
        content_extract=content_extract,
        highlight_blocks=highlight_blocks,
        grounding=grounding,
        claim_verifications=claim_verifications,
        truth_track=truth_track,
        form_track=form_track,
        form_score=form_score,
        trust_score=v["trust_score"],   # §2.6 整合算法产出（0-5 单档，取代旧 FPF 0-1）
        verdict=v,                      # compute_verdict 结果，frontmatter 与报告结论卡同源
    )

    # ── A4 报告渲染（纯逻辑，不抛；失败兜底占位）──
    try:
        out.report = render_report(out, inp)
    except Exception:
        out.report = "（报告渲染未能生成）"

    return out


def _run_content_track(inp: AlbedoInput, llm_kwargs: dict) -> dict:
    """内容线主流程（字幕输入）：分类 → 关键句+摘要 → 高光块 → 按类型萃取 → 保真自检。

    每步独立 try/except 降级（已在各子模块内），整体不抛。
    """
    cls = classify_content(
        inp.title, inp.subtitle_lines, inp.ai_conclusion, llm_kwargs
    )
    content_type = cls["structure"]
    intent = cls["intent"]
    monetization = cls["monetization"]
    ks = extract_key_sentences(
        inp.subtitle_lines, inp.title, inp.ai_conclusion, llm_kwargs
    )
    key_sentences = ks.get("key_sentences", [])
    summary = ks.get("summary", {})
    highlight_blocks = build_highlight_blocks(
        inp.highlights, inp.subtitle_lines, inp.danmaku,
        inp.comments_top, inp.comments_pinned, window=15,
    )
    content_extract = extract_by_type(
        content_type, key_sentences, summary, highlight_blocks,
        inp.title, inp.ai_conclusion, llm_kwargs,
        inp.subtitle_lines, intent=intent, monetization=monetization,
    )
    grounding = check_grounding(
        summary.get("bullets", []), inp.subtitle_lines, llm_kwargs
    )
    return {
        "content_type": content_type,
        "intent": intent,
        "monetization": monetization,
        "key_sentences": key_sentences,
        "summary": summary,
        "highlight_blocks": highlight_blocks,
        "content_extract": content_extract,
        "grounding": grounding,
    }


def refine_text(
    text: str,
    *,
    text_type: str = "subtitle",
    title: str = "",
    up_name: str = "",
    source_url: str = "",
    video_id: str = "",
    signals: Optional[dict] = None,
    llm_kwargs: Optional[dict] = None,
) -> RefinedKnowledgeObject:
    """便捷封装：直接从原始文本精炼，免去手动构造 AlbedoInput。"""
    inp = AlbedoInput(
        text=text,
        text_type=text_type,
        signals=signals or {},
        video_id=video_id,
        title=title,
        up_name=up_name,
        source_url=source_url,
    )
    return refine(inp, llm_kwargs=llm_kwargs)
