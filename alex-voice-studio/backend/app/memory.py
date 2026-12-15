"""System and MLX memory monitoring for Apple Silicon unified memory."""

from __future__ import annotations

import gc
import platform
import subprocess
from typing import Any

import psutil

_PRESSURE_NAMES = {1: "normal", 2: "warning", 4: "critical"}


def _macos_pressure_level() -> int | None:
    if platform.system() != "Darwin":
        return None
    try:
        out = subprocess.run(
            ["sysctl", "-n", "kern.memorystatus_vm_pressure_level"],
            capture_output=True, text=True, timeout=2,
        )
        return int(out.stdout.strip())
    except Exception:
        return None


def _mlx_memory() -> dict[str, float] | None:
    try:
        import mlx.core as mx  # noqa: PLC0415 - optional, only on Apple Silicon
    except Exception:
        return None
    try:
        return {
            "active_gb": mx.get_active_memory() / 1e9,
            "peak_gb": mx.get_peak_memory() / 1e9,
            "cache_gb": mx.get_cache_memory() / 1e9,
        }
    except Exception:
        return None


def snapshot() -> dict[str, Any]:
    vm = psutil.virtual_memory()
    swap = psutil.swap_memory()
    proc = psutil.Process().memory_info()
    level = _macos_pressure_level()
    if level is not None:
        pressure = _PRESSURE_NAMES.get(level, "unknown")
    else:
        # Fallback heuristic for non-macOS hosts.
        pressure = "critical" if vm.percent >= 95 else "warning" if vm.percent >= 85 else "normal"
    return {
        "total_gb": vm.total / 1e9,
        "used_gb": (vm.total - vm.available) / 1e9,
        "available_gb": vm.available / 1e9,
        "percent": vm.percent,
        "swap_used_gb": swap.used / 1e9,
        "process_rss_gb": proc.rss / 1e9,
        "pressure": pressure,
        "mlx": _mlx_memory(),
    }


def release_memory() -> None:
    """Free Python garbage and MLX's buffer cache (keeps loaded weights)."""
    gc.collect()
    try:
        import mlx.core as mx  # noqa: PLC0415

        mx.clear_cache()
    except Exception:
        pass


def configure_mlx_limits(cache_limit_gb: float = 1.0) -> None:
    """Cap MLX's reusable buffer cache so it does not grow across long jobs."""
    try:
        import mlx.core as mx  # noqa: PLC0415

        mx.set_cache_limit(int(cache_limit_gb * 1e9))
    except Exception:
        pass
