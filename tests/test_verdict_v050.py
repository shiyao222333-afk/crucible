"""T13 单元测试：信任分多分量公式方向不变量（纯逻辑，不调 LLM）。

覆盖：验证加成能抬分 / 矛盾能压分 / 未验不假装真 / ①③④(抽取稳定/源忠实)只降不升 /
空输入安全网 / D-S 高冲突不出反直觉 100%。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.verdict import compute_verdict
from core.judgment import ds_combine


class _T:  # 极简 Truthfulness 替身（仅需 .label/.evidence_grade/.verification_level）
    def __init__(self, label="true", grade="L4", vl="self_consistent"):
        self.label = label
        self.evidence_grade = grade
        self.verification_level = vl
        self.score = 100 if label == "true" else 50


def _claim(accuracy="supported", faithfulness="grounded", **kw):
    c = {
        "claim_id": "c0", "quote": "x", "ts": "00:00",
        "factuality": "factual", "scope": "public", "check_worthy": True,
        "hedge_level": 0, "weasel_flag": False, "faithfulness": faithfulness,
        "web_status": "", "accuracy": accuracy, "red_flags": [],
        "contradicts_with": [], "validity_class": "evergreen",
        "creator_rep_delta": 0.0,
    }
    c.update(kw)
    return c


def test_verify_bonus_raises_score():
    base = [_claim(accuracy="supported") for _ in range(5)]
    no_verify = compute_verdict(base, _T("true", "L4", "self_consistent"))
    verified = compute_verdict(
        [_claim(accuracy="supported", web_status="verified") for _ in range(5)],
        _T("true", "L4", "externally_verified"),
    )
    assert verified["trust_score"] >= no_verify["trust_score"]
    assert verified["breakdown"]["verify_bonus"] > 0


def test_contradiction_lowers_score():
    clean = compute_verdict([_claim(accuracy="supported") for _ in range(5)], _T("true", "L4"))
    contradicted = compute_verdict([_claim(accuracy="contradicted") for _ in range(5)], _T("false", "L1"))
    assert contradicted["trust_score"] < clean["trust_score"]
    assert contradicted["trust_score"] <= 1


def test_unverified_does_not_pretend_true():
    r = compute_verdict([_claim(accuracy="unverified") for _ in range(3)],
                        _T("suspect", "L1", "self_consistent"))
    assert r["breakdown"]["verify_bonus"] == 0.0


def test_faith_pen_lowers_when_ungrounded():
    grounded = compute_verdict([_claim(faithfulness="grounded") for _ in range(4)], _T("true", "L4"))
    ungrounded = compute_verdict([_claim(faithfulness="ungrounded") for _ in range(4)], _T("true", "L4"))
    assert ungrounded["breakdown"]["faith_pen"] > grounded["breakdown"]["faith_pen"]
    assert ungrounded["trust_score"] <= grounded["trust_score"]  # ③只降不升


def test_unstable_selfconsistency_penalizes():
    stable = compute_verdict([_claim(accuracy="supported") for _ in range(4)], _T("true", "L4"),
                              ctx={"self_consistency": 1.0})
    unstable = compute_verdict([_claim(accuracy="supported") for _ in range(4)], _T("true", "L4"),
                                ctx={"self_consistency": 0.0})
    assert unstable["breakdown"]["uncertainty"] > stable["breakdown"]["uncertainty"]
    assert unstable["trust_score"] <= stable["trust_score"]  # ①只降不升


def test_empty_claims_safe_net():
    r = compute_verdict([], _T("suspect", "L1"))
    assert r["trust_score"] == 2.5
    assert r["epistemic_status"] == "unverified"


def test_ds_high_conflict_not_100():
    # 两人都 99% 矛盾：belief_core 应显著 < 1（D-S discounting+Murphy 治反直觉）
    fused, _ = ds_combine([[0.05, 0.90, 0.05], [0.05, 0.90, 0.05]])
    assert fused[0] < 0.95


if __name__ == "__main__":
    import pytest
    raise SystemExit(pytest.main([__file__, "-v"]))
