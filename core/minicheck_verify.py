"""Albedo (Lian Zhen) · Layer2 联网深验（本地 NLI 模型，TT6 实质）
========================================================================

⚠️ MiniCheck 路线已弃用（沙箱部署从未真跑通 + 中文能力弱）。
现用 **mDeBERTa-XNLI**（MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7，
多语言 NLI，含中文，base~300M，本地确定性、不飘）做逐条验真。

为什么换（2026-07-17 用户拍板）：
  - 不需要 nltk punkt（MiniCheck 的中文分句词典沙箱缺失导致静默降级 suspect）
  - 模型小（~330M）、下载快、遗留代码 nli_detector.py 已用过同款
  - 多语言含中文，对本机中文视频字幕友好

NLI 三分类映射：
  premise = 视频字幕原文（证据语料）；hypothesis = 单条主张
  entailment(被字幕支持)   -> accuracy="supported"
  contradiction(被字幕反驳) -> accuracy="contradicted"
  neutral(字幕无相关信息)   -> accuracy="unverified"（证据不足，保守不臆断）

部署（本机一次）：权重下到 LAYER2_MODEL_DIR（默认 E:/tmp/mdeberta_xnli）。
模型为**强制依赖**：watcher 启动期（warmup）必须加载成功，否则视为部署 bug 直接抛错终止
（fail-fast），绝不静默降级跑 L1 出错误结论。文件名暂沿用 minicheck_verify.py 以减少 import
改动；语义已切换，后续统一重命名为 layer2_verify.py。
"""
from __future__ import annotations

import logging
import os
import threading
import time
from typing import Optional

import torch
import torch.nn.functional as F
from transformers import AutoModelForSequenceClassification, AutoTokenizer

logger = logging.getLogger("albedo.layer2")

MODEL_NAME = "MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7"
LOCAL_DIR = os.environ.get("LAYER2_MODEL_DIR") or "E:/tmp/mdeberta_xnli"
CACHE_DIR = os.environ.get("LAYER2_CACHE_DIR") or "E:/tmp/mdeberta_cache"

_tokenizer = None
_model = None

# ── Layer2 验真模型：强制依赖 + 进程内只加载一次 ──
# 用户铁律：模型没加载 = 部署 bug，必须**报错**而非静默降级 L1。
# 故：启动期(warmup)一次性确定性加载（含有限重试消 GPU 初始化瞬时竞态），
# 加载失败直接抛 RuntimeError（fail-fast），进程启动即终止，绝不跑出错误结论。
# 成功则缓存 _model，进程内所有请求复用（确定性、同输入必同结果）。
_load_lock = threading.Lock()
MAX_LOAD_ATTEMPTS = 3          # 启动期有限重试，消 GPU 初始化瞬时竞态（不无限重试）
_LOAD_RETRY_BACKOFF = 1.0      # 重试间隔（秒）


def is_available() -> bool:
    """transformers/torch 是否可用（懒检测）。"""
    try:
        import transformers  # noqa: F401
        return True
    except Exception as e:
        logger.warning("transformers 未安装 → Layer2 不可用，_load() 将抛 RuntimeError（部署 bug）：%s", e)
        return False


