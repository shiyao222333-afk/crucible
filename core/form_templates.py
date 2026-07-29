"""Albedo (Lian Zhen) · 题材结构分析模板映射（T0，地基）

把「形式轴」明确为「题材结构分析模板」：验真只是订阅它的 5 个下游之一
（验真 / 知识提取质量 / 检索索引 / 阅读体验 / 跨视频矛盾检测）。

⚠️ 不新增任何字段：题材 = 炼真自产 content_type（tutorial/tool_review/knowledge/
opinion/entertainment/narrative/unknown）。本文件只是「题材 → 模板」的纯数据映射，
供报告形式分析章节按模板呈现，以及下游消费方（凝华）按题材取结构。
"""
from __future__ import annotations

from typing import Optional

# 题材 → 结构模板名称（人类可读）
TOPIC_TO_TEMPLATE = {
    "tutorial": "步骤结构模板（SOP）",
    "tool_review": "对比结构模板（优缺点决策）",
    "knowledge": "概念/论证结构模板",
    "opinion": "论点结构模板（主张-论据-反驳）",
    "entertainment": "叙事结构模板（故事骨架）",
    "narrative": "叙事结构模板（故事骨架）",
    "generic": "通用兜底模板",
    "unknown": "通用兜底模板",
}

# 模板 → 该模板服务的下游订阅方（用于报告标注，体现「形式轴是通用结构轴」）
TEMPLATE_DOWNSTREAMS = {
    "步骤结构模板（SOP）": ["验真", "知识提取质量", "检索索引", "阅读体验", "跨视频矛盾检测"],
    "对比结构模板（优缺点决策）": ["验真", "知识提取质量", "检索索引", "阅读体验", "跨视频矛盾检测"],
    "概念/论证结构模板": ["验真", "知识提取质量", "检索索引", "阅读体验", "跨视频矛盾检测"],
    "论点结构模板（主张-论据-反驳）": ["验真", "知识提取质量", "检索索引", "阅读体验", "跨视频矛盾检测"],
    "叙事结构模板（故事骨架）": ["阅读体验", "检索索引", "跨视频矛盾检测"],
    "通用兜底模板": ["阅读体验", "检索索引"],
}


def template_for(content_type: str) -> str:
    """返回某题材对应的结构模板名（未知/空 → 通用兜底）。"""
    return TOPIC_TO_TEMPLATE.get((content_type or "").strip().lower(), TOPIC_TO_TEMPLATE["unknown"])


def downstreams_for(template: str) -> list:
    """返回该模板服务的下游订阅方列表。"""
    return TEMPLATE_DOWNSTREAMS.get(template, TEMPLATE_DOWNSTREAMS["通用兜底模板"])


def describe(content_type: str) -> str:
    """一句话描述：题材 X → 套用 Y 模板，服务 Z 个下游。"""
    tpl = template_for(content_type)
    ds = downstreams_for(tpl)
    return f"题材「{content_type or '未知'}」→ 套用「{tpl}」；形式分析轴服务 {len(ds)} 个下游：{', '.join(ds)}"
