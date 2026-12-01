"""CPU / RAM / disk / GPU ölçümü. GPU için nvidia-smi (sabit argümanlar, shell yok)."""
from __future__ import annotations

import shutil
import subprocess
import sys
import time
from typing import Any, Optional

import psutil

_gpu_cache: tuple[float, Optional[dict]] = (0.0, None)


def gpu_info(max_age: float = 2.0) -> Optional[dict]:
    global _gpu_cache
    now = time.time()
    if now - _gpu_cache[0] < max_age:
        return _gpu_cache[1]
    exe = shutil.which("nvidia-smi")
    info = None
    if exe:
        try:
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
            out = subprocess.run(
                [exe, "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu",
                 "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=4, creationflags=flags).stdout.strip().splitlines()
            if out:
                n, u, mu, mt, t = [x.strip() for x in out[0].split(",")]
                info = {"name": n, "util": _f(u), "mem_used": _f(mu), "mem_total": _f(mt), "temp": _f(t)}
        except (OSError, ValueError, subprocess.SubprocessError):
            info = None
    _gpu_cache = (now, info)
    return info


def _f(x: str) -> Optional[float]:
    try:
        return float(x)
    except ValueError:
        return None


def disks() -> list[dict]:
    out = []
    for part in psutil.disk_partitions(all=False):
        if "cdrom" in part.opts or not part.fstype:
            continue
        try:
            u = psutil.disk_usage(part.mountpoint)
        except OSError:
            continue
        out.append({"mount": part.mountpoint, "percent": u.percent, "used": u.used, "total": u.total})
    return out


def snapshot(include_gpu: bool = True) -> dict[str, Any]:
    vm = psutil.virtual_memory()
    freq = psutil.cpu_freq()
    return {
        "cpu": {"percent": psutil.cpu_percent(interval=None), "cores": psutil.cpu_count(logical=True),
                "freq": freq.current if freq else None},
        "ram": {"percent": vm.percent, "used": vm.used, "total": vm.total},
        "disks": disks(),
        "gpu": gpu_info() if include_gpu else None,
    }


def gb(n: float) -> str:
    return f"{n / 1024 ** 3:.1f} GB"


def format_status(s: dict, what: str = "all") -> str:
    lines = []
    if what in ("all", "cpu"):
        c = s["cpu"]
        f = f", {c['freq'] / 1000:.1f} GHz" if c.get("freq") else ""
        lines.append(f"**CPU:** %{c['percent']:.0f} ({c['cores']} çekirdek{f})")
    if what in ("all", "ram"):
        r = s["ram"]
        lines.append(f"**RAM:** %{r['percent']:.0f} ({gb(r['used'])} / {gb(r['total'])})")
    if what in ("all", "gpu"):
        g = s.get("gpu")
        if g:
            mem = f", VRAM {g['mem_used']:.0f}/{g['mem_total']:.0f} MB" if g.get("mem_total") else ""
            tmp = f", {g['temp']:.0f}°C" if g.get("temp") is not None else ""
            lines.append(f"**GPU:** {g['name']} %{(g['util'] or 0):.0f}{mem}{tmp}")
        else:
            lines.append("**GPU:** NVIDIA GPU bilgisi alınamadı (nvidia-smi bulunamadı).")
    if what in ("all", "disk"):
        for d in s["disks"]:
            lines.append(f"**Disk {d['mount']}:** %{d['percent']:.0f} ({gb(d['used'])} / {gb(d['total'])})")
    return "\n\n".join(lines)


def top_processes(n: int = 8) -> list[dict]:
    rows = []
    for p in psutil.process_iter(["name", "memory_info"]):
        try:
            mi = p.info["memory_info"]
            if mi:
                rows.append({"name": p.info["name"] or "?", "pid": p.pid, "rss": mi.rss})
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    rows.sort(key=lambda r: r["rss"], reverse=True)
    return rows[:n]
