"""Internal stdio supervisor. Run only as an isolated Windows child process.

Its non-inheritable Job handle remains open for the supervisor's lifetime.
Provider processes join the same Job on creation, before any CLI code runs.
"""

from __future__ import annotations

import os
import subprocess
import sys


def main() -> int:
    if sys.platform != "win32" or len(sys.argv) < 2:
        return 125
    if not os.path.isabs(sys.argv[1]) or not sys.argv[1].casefold().endswith(".exe"):
        return 125
    import ctypes as c
    from ctypes import wintypes as w

    class BasicLimits(c.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", c.c_int64),
            ("PerJobUserTimeLimit", c.c_int64),
            ("LimitFlags", w.DWORD),
            ("MinimumWorkingSetSize", c.c_size_t),
            ("MaximumWorkingSetSize", c.c_size_t),
            ("ActiveProcessLimit", w.DWORD),
            ("Affinity", c.c_size_t),
            ("PriorityClass", w.DWORD),
            ("SchedulingClass", w.DWORD),
        ]

    class ExtendedLimits(c.Structure):
        _fields_ = [
            ("BasicLimitInformation", BasicLimits),
            ("IoInfo", c.c_uint64 * 6),
            ("ProcessMemoryLimit", c.c_size_t),
            ("JobMemoryLimit", c.c_size_t),
            ("PeakProcessMemoryUsed", c.c_size_t),
            ("PeakJobMemoryUsed", c.c_size_t),
        ]

    kernel = c.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.argtypes = (c.c_void_p, w.LPCWSTR)
    kernel.CreateJobObjectW.restype = w.HANDLE
    kernel.SetInformationJobObject.argtypes = (w.HANDLE, c.c_int, c.c_void_p, w.DWORD)
    kernel.SetInformationJobObject.restype = w.BOOL
    kernel.AssignProcessToJobObject.argtypes = (w.HANDLE, w.HANDLE)
    kernel.AssignProcessToJobObject.restype = w.BOOL
    kernel.GetCurrentProcess.argtypes = ()
    kernel.GetCurrentProcess.restype = w.HANDLE
    job = kernel.CreateJobObjectW(None, None)
    limits = ExtendedLimits()
    limits.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not job or not kernel.SetInformationJobObject(job, 9, c.byref(limits), c.sizeof(limits)):
        return 125
    if not kernel.AssignProcessToJobObject(job, kernel.GetCurrentProcess()):
        return 125
    # Leave the handle open until process exit. Closing it here would kill
    # this supervisor as well as its children and lose the CLI's exit status.
    return subprocess.run(
        sys.argv[1:], stdin=sys.stdin, stdout=sys.stdout, stderr=sys.stderr, check=False
    ).returncode


if __name__ == "__main__":
    sys.exit(main())
