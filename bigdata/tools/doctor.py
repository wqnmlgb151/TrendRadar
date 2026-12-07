# coding=utf-8
"""环境体检：内存、CPU、磁盘、端口与关键命令。

用法:
    python -m bigdata.tools.doctor
    python -m bigdata.tools.doctor --profile medium-20g
    python -m bigdata.tools.doctor --json
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import socket
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from bigdata.common.cli import force_utf8_stdio
from bigdata.common.settings import DEFAULT_PROFILE, Settings, load_profile_file

PROFILE_DIR = Path(__file__).resolve().parents[2] / "infra" / "profiles"
_FALLBACK_PROFILE_RULES = (
    ("large-32g", 30.0, 12),
    ("medium-20g", 18.0, 8),
    ("small-16g", 14.0, 6),
)


def _load_profile_rules():
    """从 infra/profiles/*.env 读取 VM 规格，给系统/守护进程留 2 GB 余量。"""
    if not PROFILE_DIR.is_dir():
        return ()
    rules = []
    for path in sorted(PROFILE_DIR.glob("*.env")):
        try:
            values = load_profile_file(path)
            memory = float(values.get("VM_MEMORY_GB", "0"))
            vcpu = int(values.get("VM_CPU_VCPUS", "0"))
        except (FileNotFoundError, ValueError):
            continue
        name = values.get("PROFILE_NAME", path.stem)
        if memory <= 0 or vcpu <= 0:
            continue
        rules.append((name, max(0.0, memory - 2.0), vcpu))
    return tuple(sorted(rules, key=lambda item: (item[1], item[2]), reverse=True))


PROFILE_RULES = _load_profile_rules() or _FALLBACK_PROFILE_RULES
PROFILE_MIN_MEMORY_GB = {name: memory for name, memory, _ in PROFILE_RULES}
PROFILE_RECOMMENDED_VCPU = {name: vcpu for name, _, vcpu in PROFILE_RULES}
REQUIRED_PORTS = (9092, 9870, 8088, 3306, 8000)
REQUIRED_COMMANDS = ("java", "hdfs", "yarn", "spark-submit", "kafka-topics.sh", "mysql")


@dataclass
class CheckResult:
    name: str
    status: str  # ok | info | warn | error
    detail: str


def total_memory_gb() -> Optional[float]:
    """读取总内存（GB）；Linux 读 /proc/meminfo，Windows 走 ctypes。"""
    try:
        meminfo = Path("/proc/meminfo")
        if meminfo.exists():
            for line in meminfo.read_text(encoding="utf-8").splitlines():
                if line.startswith("MemTotal:"):
                    kb = int(line.split()[1])
                    return round(kb / 1024 / 1024, 1)
    except (OSError, ValueError, IndexError):
        pass

    if os.name == "nt":
        return _windows_memory_gb()
    return None


def _windows_memory_gb() -> Optional[float]:
    try:
        import ctypes

        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        status = MEMORYSTATUSEX()
        status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return None
        return round(status.ullTotalPhys / 1024**3, 1)
    except Exception:
        return None


def disk_free_gb(path: str) -> Optional[float]:
    try:
        usage = shutil.disk_usage(path)
        return round(usage.free / 1024**3, 1)
    except OSError:
        return None


def port_available(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
            return True
        except OSError:
            return False


def recommend_profile(memory_gb: Optional[float], cpu_count: int) -> str:
    if memory_gb is None:
        return DEFAULT_PROFILE
    for name, min_memory, min_vcpu in PROFILE_RULES:
        if memory_gb >= min_memory and cpu_count >= min_vcpu:
            return name
    return "small-16g"


def run_checks(profile: str) -> Dict[str, Any]:
    memory_gb = total_memory_gb()
    cpu_count = os.cpu_count() or 0
    recommended = recommend_profile(memory_gb, cpu_count)
    checks: List[CheckResult] = []

    # 内存
    min_memory = PROFILE_MIN_MEMORY_GB.get(profile)
    if memory_gb is None:
        checks.append(CheckResult("内存", "warn", "无法读取总内存，跳过"))
    elif min_memory and memory_gb < min_memory:
        checks.append(
            CheckResult(
                "内存",
                "warn",
                f"{memory_gb} GB，低于 {profile} 建议的 {min_memory} GB；"
                "请改用更小的 profile 或减少 Spark executor",
            )
        )
    else:
        checks.append(CheckResult("内存", "ok", f"{memory_gb} GB"))

    # CPU
    recommended_vcpu = PROFILE_RECOMMENDED_VCPU.get(profile, 8)
    if cpu_count < recommended_vcpu:
        checks.append(
            CheckResult(
                "CPU",
                "warn",
                f"{cpu_count} vCPU，低于 {profile} 建议的 {recommended_vcpu} vCPU",
            )
        )
    else:
        checks.append(CheckResult("CPU", "ok", f"{cpu_count} vCPU"))

    # 磁盘
    for path in ("/data", "/"):
        if path != "/" and not Path(path).exists():
            continue
        free = disk_free_gb(path)
        if free is None:
            checks.append(CheckResult(f"磁盘 {path}", "warn", "无法读取剩余空间"))
        elif free < 30:
            checks.append(
                CheckResult(f"磁盘 {path}", "error", f"仅剩 {free} GB，至少需要 30 GB")
            )
        elif free < 60:
            checks.append(
                CheckResult(f"磁盘 {path}", "warn", f"剩余 {free} GB，建议 60 GB 以上")
            )
        else:
            checks.append(CheckResult(f"磁盘 {path}", "ok", f"剩余 {free} GB"))

    # 端口
    occupied = [port for port in REQUIRED_PORTS if not port_available(port)]
    if occupied:
        checks.append(
            CheckResult(
                "端口",
                "warn",
                f"已被占用: {', '.join(str(port) for port in occupied)}；"
                "若相关服务已启动可忽略",
            )
        )
    else:
        checks.append(CheckResult("端口", "ok", f"{', '.join(map(str, REQUIRED_PORTS))} 均可用"))

    # 关键命令
    missing = [name for name in REQUIRED_COMMANDS if shutil.which(name) is None]
    if missing:
        level = "info" if os.name == "nt" else "warn"
        detail = f"未找到: {', '.join(missing)}"
        if os.name == "nt":
            detail += "（Windows 本机属正常，请在 Ubuntu VM 上复检）"
        checks.append(CheckResult("命令", level, detail))
    else:
        checks.append(CheckResult("命令", "ok", "Java / Hadoop / Spark / Kafka / MySQL 均可用"))

    if recommended != profile:
        checks.append(
            CheckResult(
                "档位建议",
                "warn",
                f"当前 {profile}，按本机资源配置建议 {recommended}",
            )
        )
    else:
        checks.append(CheckResult("档位建议", "ok", f"{profile} 与当前资源匹配"))

    settings = Settings.from_env()
    settings.profile = profile

    return {
        "platform": platform.platform(),
        "profile": profile,
        "memory_gb": memory_gb,
        "cpu_count": cpu_count,
        "recommended_profile": recommended,
        "settings": settings.to_dict(),
        "checks": [asdict(check) for check in checks],
        "ok": not any(check.status == "error" for check in checks),
    }


def print_report(result: Dict[str, Any]) -> None:
    # 使用 ASCII 标记，避免 Windows 默认 GBK 控制台无法输出 emoji
    icons = {"ok": "[OK]", "info": "[INFO]", "warn": "[WARN]", "error": "[ERR]"}
    print("=" * 60)
    print("  TrendRadar 大数据环境体检")
    print("=" * 60)
    print(f"  系统: {result['platform']}")
    print(f"  Profile: {result['profile']}（推荐: {result['recommended_profile']}）")
    print()
    for index, check in enumerate(result["checks"], 1):
        icon = icons.get(check["status"], "•")
        print(f"  [{index}] {check['name']:<10} {icon} {check['detail']}")
    print()
    print(f"  结论: {'通过' if result['ok'] else '存在必须处理的问题'}")
    print("=" * 60)


def main(argv: Optional[List[str]] = None) -> int:
    force_utf8_stdio()

    parser = argparse.ArgumentParser(description="TrendRadar 大数据环境体检")
    parser.add_argument(
        "--profile",
        default=os.environ.get("BIGDATA_PROFILE", DEFAULT_PROFILE),
        choices=sorted(PROFILE_MIN_MEMORY_GB),
        help="待检查的资源配置档位",
    )
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args(argv)

    result = run_checks(args.profile)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print_report(result)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
