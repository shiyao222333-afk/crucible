"""Albedo 中转监控常驻进程（文件夹契约中段，2026-07-12）

- 启动：读取 .watcher.pid，若旧实例存活则强杀（重启强制关，参考熔知 port_cleanup）
- 轮询 WATCH_DIR 顶级 *.md（跳过 review_pending/done/failed 子目录）
- 每个文件交给 processor.process_file；成功归档 done/，失败归档 failed/
- 优雅退出：捕获 SIGINT/SIGTERM，清理 pid 文件
- 空闲自动退出：设 ALBEDO_WATCHER_IDLE_EXIT_MINUTES>0 后，连续空闲 N 分钟自停（默认关闭）

运行：python -m watcher.run  （由 run.bat 在 UI 之外以独立进程拉起）
"""
from __future__ import annotations

import logging
import os
import signal
import sys
import time
from pathlib import Path

# 确保项目根在 sys.path（独立进程运行 -m watcher.run 时也能 import config/core/flows）
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config import WATCH_DIR, POLL_INTERVAL
from watcher import processor

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [albedo-watcher] %(levelname)s %(message)s",
)
logger = logging.getLogger(__name__)

PID_FILE = PROJECT_ROOT / ".watcher.pid"

_stop = False


def _handle_signal(signum, frame):
    global _stop
    logger.info(f"收到退出信号 {signum}，准备停止…")
    _stop = True


def _read_pid() -> int | None:
    try:
        return int(PID_FILE.read_text(encoding="utf-8").strip())
    except Exception:
        return None


def _is_alive(pid: int) -> bool:
    """跨平台进程存活判断。

    注意：本机 Windows 上 os.kill(pid, 0) 会抛 WinError 87（参数错误），
    被 OSError 捕获后会被误判为「进程不存在」→ 单例强杀永不触发 → 监控堆积。
    因此 Windows 改用 tasklist 查询 PID 是否真实存在（无需特殊权限、可靠）。
    POSIX 上 os.kill(pid, 0) 可靠，保持原逻辑。
    """
    if pid <= 0:
        return False
    if os.name == "nt":
        import subprocess

        try:
            out = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}"],
                capture_output=True, text=True, encoding="gbk", errors="ignore",
            )
            # 进程不存在时 tasklist 返回「INFO: No tasks are running」（中文系统为「没有运行的任务」）
            if "No tasks" in out.stdout or "没有" in out.stdout:
                return False
            return str(pid) in out.stdout
        except Exception:
            return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False
    except Exception:
        return False


def _kill_tree(pid: int) -> None:
    """跨平台强杀进程树。Windows 用 taskkill /F /T（可靠）；POSIX 用 SIGKILL。

    旧实现直接用 os.kill(pid, signal.SIGKILL)，但 Windows 上 signal.SIGKILL 不存在，
    异常被吞掉 → 旧实例永远杀不掉 → 多次启动后监控进程堆积（实测堆积到 16 个）。
    改为 Windows 用 taskkill 强杀整棵树，POSIX 回退到 SIGKILL。
    """
    import subprocess

    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            return
        except Exception:
            pass
    # POSIX，或 Windows taskkill 失败时的回退
    try:
        sig = signal.SIGKILL if hasattr(signal, "SIGKILL") else signal.SIGTERM
        os.kill(pid, sig)
    except Exception:
        pass


def _claim_lock() -> None:
    """单例：启动前强杀 .watcher.pid 登记的旧实例（taskkill 可靠杀整棵树）。

    旧实现用 os.kill(pid, signal.SIGKILL)，但 Windows 上 signal.SIGKILL 不存在 →
    异常被吞 → 旧实例永远杀不掉 → 多次启动后监控进程堆积（实测 16 个）。
    改为 taskkill /F /T 强杀整棵树，保证同时只有 1 个监控在跑（顺序启动不会竞态）。
    """
    old = _read_pid()
    if old and old != os.getpid() and _is_alive(old):
        logger.info(f"发现旧实例 PID={old}，强制关闭…")
        _kill_tree(old)
        time.sleep(1)
        if _is_alive(old):
            logger.warning(f"旧实例 PID={old} 仍未退出，可能存在权限问题")
    try:
        PID_FILE.write_text(str(os.getpid()), encoding="utf-8")
    except Exception as e:
        logger.warning(f"写 PID 文件失败：{e}")


def _release_lock() -> None:
    try:
        if _read_pid() == os.getpid():
            PID_FILE.unlink()
    except Exception:
        pass


def scan_once() -> int:
    """扫描并处理一轮顶级 *.md，返回处理数量。"""
    count = 0
    for md in sorted(WATCH_DIR.glob("*.md")):
        if not md.is_file():
            continue
        count += 1
        try:
            processor.process_file(md)
        except Exception as e:
            logger.exception(f"处理失败 {md.name}: {e}")
            processor._archive(md, ok=False)
    return count


def main() -> None:
    _claim_lock()
    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)
    # 启动期预热 Layer2 验真模型（mDeBERTa-XNLI）：消除首轮精炼请求的加载竞态降级
    # （r1 自检降级根因——模型「第一次用到才加载」，首轮太早触发未就绪）。
    # graceful：失败仅告警、**绝不阻塞 watcher 启动**，首轮降级后后续请求仍会自动重试加载。
    try:
        from core import minicheck_verify
        if minicheck_verify.warmup():
            logger.info("Layer2 mDeBERTa-XNLI 启动预热完成（首轮精炼不再竞态降级）")
        else:
            logger.warning("Layer2 预热未就绪（权重缺失？）：首个精炼请求将降级，后续自动重试加载")
    except Exception as e:
        logger.warning(f"Layer2 预热调用异常（不影响 watcher 继续运行）：{e}")
    # 空闲自动退出（默认关闭；设 ALBEDO_WATCHER_IDLE_EXIT_MINUTES>0 开启，单位分钟）
    idle_minutes = float(os.getenv("ALBEDO_WATCHER_IDLE_EXIT_MINUTES", "0") or "0")
    if idle_minutes > 0:
        logger.info(f"炼真监控启动：监控 {WATCH_DIR}（每 {POLL_INTERVAL}s 轮询）；"
                    f"空闲 {idle_minutes:.0f} 分钟将自动退出")
    else:
        logger.info(f"炼真监控启动：监控 {WATCH_DIR}（每 {POLL_INTERVAL}s 轮询）；空闲不自动退出")
    last_activity = time.time()
    try:
        while not _stop:
            try:
                n = scan_once()
                if n:
                    last_activity = time.time()
                    logger.info(f"本轮回处理的文件：{n}")
            except Exception as e:
                logger.warning(f"扫描异常：{e}")
            # 空闲自动退出：连续 idle_minutes 分钟无任何文件处理则自停（防遗留进程堆积）
            if idle_minutes > 0 and (time.time() - last_activity) >= idle_minutes * 60:
                logger.info(f"已空闲 {idle_minutes:.0f} 分钟，自动退出。")
                break
            # 分段休眠，保证退出信号响应及时（~0.1s 粒度）
            steps = max(1, int(POLL_INTERVAL * 10))
            for _ in range(steps):
                if _stop:
                    break
                time.sleep(0.1)
    finally:
        _release_lock()
        logger.info("炼真监控已停止。")


if __name__ == "__main__":
    main()
