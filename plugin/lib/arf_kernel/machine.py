"""What this computer has. The research lead reads it; the researcher is not asked.

Facts from the computer itself, and nothing else. "There is none" and "it could not be asked" are kept
apart, because a lead that takes "unknown" for "none" would plan the wrong study.
"""

from __future__ import annotations

import importlib.metadata
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from . import have

# The packages an AI or ML study most often needs. Only their presence and version are read; none is imported.
PACKAGES = (
    "torch",
    "tensorflow",
    "jax",
    "transformers",
    "datasets",
    "accelerate",
    "sentence-transformers",
    "faiss-cpu",
    "faiss-gpu",
    "scikit-learn",
    "numpy",
    "pandas",
    "rank-bm25",
)
GPU_QUESTION = ("--query-gpu=name,memory.total,memory.free", "--format=csv,noheader,nounits")


def _processor() -> str:
    if platform.system() == "Linux":
        try:
            for line in Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="replace").splitlines():
                if line.lower().startswith("model name"):
                    return line.split(":", 1)[1].strip()
        except OSError:
            pass
    return platform.processor() or platform.machine() or "not known"


def _memory() -> tuple[int, int]:
    """Memory in GB as (all of it, free now). -1 where the computer does not say."""
    if platform.system() == "Linux":
        try:
            seen = {}
            for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
                name, _, rest = line.partition(":")
                if rest.split() and rest.split()[0].isdigit():
                    seen[name] = int(rest.split()[0])
            return seen["MemTotal"] // 1048576, seen.get("MemAvailable", -1048576) // 1048576
        except (OSError, KeyError):
            pass
    if sys.platform == "win32":
        import ctypes as ct

        class Status(ct.Structure):
            # MEMORYSTATUSEX. The last five values describe pagefile and virtual memory.
            _fields_ = [
                ("length", ct.c_uint32),
                ("load", ct.c_uint32),
                ("total", ct.c_uint64),
                ("available", ct.c_uint64),
                ("unused", ct.c_uint64 * 5),
            ]

        state = Status()
        state.length = ct.sizeof(Status)
        query = ct.WinDLL("kernel32").GlobalMemoryStatusEx
        query.argtypes = [ct.POINTER(Status)]
        query.restype = ct.c_int
        if query(ct.byref(state)):
            return state.total // 2**30, state.available // 2**30
        return -1, -1
    try:
        return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") // 2**30, -1
    except (ValueError, OSError, AttributeError):
        return -1, -1


def _gpus() -> tuple[list[dict[str, Any]], str]:
    """The NVIDIA GPUs, and a note: "" when they could be read, else "none", "apple" or "unknown"."""
    if sys.platform == "win32":
        from .host import windows_provider

        program = windows_provider("nvidia-smi")
    else:
        program = shutil.which("nvidia-smi")
    if program is None:
        apple = platform.system() == "Darwin" and platform.machine() == "arm64"
        return [], "apple" if apple else "none"
    try:
        done = subprocess.run(  # noqa: S603 - a fixed question to the GPU driver's own program
            [program, *GPU_QUESTION],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return [], "unknown"
    found = []
    for line in done.stdout.strip().splitlines():
        parts = [part.strip() for part in line.split(",")]
        if len(parts) != 3 or not (parts[1].isdigit() and parts[2].isdigit()):
            return [], "unknown"
        found.append({"name": parts[0], "total_gb": int(parts[1]) // 1024, "free_gb": int(parts[2]) // 1024})
    if done.returncode != 0 or not found:
        return [], "unknown"
    return found, ""


def _packages() -> dict[str, str]:
    out = {}
    for name in PACKAGES:
        try:
            out[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            continue
    return out


def look(folder: Path) -> dict[str, Any]:
    memory, free = _memory()
    gpus, note = _gpus()
    try:
        disk = shutil.disk_usage(folder).free // 2**30
    except OSError:
        disk = -1
    return {
        "processor": _processor(),
        "cpu_cores": os.cpu_count() or 1,
        "memory_gb": memory,
        "memory_free_gb": free,
        "gpus": gpus,
        "gpu_note": note,
        "disk_free_gb": disk,
        "python": platform.python_version(),
        "packages": _packages(),
        "system": f"{platform.system()} {platform.machine()}",
    }


def _gb(value: int) -> str:
    return "not known" if value < 0 else f"{value} GB"


def report(seen: dict[str, Any]) -> str:
    lines = [
        "What this computer has:",
        f"Processor: {seen['processor']}, {seen['cpu_cores']} cores",
        f"Memory: {_gb(seen['memory_gb'])}"
        + (f", {seen['memory_free_gb']} GB free now" if seen["memory_free_gb"] >= 0 else ""),
    ]
    for number, gpu in enumerate(seen["gpus"], start=1):
        lines.append(f"GPU {number}: {gpu['name']}, {gpu['total_gb']} GB, {gpu['free_gb']} GB free now")
    if seen["gpu_note"] == "none":
        lines.append("GPU: No NVIDIA GPU was found on this computer.")
    elif seen["gpu_note"] == "apple":
        lines.append(
            "GPU: No NVIDIA GPU was found. This is an Apple computer with its own graphics chip, which some ML packages can use (MPS)."
        )
    elif seen["gpu_note"] == "unknown":
        lines.append(
            "GPU: A GPU program is installed, but it could not be asked. Whether a GPU can be used here is not known."
        )
    lines.append(f"Free disk space for this study: {_gb(seen['disk_free_gb'])}")
    lines.append(f"Python: {seen['python']} (the python3 that runs arf)")
    packages = ", ".join(f"{name} {version}" for name, version in seen["packages"].items())
    lines.append(
        "Installed for AI and ML work: "
        + (packages or "none of the usual packages (torch, transformers, ...)")
    )
    found = have.models()
    if found:
        names = ", ".join(m["name"] for m in found[:12]) + (
            f", and {len(found) - 12} more" if len(found) > 12 else ""
        )
        lines.append(f"Models and datasets downloaded already: {names}")
    lines.append(
        "Before you reserve an install or a download, ask what is here: arf have NAME. Do not download a "
        "package or a model that is on this computer already, and do not make a new environment or a new "
        "cache folder for it."
    )
    lines.append(f"System: {seen['system']}")
    lines += [
        "",
        "The researcher was not asked for any of this. Do not ask them about it. Tell them what can run on this",
        "computer, what would be slow, and what would need more than is here.",
    ]
    return "\n".join(lines)
