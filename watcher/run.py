"""Albedo 中转监控常驻进程（文件夹契约中段，2026-07-12）

- 启动：读取 .watcher.pid，若旧实例存活则强杀（重启强制关，参考熔知 port_cleanup）
- 轮询 WATCH_DIR 顶级 *.md（跳过 review_pending/done/failed 子目录）
- 每个文件交给 processor.process_file；成功归档 done/，失败归档 failed/
- 优雅退出：捕获 SIGINT/SIGTERM，清理 pid 文件
- 空闲自动退出：设 ALBEDO_WATCHER_IDLE_EXIT_MINUTES>0 后，连续空闲 N 分钟自停（默认关闭）

运行：python -m watcher.run  （由 run.bat 在 UI 之外以独立进程拉起）
"""
from __future__ import annotations

import json
import logging
import os
import signal
import sys
import threading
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
# 角色标识：写入锁文件，供总管用「角色 + 心跳」识别本服务实例（根治 PID 复用误判）
ROLE = "albedo"
HB_INTERVAL = 5.0      # 心跳线程刷新间隔（秒）
HB_TIMEOUT = 60.0      # _claim_lock 判定「锁有效」的心跳新鲜阈值（秒）

_stop = False
_hb_stop = threading.Event()


def _handle_signal(signum, frame):
    global _stop
    logger.info(f"收到退出信号 {signum}，准备停止…")
    _stop = True


def _read_lock():
    try:
        with open(PID_FILE, "r", encoding="utf-8") as f:
            raw = f.read().strip()
        if not raw:
            return None
        try:
            d = json.loads(raw)
            if isinstance(d, dict) and "pid" in d:
                d.setdefault("role", None)
                d.setdefault("hb", 0.0)
                return d
        except Exception:
            # 兼容旧格式（纯整数 PID）
            return {"pid": int(raw), "role": None, "hb": 0.0}
    except Exception:
        return None
    return None


def _write_lock() -> None:
    try:
        PID_FILE.write_text(
            json.dumps({"pid": os.getpid(), "role": ROLE, "hb": time.time()}),
            encoding="utf-8",
        )
    except Exception as e:
        logger.warning(f"写 PID 文件失败：{e}")


def _hb_loop() -> None:
    while not _hb_stop.is_set():
        _write_lock()
        _hb_stop.wait(HB_INTERVAL)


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
    """单例：启动前接管 .watcher.pid 登记的旧实例。

    用「角色 + 心跳」判定锁是否有效（不再只认裸 PID，根治 PID 复用 / SIGKILL 孤儿锁）：
      - 锁角色匹配 albedo 且 PID 存活 且 心跳新鲜 → 确系旧实例在跑 → taskkill 强杀整棵树后接管。
      - 锁角色不符（外来进程复用 PID 占用锁文件）→ 仅删锁，绝不误杀外来进程。
      - PID 已死 / 心跳超时 → 孤儿锁 → 直接删锁。
    """
    info = _read_lock()
    if info:
        pid = info.get("pid")
        if pid and pid != os.getpid() and _is_alive(pid):
            if info.get("role") == ROLE and (time.time() - info.get("hb", 0)) < HB_TIMEOUT:
                logger.info(f"发现旧实例 PID={pid}，强制关闭…")
                _kill_tree(pid)
                time.sleep(1)
                if _is_alive(pid):
                    logger.warning(f"旧实例 PID={pid} 仍未退出，可能存在权限问题")
            elif info.get("role") != ROLE:
                logger.warning(f"锁 PID={pid} 角色不符({info.get('role')})，疑似外来进程复用 PID → 仅删锁不杀")
    try:
        PID_FILE.write_text(
            json.dumps({"pid": os.getpid(), "role": ROLE, "hb": time.time()}),
            encoding="utf-8",
        )
    except Exception as e:
        logger.warning(f"写 PID 文件失败：{e}")


def _release_lock() -> None:
    try:
        info = _read_lock()
        if info and info.get("pid") == os.getpid() and info.get("role") == ROLE:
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
    _hb_stop.clear()
    threading.Thread(target=_hb_loop, daemon=True).start()
    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)
    # 启动期加载 Layer2 验真模型（mDeBERTa-XNLI）：做一次确定性加载。
    # 用户铁律（模型没加载=部署 bug=报错）：warmup() 加载失败直接抛 RuntimeError，
    # 此处捕获后**终止 watcher 进程**（fail-fast），绝不静默降级跑 L1 出错误结论。
    try:
        from core import minicheck_verify
        minicheck_verify.warmup()  # 失败抛 RuntimeError
        logger.info("Layer2 mDeBERTa-XNLI 启动加载完成，验真路径确定性就绪（同输入必同结果）")
    except Exception as e:
        logger.error("Layer2 验真模型加载失败，watcher 终止（部署 bug，请先部署模型权重）：%s", e)
        raise SystemExit(1)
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
        _hb_stop.set()
        _release_lock()
        logger.info("炼真监控已停止。")


if __name__ == "__main__":
    main()
