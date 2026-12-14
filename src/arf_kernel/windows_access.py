"""Check the owner and discretionary access list of the Windows approval store.

Windows stat modes do not describe who may replace or read a grant. Check
the OS descriptor directly and refuse unrecognised permission formats.
"""

from __future__ import annotations

import stat
import sys
from pathlib import Path

from .routing.models import Hold

_PRIVATE = (
    "Hybrid needs a private local ARF home and approvals file. Use your own Windows account "
    "and check Properties → Security. Only the owner, SYSTEM and Administrators should have access."
)
_ADMIN = "S-1-5-32-544"
_SYSTEM = "S-1-5-18"


def _check_access(user: str, owner: str, entries: list[tuple[int, str]]) -> None:
    # Allow/deny ACEs only. A deny can never broaden the set of principals.
    # OWNER RIGHTS and CREATOR OWNER are common on inherited private folders.
    if not user or owner not in {user, _ADMIN} or not entries:
        raise Hold(_PRIVATE)
    allowed = {user, _ADMIN, _SYSTEM, "S-1-3-0", "S-1-3-4"}
    if any(kind != 1 and (kind != 0 or sid not in allowed) for kind, sid in entries):
        raise Hold(_PRIVATE)


if sys.platform == "win32":
    import ctypes as ct
    from ctypes import wintypes as wt

    def _descriptor(path: Path) -> tuple[str, str, list[tuple[int, str]]]:
        api = ct.WinDLL("advapi32", use_last_error=True)
        kernel = ct.WinDLL("kernel32", use_last_error=True)
        void = ct.c_void_p
        out = ct.POINTER(void)
        uint = wt.DWORD
        kernel.GetCurrentProcess.restype = wt.HANDLE
        kernel.GetDriveTypeW.argtypes = [wt.LPCWSTR]
        kernel.CloseHandle.argtypes = [wt.HANDLE]
        kernel.LocalFree.argtypes = [void]
        kernel.LocalFree.restype = void
        api.OpenProcessToken.argtypes = [wt.HANDLE, uint, out]
        api.GetTokenInformation.argtypes = [wt.HANDLE, ct.c_int, void, uint, ct.POINTER(uint)]
        api.ConvertSidToStringSidW.argtypes = [void, out]
        api.GetNamedSecurityInfoW.argtypes = [wt.LPCWSTR, ct.c_int, uint, out, out, out, out, out]
        api.GetNamedSecurityInfoW.restype = uint
        api.GetAce.argtypes = [void, uint, out]
        api.GetAclInformation.argtypes = [void, void, uint, ct.c_int]

        def sid_string(sid: int | None) -> str:
            value = void()
            if not sid or not api.ConvertSidToStringSidW(sid, ct.byref(value)):
                raise Hold(_PRIVATE)
            try:
                return ct.wstring_at(value)
            finally:
                kernel.LocalFree(value)

        if len(path.drive) != 2 or kernel.GetDriveTypeW(path.anchor) != 3:  # DRIVE_FIXED
            raise Hold(_PRIVATE)
        for item in (path, *path.parents):
            if item.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                raise Hold(_PRIVATE)
        token = void()
        if not api.OpenProcessToken(kernel.GetCurrentProcess(), 8, ct.byref(token)):  # TOKEN_QUERY
            raise Hold(_PRIVATE)
        try:
            size = uint()
            api.GetTokenInformation(token, 1, None, 0, ct.byref(size))  # TokenUser
            if not 0 < size.value <= 65536:
                raise Hold(_PRIVATE)
            buffer = ct.create_string_buffer(size.value)
            if not api.GetTokenInformation(token, 1, buffer, len(buffer), ct.byref(size)):
                raise Hold(_PRIVATE)
            user = sid_string(void.from_buffer(buffer).value)
        finally:
            kernel.CloseHandle(token)

        owner, acl, descriptor = void(), void(), void()
        # SE_FILE_OBJECT, OWNER_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION
        if api.GetNamedSecurityInfoW(
            str(path), 1, 5, ct.byref(owner), None, ct.byref(acl), None, ct.byref(descriptor)
        ):
            raise Hold(_PRIVATE)
        try:
            info = (uint * 3)()  # ACL_SIZE_INFORMATION
            if not acl or not api.GetAclInformation(acl, info, ct.sizeof(info), 2):
                raise Hold(_PRIVATE)
            entries: list[tuple[int, str]] = []
            for index in range(info[0]):
                ace = void()
                if not api.GetAce(acl, index, ct.byref(ace)) or not ace.value:
                    raise Hold(_PRIVATE)
                kind = ct.c_ubyte.from_address(ace.value).value
                # Only ACCESS_ALLOWED_ACE has a SID here after ACE_HEADER and ACCESS_MASK.
                entries.append((kind, sid_string(ace.value + 8) if kind == 0 else ""))
            return user, sid_string(owner.value), entries
        finally:
            kernel.LocalFree(descriptor)

else:

    def _descriptor(path: Path) -> tuple[str, str, list[tuple[int, str]]]:
        raise Hold(_PRIVATE)


def require_private(path: Path) -> None:
    if sys.platform != "win32" or not path.is_absolute() or ".." in path.parts:
        raise Hold(_PRIVATE)
    try:
        _check_access(*_descriptor(path))
    except OSError as exc:
        raise Hold(_PRIVATE) from exc