def _load():
    """进程内一次性、确定性地加载 mDeBERTa-XNLI。

    用户铁律（模型没加载=部署 bug=报错）：加载失败直接抛 RuntimeError(fail-fast)，
    绝不再像旧实现那样"返回 None 让调用方静默降级 L1"，那会产出与证据不符的错误结论。

    含有限重试（消 GPU/驱动初始化瞬时竞态），全部失败才抛错。成功后缓存 _model，
    后续调用直接复用——保证单进程内对相同输入必然同结果（双路径同结果铁律）。
    """
    global _tokenizer, _model
    with _load_lock:
        if _model is not None:
            return _model
        if not is_available():
            raise RuntimeError(
                "Layer2 验真依赖 transformers/torch 不可用（未安装？），"
                "无法加载本地验真模型 mDeBERTa-XNLI。这是部署 bug，请先安装依赖。"
            )
        last_err = None
        for attempt in range(MAX_LOAD_ATTEMPTS):
            try:
                _tokenizer = AutoTokenizer.from_pretrained(LOCAL_DIR, cache_dir=CACHE_DIR, local_files_only=True)
                _model = AutoModelForSequenceClassification.from_pretrained(LOCAL_DIR, cache_dir=CACHE_DIR, local_files_only=True)
                if torch.cuda.is_available():
                    _model = _model.cuda()
                _model.eval()
                break
            except Exception as e:
                last_err = e
                logger.warning("Layer2 模型加载第 %d/%d 次失败：%s", attempt + 1, MAX_LOAD_ATTEMPTS, e)
                if attempt + 1 < MAX_LOAD_ATTEMPTS:
                    time.sleep(_LOAD_RETRY_BACKOFF)
        else:
            raise RuntimeError(
                f"Layer2 本地验真模型加载失败 {MAX_LOAD_ATTEMPTS} 次（权重未就位？"
                f"请检查 LAYER2_MODEL_DIR={LOCAL_DIR} 是否已部署模型权重）。"
                f"这是部署 bug，watcher 启动即终止，绝不静默降级跑 L1。"
            )
        logger.info("Layer2 mDeBERTa-XNLI 已加载（local=%s, gpu=%s）", LOCAL_DIR, torch.cuda.is_available())
        return _model


def warmup() -> None:
    """启动期加载 Layer2 验真模型（mDeBERTa-XNLI）。

    在炼真 watcher 进程启动、进入处理循环前调用一次，做一次确定性加载
    （含有限重试，消 GPU 初始化瞬时竞态）。

    用户铁律（模型没加载=部署 bug=报错）：加载失败**直接抛 RuntimeError**，
    不再像旧实现那样"返回 False 让 watcher 继续跑降级 L1"。调用方(watcher)
    应捕获并终止进程（fail-fast），避免产出与证据不符的错误结论。

    成功则模型已缓存，进程内所有精炼请求复用，保证相同输入同结果（双路径同结果）。
    """
    _load()   # 失败抛 RuntimeError，由 watcher 捕获后终止进程


def nli_entail(premise: str, hypothesis: str) -> Optional[dict]:
    """单条 (premise, hypothesis) 蕴含判定。供 G2 钩子保真自检等复用，与 verify_claims 同模型同逻辑。

    返回 {label, ent, con, neu}（概率四舍五入 4 位），或 None（空输入/标签非标准/单条推理失败→降级）。
    注意：模型缺失不再静默降级，而是抛 RuntimeError（fail-fast）。
    label ∈ {supported, contradicted, unverified}，语义与 verify_claims 完全一致：
      - supported    ：hypothesis 被 premise（字幕）蕴含/支撑
      - contradicted ：hypothesis 被 premise 反驳
      - unverified   ：premise 无相关信息（证据不足，保守不臆断）
    """
    if not premise or not hypothesis:
        return None
    model = _load()   # 模型缺失抛 RuntimeError（fail-fast），不静默降级
    id2label = model.config.id2label
    labels = [id2label[i] for i in range(len(id2label))]
    try:
        ent_i, con_i, neu_i = labels.index("entailment"), labels.index("contradiction"), labels.index("neutral")
    except ValueError:
        logger.warning("模型标签非标准 NLI，降级：%s", labels)
        return None
    try:
        inputs = _tokenizer(premise, hypothesis, return_tensors="pt", truncation=True, max_length=512)
        if torch.cuda.is_available():
            inputs = {k: v.cuda() for k, v in inputs.items()}
        with torch.no_grad():
            logits = model(**inputs).logits
            probs = F.softmax(logits, dim=-1)[0]
        p_ent, p_con, p_neu = float(probs[ent_i]), float(probs[con_i]), float(probs[neu_i])
        if p_con >= p_ent and p_con >= p_neu:
            label = "contradicted"
        elif p_ent >= p_neu:
            label = "supported"
        else:
            label = "unverified"
        return {"label": label, "ent": round(p_ent, 4), "con": round(p_con, 4), "neu": round(p_neu, 4)}
    except Exception as e:
        logger.warning("Layer2 单条推理失败，降级：%s", e)
        return None


