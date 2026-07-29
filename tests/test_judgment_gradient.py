"""回归测试：判定置信必须是连续梯度，禁止回到"0.9 或 0"两极。

运行：
    python tests/test_judgment_gradient.py
或（若装了 pytest）：
    python -m pytest tests/test_judgment_gradient.py
"""
import os
import sys

# 将项目根目录加入 path，使 `import core.judgment` 可用
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.judgment import judge_document


def _claim(accuracy, **kw):
    return {"accuracy": accuracy, "quote": "", "factuality": "", "scope": "", **kw}


def _conf(claims):
    return judge_document(claims).confidence


def test_gradient_not_bimodal():
    """验证置信随验证覆盖率平滑变化，而不是只有 0.9 / 0 两档。"""
    all_sup = [_claim("supported") for _ in range(10)]
    mix = [_claim("supported") for _ in range(5)] + [_claim("unverified") for _ in range(5)]
    all_unv = [_claim("unverified") for _ in range(10)]

    c_all = _conf(all_sup)
    c_mix = _conf(mix)
    c_unv = _conf(all_unv)

    # 1) 梯度存在：未验证是最低档（可为 0，用户原意"零分可以，只要中间档在"），混合/全支持明显更高
    assert c_unv < c_mix < c_all, f"置信应随验证率单调升，unv={c_unv} mix={c_mix} all={c_all}"
    # 2) 混合应明显低于全支持、明显高于未验证（形成梯度）
    assert c_mix < c_all - 0.1, f"混合应低于全支持，mix={c_mix} all={c_all}"
    assert c_mix > c_unv + 0.1, f"混合应高于未验证，mix={c_mix} unv={c_unv}"
    # 3) 全支持接近上限（证据融合预留集体出错余量，顶到 0.81 即视为高置信）
    assert c_all > 0.75, f"全支持应接近上限，实际={c_all}"


def test_coverage_sensitivity():
    """覆盖率越高，置信越高（单调递减检查）。"""
    con8 = _conf([_claim("supported") for _ in range(8)] + [_claim("unverified") for _ in range(2)])
    con5 = _conf([_claim("supported") for _ in range(5)] + [_claim("unverified") for _ in range(5)])
    con2 = _conf([_claim("supported") for _ in range(2)] + [_claim("unverified") for _ in range(8)])
    assert con8 > con5 > con2, f"覆盖率应单调：{con8} > {con5} > {con2}"


if __name__ == "__main__":
    test_gradient_not_bimodal()
    test_coverage_sensitivity()
    print("PASS: 判定置信梯度回归测试全部通过")
