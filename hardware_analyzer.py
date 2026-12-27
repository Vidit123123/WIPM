"""Hardware detection for WIPM's adaptive model manager.

Uses local operating-system information only. No hardware data is uploaded.
"""
import os
import platform
import re
import shutil
import subprocess
from pathlib import Path


def _memory_gb():
    system = platform.system()
    try:
        if system == "Linux":
            values = {}
            with open("/proc/meminfo", encoding="utf-8") as handle:
                for line in handle:
                    key, value = line.split(":", 1)
                    if key in ("MemTotal", "MemAvailable"):
                        values[key] = int(value.strip().split()[0]) * 1024
            return {
                "ram_total_gb": round(values["MemTotal"] / 1024**3, 2),
                "ram_available_gb": round(values.get("MemAvailable", 0) / 1024**3, 2),
            }
        if system == "Windows":
            import ctypes
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]
            status = MEMORYSTATUSEX()
            status.dwLength = ctypes.sizeof(status)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return {
                    "ram_total_gb": round(status.ullTotalPhys / 1024**3, 2),
                    "ram_available_gb": round(status.ullAvailPhys / 1024**3, 2),
                }
        if system == "Darwin":
            total = int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True).strip())
            stats = subprocess.check_output(["vm_stat"], text=True)
            size = int(re.search(r"page size of (\d+)", stats).group(1))
            pages = sum(int(n) for n in re.findall(
                r"Pages (?:free|inactive|speculative):\s+(\d+)", stats))
            return {"ram_total_gb": round(total / 1024**3, 2),
                    "ram_available_gb": round(pages * size / 1024**3, 2)}
    except (OSError, ValueError, IndexError, KeyError, subprocess.SubprocessError):
        pass
    return {"ram_total_gb": None, "ram_available_gb": None}


def _cpu_info():
    name = platform.processor() or platform.machine() or "Unknown"
    if platform.system() == "Linux":
        try:
            with open("/proc/cpuinfo", encoding="utf-8", errors="replace") as handle:
                for line in handle:
                    if line.lower().startswith("model name"):
                        name = line.split(":", 1)[1].strip()
                        break
        except OSError:
            pass
    return {"cpu": name, "logical_cores": os.cpu_count() or 1}


def _gpu_info():
    nvidia_smi = shutil.which("nvidia-smi")
    if nvidia_smi:
        try:
            output = subprocess.check_output(
                [nvidia_smi, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                text=True, timeout=3, stderr=subprocess.DEVNULL
            ).strip().splitlines()
            if output:
                name, _, memory = output[0].partition(",")
                return {"gpu": name.strip(), "vram_gb": round(float(memory.strip()) / 1024, 2)}
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
    lspci = shutil.which("lspci")
    if lspci:
        try:
            output = subprocess.check_output(
                [lspci], text=True, timeout=3, stderr=subprocess.DEVNULL
            )
            for line in output.splitlines():
                lower = line.lower()
                if ("vga compatible controller" in lower
                        or "3d controller" in lower
                        or "display controller" in lower):
                    return {"gpu": line.split(":", 2)[-1].strip(), "vram_gb": None}
        except (OSError, subprocess.SubprocessError):
            pass
    return {"gpu": "Not detected (or unsupported)", "vram_gb": None}


def detect_hardware():
    """Return a local hardware profile, including free space on the home drive."""
    profile = {"os": platform.platform(), **_memory_gb(), **_cpu_info(), **_gpu_info()}
    profile["apple_silicon"] = (platform.system() == "Darwin"
                                and platform.machine() == "arm64")
    folders = [os.environ.get("OLLAMA_MODELS"), "/usr/share/ollama", str(Path.home())]
    folder = next(f for f in folders if f and os.path.isdir(f))
    try:
        usage = shutil.disk_usage(folder)
        profile["disk_free_gb"] = round(usage.free / 1024**3, 2)
    except OSError:
        profile["disk_free_gb"] = None
    return profile