def verify_claims(claims: list, corpus: list = None, max_claims: int = 40,
                 write_field: str = "accuracy") -> bool:
    """对逐条断言就地写验真结论。

    write_field="accuracy"（默认，外部验证路径）：写 accuracy / confidence /
        evidence_grade / epistemic_status，作为信任分(verdict)的正向证据。
    write_field="faithfulness"（来源自洽·字幕作证据）：Layer2 字幕核验本质是「证明 x=x」
        的循环论证，不构成外部验证，故只写 faithfulness（忠实度门，防抽取幻觉），
        **不写 accuracy**（不驱动 trust_score）。supported→grounded /
        contradicted→ungrounded / neutral→不动（保留 CE3 已设值）。

    ⚠️ AI 设计决策（非用户指令，待确认）：当前唯一调用方（verify_claims_web）传
    write_field="faithfulness"，即 Layer2 不再抬高 trust_score。真值收敛交给熔知
    跨源/跨视频矛盾检测（原设计 C）。

    与旧 MiniCheck 版接口一致：claims 为 ClaimVerification 列表（就地修改），
    corpus 为字幕原文 list[str]。返回是否实际跑了模型（False=无可验目标，属正常；
    模型缺失则抛 RuntimeError 而非静默降级）。
    """
    model = _load()   # 模型缺失抛 RuntimeError（fail-fast），不静默降级 L1

    targets = [
        c for c in (claims or [])
        if c.get("check_worthy") and c.get("scope") == "public"
        and c.get("factuality") == "factual"
        and c.get("accuracy") != "contradicted"
    ]
    if not targets:
        return False

    # 证据语料：优先用视频字幕原文（避免用断言自身当证据导致自指误判）
    if corpus and isinstance(corpus, list) and any(isinstance(x, str) and x.strip() for x in corpus):
        evidence = [str(x).strip() for x in corpus if str(x).strip()]
    else:
        evidence = [c.get("quote", "") for c in (claims or []) if c.get("quote")]
    if not evidence:
        return False

    premise = "\n".join(evidence)
    id2label = model.config.id2label
    labels = [id2label[i] for i in range(len(id2label))]
    try:
        ent_i, con_i, neu_i = labels.index("entailment"), labels.index("contradiction"), labels.index("neutral")
    except ValueError:
        logger.warning("模型标签非标准 NLI，降级：%s", labels)
        return False

    try:
        for c in targets[:max_claims]:
            hyp = c.get("quote", "")
            if not hyp:
                continue
            inputs = _tokenizer(premise, hyp, return_tensors="pt", truncation=True, max_length=512)
            if torch.cuda.is_available():
                inputs = {k: v.cuda() for k, v in inputs.items()}
            with torch.no_grad():
                logits = model(**inputs).logits
                probs = F.softmax(logits, dim=-1)[0]
            p_ent, p_con, p_neu = float(probs[ent_i]), float(probs[con_i]), float(probs[neu_i])
            if write_field == "faithfulness":
                # 来源自洽(循环) → 忠实度门，不进信任分（AI 设计决策，非用户指令，待确认）
                if p_con >= p_ent and p_con >= p_neu:
                    c["faithfulness"] = "ungrounded"
                elif p_ent >= p_neu:
                    c["faithfulness"] = "grounded"
                c["layer2_conf"] = round(max(p_ent, p_con, p_neu), 4)
                continue
            # 默认：外部验证 → accuracy（驱动信任分）
            if p_con >= p_ent and p_con >= p_neu:
                c["accuracy"] = "contradicted"
                c["confidence"] = round(p_con, 4)
            elif p_ent >= p_neu:
                c["accuracy"] = "supported"
                c["confidence"] = round(p_ent, 4)
            else:
                c["accuracy"] = "unverified"
                c["confidence"] = round(max(p_neu, p_ent), 4)
            c["evidence_grade"] = "L4"
            c["epistemic_status"] = c["accuracy"]
            c["reasoning"] = (f"mDeBERTa-XNLI 判定：entail={p_ent:.2f} "
                              f"contra={p_con:.2f} neutral={p_neu:.2f}")
        return True
    except Exception as e:
        logger.warning("Layer2 推理失败，降级 unverified：%s", e)
        for c in targets:
            if c.get("accuracy") != "contradicted":
                c["accuracy"] = "unverified"
                c["confidence"] = 0.0
        return False
