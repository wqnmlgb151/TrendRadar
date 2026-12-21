# coding=utf-8
"""后台采集调度器。

采集间隔由大屏配置，保存在 runtime/collect-state.json；
API 进程内后台线程按间隔执行 infra/scripts/run_collect.sh。
"""

from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Dict, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SCRIPT = PROJECT_ROOT / "infra" / "scripts" / "run_collect.sh"
DEFAULT_STATE = PROJECT_ROOT / "runtime" / "collect-state.json"
DEFAULT_INTERVAL = 5
MIN_INTERVAL = 1
MAX_INTERVAL = 120
INTERVAL_OPTIONS = [1, 5, 10, 15, 30, 60]


class CollectorScheduler:
    def __init__(self, script: Path = DEFAULT_SCRIPT, state_path: Path = DEFAULT_STATE):
        self.script = Path(script)
        self.state_path = Path(state_path)
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self.interval_minutes = DEFAULT_INTERVAL
        self.next_run_at: Optional[float] = None
        self.last_run_at: Optional[float] = None
        self.last_finished_at: Optional[float] = None
        self.running = False
        self.last_status = "idle"
        self.last_message = ""
        self._load_state()

    def _load_state(self) -> None:
        try:
            data = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        interval = _clamp_interval(data.get("interval_minutes", DEFAULT_INTERVAL))
        self.interval_minutes = interval
        self.next_run_at = _as_float(data.get("next_run_at"))
        self.last_run_at = _as_float(data.get("last_run_at"))
        self.last_finished_at = _as_float(data.get("last_finished_at"))
        self.running = False
        self.last_status = str(data.get("last_status") or "idle")
        self.last_message = str(data.get("last_message") or "")
        if self.next_run_at is None:
            # 首次启动或状态文件丢失：尽快执行一次，之后按 interval 调度。
            self.next_run_at = time.time()

    def _save_state_locked(self) -> None:
        data = {
            "interval_minutes": self.interval_minutes,
            "next_run_at": self.next_run_at,
            "last_run_at": self.last_run_at,
            "last_finished_at": self.last_finished_at,
            "running": self.running,
            "last_status": self.last_status,
            "last_message": self.last_message,
        }
        try:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.state_path.with_suffix(".tmp")
            tmp.write_text(
                json.dumps(data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            os.replace(tmp, self.state_path)
        except OSError:
            # 状态文件不可写不阻塞采集线程本身。
            pass

    def start(self) -> None:
        if os.environ.get("COLLECT_SCHEDULER_ENABLED", "1") == "0":
            return
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._stop.clear()
            self._thread = threading.Thread(
                target=self._loop,
                name="trendradar-collector",
                daemon=True,
            )
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread and thread.is_alive():
            thread.join(timeout=8)

    def _loop(self) -> None:
        while not self._stop.wait(1.0):
            with self._lock:
                if self.running:
                    continue
                if self.next_run_at is None:
                    self.next_run_at = time.time()
                if time.time() < self.next_run_at:
                    continue
                self.running = True
                self.last_run_at = time.time()
                self.last_status = "running"
                self.last_message = ""
                self._save_state_locked()

            status = "ok"
            message = ""
            try:
                result = subprocess.run(
                    ["bash", str(self.script)],
                    cwd=str(PROJECT_ROOT),
                    capture_output=True,
                    text=True,
                    timeout=600,
                    check=False,
                )
                if result.returncode != 0:
                    status = "error"
                    message = (result.stderr or result.stdout or "").strip()[-500:]
                else:
                    message = (result.stdout or "").strip()[-500:]
            except Exception as exc:  # noqa: BLE001
                status = "error"
                message = f"{type(exc).__name__}: {exc}"[-500:]

            with self._lock:
                self.running = False
                self.last_status = status
                self.last_message = message
                self.last_finished_at = time.time()
                self.next_run_at = time.time() + self.interval_minutes * 60
                self._save_state_locked()

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "interval_minutes": self.interval_minutes,
                "next_run_at": self.next_run_at,
                "last_run_at": self.last_run_at,
                "last_finished_at": self.last_finished_at,
                "running": self.running,
                "last_status": self.last_status,
                "last_message": self.last_message,
                "options": INTERVAL_OPTIONS,
                "min_interval": MIN_INTERVAL,
                "max_interval": MAX_INTERVAL,
            }

    def set_interval(self, minutes: int) -> Dict[str, Any]:
        interval = _clamp_interval(minutes)
        with self._lock:
            self.interval_minutes = interval
            if not self.running:
                base = self.last_run_at or time.time()
                self.next_run_at = max(time.time(), base + interval * 60)
            self._save_state_locked()
        return self.snapshot()


def _clamp_interval(value: Any) -> int:
    try:
        interval = int(value)
    except (TypeError, ValueError):
        return DEFAULT_INTERVAL
    return max(MIN_INTERVAL, min(MAX_INTERVAL, interval))


def _as_float(value: Any) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


COLLECTOR = CollectorScheduler()
