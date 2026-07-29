"""Albedo (Lian Zhen) · 整合信任算法 v0.5.0（透明多分量加权）

取代旧 compute_verdict 的单一分桶公式，改为「多分量加权 + 逐分量 breakdown」。
原料全部取自炼真自有 / 馏析已采字段，严禁读取熔知字段（研究报告 §6.1–§6.2）。

关键铁律（防「四种自洽混淆」失真）：
  - 指标①抽取自一致性(self_consist) 与 指标③源忠实(faith_pen) 只能压低信任上限 / 升不确定性，绝不抬升信任。
  - 只有 指标④(verify_bonus 自有 web_status) 与 belief_core(证据支持) 有权抬升信任。
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Optional

import numpy as np
from core.judgment import _claim_signals, ds_combine, _strip_supported, _fuse_bpas


# ── 权重初值（T14 仿真后微调，须经用户确认）──
W_BELIEF = 0.30
W_COVERAGE = 0.20
W_SOURCE = 0.20
W_VERIFY = 0.15
K_CONTRA = 0.40      # 矛盾占比惩罚系数
K_RED = 0.30         # 话术占比惩罚系数
K_FAITH = 0.40       # 未锚定字幕占比惩罚系数
UNC_PEN = 0.30       # 抽取不稳定→不确定性惩罚
POLISH_THRESH = 0.7
POLISH_PEN = 0.15    # 高包装未验下压
PLATFORM_W = 0.05    # B站弱先验权重（极小，流行度护栏）


@dataclass
class TrustScoreBreakdown:
    """逐分量信任分明细（仅报告正文 + Python 对象用，绝不进熔知契约）。"""
    belief_core: float = 0.0
    coverage_w: float = 0.0
    source_quality: float = 0.0
    verify_bonus: float = 0.0
    evidence_adj: float = 0.0
    contra_pen: float = 0.0
    faith_pen: float = 0.0
    platform_weak: float = 0.0
    uncertainty: float = 0.0
    polish_pen: float = 0.0
    raw: float = 0.0
    trust_score: int = 0
    n_claims: int = 0
    note: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _norm(v) -> str:
    return (str(v).strip().lower()) if v else ""


def _evidence_grade_score(grade: str) -> float:
    return {"l4": 1.0, "l3": 0.7, "l2": 0.5, "l1": 0.3}.get(_norm(grade), 0.5)


def _importance(c: dict) -> float:
    """HILI 重要性加权（值不值得验）。"""
    cw = 1.0 if c.get("check_worthy") else 0.3
    fac = {"factual": 1.0, "mixed": 0.7, "opinion": 0.5}.get(_norm(c.get("factuality")), 0.5)
    scope = {"public": 1.0, "personal": 0.6}.get(_norm(c.get("scope")), 0.8)
    return max(0.0, min(1.0, cw * fac * scope))


def _src_conf(c: dict, doc_grade: str = "") -> float:
    """炼真自算来源质量（creator_rep_delta + evidence_grade + grounding + 出处）。

    ⚠️ 不读熔知 SOURCE_CONFIDENCE（炼真是单向上游，读不到）。creator_rep_delta 当前恒为 0
    （跨视频信用累积排路线图），仅作占位；evidence_grade 取文档级(L1/L4)。
    """
    eg = _evidence_grade_score(c.get("evidence_grade") or doc_grade)
    grounded = 1.0 if _norm(c.get("faithfulness")) == "grounded" else 0.0
    rep = c.get("creator_rep_delta", 0.0) or 0.0
    rep_norm = max(0.0, min(1.0, (rep + 1.0) / 2.0))  # -1..1 → 0..1
    return max(0.0, min(1.0, 0.4 * eg + 0.4 * grounded + 0.2 * rep_norm))


def _support_score(acc: str) -> float:
    return {"supported": 1.0, "contradicted": 0.0, "unverified": 0.4}.get(_norm(acc), 0.4)


def _platform_signal(platform: dict) -> float:
    """B站弱先验：完播率 + 赞率 → 0..1（极小权重护栏，绝不主导）。"""
    comp = platform.get("completion_rate")
    like = platform.get("like_rate")
    vals = []
    if isinstance(comp, (int, float)):
        vals.append(max(0.0, min(1.0, float(comp))))
    if isinstance(like, (int, float)):
        vals.append(max(0.0, min(1.0, float(like) / 100.0)))  # like_rate 是百分比
    if not vals:
        return 0.0
    return sum(vals) / len(vals)


def compute_verdict(claims: list, truthfulness, persuasion_polish: float = 0.0,
                    ctx: Optional[dict] = None) -> dict:
    """透明多分量信任出口（v0.5.0）。

    参数:
        claims: truth_track 产出的 ClaimVerification 列表（dict）
        truthfulness: 含 .label / .evidence_grade / .verification_level
        persuasion_polish: 形式线 G1 说服包装强度 0-1
        ctx: 补充上下文 {"self_consistency": float, "platform": {...}, "doc_grade": str}
    返回:
        {"trust_score": int(0-5), "epistemic_status": str, "severity": str,
         "source_quality": float, "breakdown": dict}
    """
    ctx = ctx or {}
    label = _norm(getattr(truthfulness, "label", "") or "")
    grade = _norm(getattr(truthfulness, "evidence_grade", "") or "")
    vl = _norm(getattr(truthfulness, "verification_level", "") or "")
    claims = claims or []
    n = len(claims)

    # 安全网：无主张 → 存疑（与旧逻辑一致），不臆断
    if n == 0:
        return {
            "trust_score": 2.5,
            "epistemic_status": "unverified",
            "severity": "ok",
            "source_quality": 0.5,
            "breakdown": asdict(TrustScoreBreakdown(
                n_claims=0, note="无断言可验：单源无法确认，标存疑（安全网）")),
        }

    # —— ① 抽取稳定性（来自 truth_track.self_consistency），进不确定性不进信任 ——
    # 注意：0.0 是合法值（真·抽取不稳定），不能因 `or 1.0` 被误判为缺失
    sc = ctx.get("self_consistency", None)
    self_consist = 1.0 if sc is None else float(sc)
    self_consist = max(0.0, min(1.0, self_consist))

    # —— belief_core：D-S 融合（discounting + Murphy），高冲突不再反直觉 ——
    layer2_active = any(_norm(c.get("accuracy")) == "supported" for c in claims)
    bpas = []
    for c in claims:
        sigs = _claim_signals(c) if layer2_active else _strip_supported(_claim_signals(c))
        claim_bpa, _ = _fuse_bpas(sigs)  # 每条断言的信号先融合成单一 BPA
        bpas.append(claim_bpa)
    fused, _ = ds_combine(bpas)
    belief_core = float(fused[0])

    # —— coverage_w：按重要性加权的被支持比例 ——
    tot_imp = 0.0
    cov_imp = 0.0
    for c in claims:
        imp = _importance(c)
        tot_imp += imp
        cov_imp += imp * _support_score(c.get("accuracy"))
    coverage_w = (cov_imp / tot_imp) if tot_imp > 0 else 0.0

    # —— source_quality：平均(src_conf_i)（炼真自算）——
    src_confs = [_src_conf(c, grade) for c in claims]
    source_quality = (sum(src_confs) / len(src_confs)) if src_confs else 0.5

    # —— verify_bonus：仅自有 web_status / 内部一致（铁律：库内跨源属熔知，不进）——
    externally_verified = any(_norm(c.get("web_status")) == "verified" for c in claims)
    n_supported = sum(1 for c in claims if _norm(c.get("accuracy")) == "supported")
    if externally_verified:
        verify_bonus = 0.15
    elif vl == "self_consistent" and n_supported > 0:
        verify_bonus = 0.05
    else:
        verify_bonus = 0.0

    # —— evidence_adj：L4 已证真 + / L1 已证真 − ——
    if grade == "l4":
        evidence_adj = 0.10
    elif grade == "l1":
        evidence_adj = -0.10
    else:
        evidence_adj = 0.0

    # —— contra_pen：矛盾 + 话术占比 ——
    n_contra = sum(1 for c in claims if _norm(c.get("accuracy")) == "contradicted")
    n_red = sum(1 for c in claims if c.get("red_flags"))
    contra_pen = K_CONTRA * (n_contra / n) + K_RED * (n_red / n)

    # —— faith_pen：未锚定字幕占比（=海曜③语义契合度）——
    n_ungrounded = sum(1 for c in claims if _norm(c.get("faithfulness")) != "grounded")
    faith_pen = K_FAITH * (n_ungrounded / n)

    # —— platform_weak：B站弱先验（极小，流行度护栏）——
    platform = ctx.get("platform") or {}
    platform_weak = PLATFORM_W * _platform_signal(platform)

    # —— polish_pen：高包装未验 → 下压（真相错觉防御）——
    if persuasion_polish >= POLISH_THRESH and vl != "externally_verified":
        polish_pen = POLISH_PEN
    else:
        polish_pen = 0.0

    # —— 汇总 ——
    unc_penalty = (1.0 - self_consist) * UNC_PEN
    raw = (W_BELIEF * belief_core + W_COVERAGE * coverage_w + W_SOURCE * source_quality
           + W_VERIFY * verify_bonus + evidence_adj
           - contra_pen - faith_pen + platform_weak
           - unc_penalty - polish_pen)
    raw = max(0.0, min(1.0, raw))
    trust = int(round(raw * 5))

    # —— epistemic_status / severity ——
    eps = {"true": "corroborated", "suspect": "unverified", "false": "rejected"}.get(label, "unverified")
    if n_contra > 0 or trust <= 1:
        severity = "alert"
    elif n_red > 0 or trust < 3:
        severity = "warn"
    else:
        severity = "ok"

    note = ("铁律：指标①抽取稳定与③源忠实只降信任上限/升不确定性，绝不抬信任；"
            "仅④验证加成(自有web_status)与belief_core有权抬分。")
    bd = TrustScoreBreakdown(
        belief_core=round(belief_core, 3), coverage_w=round(coverage_w, 3),
        source_quality=round(source_quality, 3), verify_bonus=round(verify_bonus, 3),
        evidence_adj=round(evidence_adj, 3), contra_pen=round(contra_pen, 3),
        faith_pen=round(faith_pen, 3), platform_weak=round(platform_weak, 3),
        uncertainty=round(1.0 - self_consist, 3), polish_pen=round(polish_pen, 3),
        raw=round(raw, 3), trust_score=trust, n_claims=n, note=note,
    )
    return {
        "trust_score": trust,
        "epistemic_status": eps,
        "severity": severity,
        "source_quality": round(source_quality, 3),
        "breakdown": bd.to_dict(),
    }


# ── 旧公式（安全回退 / T14 仿真对比用，不进主线）──
def _legacy_verdict(claims: list, truthfulness) -> dict:
    """旧公式 belief_true × (0.4 + 0.6×coverage)，仅作回退与仿真对比。"""
    label = _norm(getattr(truthfulness, "label", "") or "")
    claims = claims or []
    n = len(claims)
    n_supported = sum(1 for c in claims if _norm(c.get("accuracy")) == "supported")
    coverage = (n_supported / n) if n else 0.0
    belief_true = {"true": 1.0, "suspect": 0.5, "false": 0.0}.get(label, 0.5)
    raw = belief_true * (0.4 + 0.6 * coverage)
    return {"trust_score": round(raw * 5, 1), "epistemic_status": "unverified", "severity": "ok"}
