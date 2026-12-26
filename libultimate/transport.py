"""Cross-platform lock-step IPC transports (Windows Named Pipes, POSIX AF_UNIX, TCP)."""
from __future__ import annotations

import ctypes
import os
import socket
import tempfile
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import urlparse


class ProcessExitedError(RuntimeError):
    """Raised when the OpenSmash worker process exits unexpectedly while waiting on IPC."""

    def __init__(self, returncode: int, message: str = "", *, log_tail: str = ""):
        self.returncode = int(returncode)
        self.log_tail = log_tail
        full = message or f"OpenSmash worker process exited unexpectedly with code {self.returncode}"
        if log_tail:
            full = f"{full}\n--- worker.log (tail) ---\n{log_tail}"
        super().__init__(full)


class IPCTransport(ABC):
    """Abstract lock-step byte-stream server transport."""

    def __init__(self, endpoint: str, *, poll_interval: float = 0.25):
        self._endpoint = endpoint
        self.poll_interval = max(0.02, float(poll_interval))

    @property
    def endpoint(self) -> str:
        return self._endpoint

    @property
    @abstractmethod
    def is_open(self) -> bool: ...

    @abstractmethod
    def listen(self) -> None: ...

    @abstractmethod
    def accept(
        self,
        timeout: Optional[float] = None,
        *,
        check_alive: Optional[Callable[[], None]] = None,
    ) -> None: ...

    @abstractmethod
    def read_exact(
        self,
        n: int,
        timeout: Optional[float] = None,
        *,
        check_alive: Optional[Callable[[], None]] = None,
    ) -> Optional[bytes]: ...

    @abstractmethod
    def write_all(
        self,
        data: bytes,
        timeout: Optional[float] = None,
        *,
        check_alive: Optional[Callable[[], None]] = None,
    ) -> None: ...

    @abstractmethod
    def close(self) -> None: ...


# ---------------------------------------------------------------------------
# Windows Named Pipe transport
# ---------------------------------------------------------------------------
if os.name == "nt":
    import ctypes.wintypes as wt

    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    FILE_FLAG_OVERLAPPED = 0x40000000
    PIPE_ACCESS_DUPLEX = 0x00000003
    PIPE_TYPE_BYTE = 0x00000000
    PIPE_READMODE_BYTE = 0x00000000
    PIPE_WAIT = 0x00000000
    PIPE_UNLIMITED_INSTANCES = 255
    ERROR_IO_PENDING = 997
    ERROR_PIPE_CONNECTED = 535
    ERROR_BROKEN_PIPE = 109
    ERROR_NO_DATA = 232
    WAIT_OBJECT_0 = 0
    WAIT_TIMEOUT = 0x102
    INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

    class OVERLAPPED(ctypes.Structure):
        _fields_ = [
            ("Internal", ctypes.c_size_t),
            ("InternalHigh", ctypes.c_size_t),
            ("Offset", wt.DWORD),
            ("OffsetHigh", wt.DWORD),
            ("hEvent", wt.HANDLE),
        ]

    _k32.CreateNamedPipeA.argtypes = [
        wt.LPCSTR, wt.DWORD, wt.DWORD, wt.DWORD, wt.DWORD, wt.DWORD, wt.DWORD, ctypes.c_void_p,
    ]
    _k32.CreateNamedPipeA.restype = wt.HANDLE
    _k32.ConnectNamedPipe.argtypes = [wt.HANDLE, ctypes.POINTER(OVERLAPPED)]
    _k32.ConnectNamedPipe.restype = wt.BOOL
    _k32.ReadFile.argtypes = [
        wt.HANDLE, ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD), ctypes.POINTER(OVERLAPPED),
    ]
    _k32.ReadFile.restype = wt.BOOL
    _k32.WriteFile.argtypes = [
        wt.HANDLE, ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD), ctypes.POINTER(OVERLAPPED),
    ]
    _k32.WriteFile.restype = wt.BOOL
    _k32.GetOverlappedResult.argtypes = [
        wt.HANDLE, ctypes.POINTER(OVERLAPPED), ctypes.POINTER(wt.DWORD), wt.BOOL,
    ]
    _k32.GetOverlappedResult.restype = wt.BOOL
    _k32.CreateEventW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.BOOL, wt.LPCWSTR]
    _k32.CreateEventW.restype = wt.HANDLE
    _k32.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]
    _k32.WaitForSingleObject.restype = wt.DWORD
    _k32.ResetEvent.argtypes = [wt.HANDLE]
    _k32.ResetEvent.restype = wt.BOOL
    _k32.CancelIo.argtypes = [wt.HANDLE]
    _k32.CancelIo.restype = wt.BOOL
    _k32.DisconnectNamedPipe.argtypes = [wt.HANDLE]
    _k32.DisconnectNamedPipe.restype = wt.BOOL
    _k32.CloseHandle.argtypes = [wt.HANDLE]
    _k32.CloseHandle.restype = wt.BOOL
else:  # pragma: no cover - non-Windows placeholder
    INVALID_HANDLE_VALUE = -1


class WindowsPipeTransport(IPCTransport):
    """Win32 overlapped Named Pipe server transport (``\\\\.\\pipe\\...``)."""

    def __init__(self, pipe_name: str, *, poll_interval: float = 0.25):
        if os.name != "nt":
            raise RuntimeError("WindowsPipeTransport is only supported on Windows")
        super().__init__(pipe_name, poll_interval=poll_interval)
        self._pipe = INVALID_HANDLE_VALUE
        self._event = None

    @property
    def is_open(self) -> bool:
        return self._pipe != INVALID_HANDLE_VALUE

    def listen(self) -> None:
        if self._pipe != INVALID_HANDLE_VALUE:
            return
        handle = _k32.CreateNamedPipeA(
            self._endpoint.encode("ascii"),
            PIPE_ACCESS_DUPLEX | FILE_FLAG_OVERLAPPED,
            PIPE_TYPE_BYTE | PIPE_READMODE_BYTE | PIPE_WAIT,
            PIPE_UNLIMITED_INSTANCES,
            4096,
            4096,
            0,
            None,
        )
        if handle == INVALID_HANDLE_VALUE or not handle:
            err = ctypes.get_last_error()
            raise OSError(err, f"CreateNamedPipeA({self._endpoint}) failed")
        self._pipe = handle
        self._event = _k32.CreateEventW(None, True, False, None)
        if not self._event:
            err = ctypes.get_last_error()
            self.close()
            raise OSError(err, "CreateEventW failed")

    def _wait_event(
        self,
        timeout: Optional[float],
        what: str,
        *,
        check_alive: Optional[Callable[[], None]] = None,
    ) -> None:
        deadline = None if timeout is None else (time.monotonic() + float(timeout))
        try:
            while True:
                if deadline is not None:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        _k32.CancelIo(self._pipe)
                        if check_alive is not None:
                            check_alive()
                        raise TimeoutError(f"timed out waiting for {what} ({timeout:.1f}s)")
                    slice_s = min(remaining, self.poll_interval)
                else:
                    slice_s = self.poll_interval
                ms = max(1, int(slice_s * 1000))
                w = _k32.WaitForSingleObject(self._event, ms)
                if w == WAIT_OBJECT_0:
                    return
                if w == WAIT_TIMEOUT:
                    if check_alive is not None:
                        check_alive()
                    continue
                err = ctypes.get_last_error()
                raise OSError(err, f"WaitForSingleObject failed while waiting for {what}")
        except BaseException:
            _k32.CancelIo(self._pipe)
            raise

    def accept(
        self,
        timeout: Optional[float] = None,
        *,
        check_alive: Optional[Callable[[], None]] = None,
    ) -> None:
        self.listen()
        if check_alive is not None:
            check_alive()
        ov = OVERLAPPED()
        ov.hEvent = self._event
        _k32.ResetEvent(self._event)
        ok = _k32.ConnectNamedPipe(self._pipe, ctypes.byref(ov))
        if ok:
            return
        err = ctypes.get_last_error()
        if err == ERROR_PIPE_CONNECTED:
            return
        if err != ERROR_IO_PENDING:
            raise OSError(err, "ConnectNamedPipe failed")
        self._wait_event(timeout, "IPC client connection", check_alive=check_alive)
        got = wt.DWORD(0)
        if not _k32.GetOverlappedResult(self._pipe, ctypes.byref(ov), ctypes.byref(got), True):
            err = ctypes.get_last_error()
            if err not in (ERROR_PIPE_CONNECTED, ERROR_BROKEN_PIPE):
                raise OSError(err, "GetOverlappedResult(ConnectNamedPipe) failed")

    def read_exact(
        self,
        n: int,
        timeout: Optional[float] = None,
        *,
        check_alive: Optional[Callable[[], None]] = None,
    ) -> Optional[bytes]:
        deadline = None if timeout is None else (time.monotonic() + float(timeout))
        out = bytearray()
        while len(out) < n:
            remaining: Optional[float] = None
            if deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    if check_alive is not None:
                        check_alive()
                    raise TimeoutError(f"timed out reading {n} bytes ({len(out)} received)")
            buf = ctypes.create_string_buffer(n - len(out))
            got = wt.DWORD(0)
            ov = OVERLAPPED()
            ov.hEvent = self._event
            _k32.ResetEvent(self._event)
            ok = _k32.ReadFile(self._pipe, buf, n - len(out), ctypes.byref(got), ctypes.byref(ov))
            if not ok:
                err = ctypes.get_last_error()
                if err in (ERROR_BROKEN_PIPE, ERROR_NO_DATA):
                    return None if not out else bytes(out)
                if err != ERROR_IO_PENDING:
                    raise OSError(err, "ReadFile failed")
                self._wait_event(remaining, "IPC state packet", check_alive=check_alive)
                if not _k32.GetOverlappedResult(self._pipe, ctypes.byref(ov), ctypes.byref(got), True):
                    err2 = ctypes.get_last_error()
                    if err2 in (ERROR_BROKEN_PIPE, ERROR_NO_DATA):
                        return None if not out else bytes(out)
                    raise OSError(err2, "GetOverlappedResult(ReadFile) failed")
            chunk = buf.raw[: got.value]
            if not chunk:
                return None if not out else bytes(out)
            out.extend(chunk)
        return bytes(out)

    def write_all(
        self,
        data: bytes,
        timeout: Optional[float] = None,
        *,
        check_alive: Optional[Callable[[], None]] = None,
    ) -> None:
        deadline = None if timeout is None else (time.monotonic() + float(timeout))
        sent = 0
        while sent < len(data):
            remaining: Optional[float] = None
            if deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    if check_alive is not None:
                        check_alive()
                    raise TimeoutError("timed out writing ActionPacket")
            chunk = data[sent:]
            buf = ctypes.create_string_buffer(chunk, len(chunk))
            wrote = wt.DWORD(0)
            ov = OVERLAPPED()
            ov.hEvent = self._event
            _k32.ResetEvent(self._event)
            ok = _k32.WriteFile(self._pipe, buf, len(chunk), ctypes.byref(wrote), ctypes.byref(ov))
            if not ok:
                err = ctypes.get_last_error()
                if err != ERROR_IO_PENDING:
                    raise OSError(err, "WriteFile failed")
                self._wait_event(remaining, "IPC action packet", check_alive=check_alive)
                if not _k32.GetOverlappedResult(self._pipe, ctypes.byref(ov), ctypes.byref(wrote), True):
                    err2 = ctypes.get_last_error()
                    raise OSError(err2, "GetOverlappedResult(WriteFile) failed")
            if wrote.value == 0:
                raise OSError("WriteFile wrote 0 bytes")
            sent += wrote.value

    def close(self) -> None:
        if self._pipe != INVALID_HANDLE_VALUE:
            # CloseHandle without DisconnectNamedPipe lets a connected client drain any
            # final buffered bytes (such as ActionFlags.SHUTDOWN) cleanly before seeing EOF.
            _k32.CloseHandle(self._pipe)
            self._pipe = INVALID_HANDLE_VALUE
        if self._event:
            _k32.CloseHandle(self._event)
            self._event = None


# ---------------------------------------------------------------------------
# Stream-socket base (shared by POSIX AF_UNIX and cross-platform TCP)
# ---------------------------------------------------------------------------
class _SocketTransport(IPCTransport):
    def __init__(self, endpoint: str, *, poll_interval: float = 0.25):
        super().__init__(endpoint, poll_interval=poll_interval)
        self._server: Optional[socket.socket] = None
        self._conn: Optional[socket.socket] = None

    @property
    def is_open(self) -> bool:
        return self._server is not None or self._conn is not None

    def accept(
        self,
        timeout: Optional[float] = None,
        *,
        check_alive: Optional[Callable[[], None]] = None,
    ) -> None:
        self.listen()
        assert self._server is not None
        if self._conn is not None:
            return
        deadline = None if timeout is None else (time.monotonic() + float(timeout))
        while True:
            if check_alive is not None:
                check_alive()
            if deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError(f"timed out waiting for IPC client connection ({timeout:.1f}s)")
                slice_s = min(remaining, self.poll_interval)
            else:
                slice_s = self.poll_interval
            self._server.settimeout(slice_s)
            try:
                conn, _addr = self._server.accept()
                if conn.family == socket.AF_INET:
                    try:
                        conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                    except OSError:
                        pass
                self._conn = conn
                return
            except socket.timeout:
                continue

    def read_exact(
        self,
        n: int,
        timeout: Optional[float] = None,
        *,
        check_alive: Optional[Callable[[], None]] = None,
    ) -> Optional[bytes]:
        if self._conn is None:
            return None
        deadline = None if timeout is None else (time.monotonic() + float(timeout))
        out = bytearray()
        while len(out) < n:
            if deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    if check_alive is not None:
                        check_alive()
                    raise TimeoutError(f"timed out reading {n} bytes ({len(out)} received)")
                slice_s = min(remaining, self.poll_interval)
            else:
                slice_s = self.poll_interval
            self._conn.settimeout(slice_s)
            try:
                chunk = self._conn.recv(n - len(out))
            except socket.timeout:
                if check_alive is not None:
                    check_alive()
                continue
            except (ConnectionResetError, BrokenPipeError):
                return None if not out else bytes(out)
            if not chunk:
                return None if not out else bytes(out)
            out.extend(chunk)
        return bytes(out)

    def write_all(
        self,
        data: bytes,
        timeout: Optional[float] = None,
        *,
        check_alive: Optional[Callable[[], None]] = None,
    ) -> None:
        if self._conn is None:
            raise OSError("IPC socket is not connected")
        deadline = None if timeout is None else (time.monotonic() + float(timeout))
        view = memoryview(data)
        sent = 0
        while sent < len(data):
            if deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    if check_alive is not None:
                        check_alive()
                    raise TimeoutError("timed out writing ActionPacket")
                slice_s = min(remaining, self.poll_interval)
            else:
                slice_s = self.poll_interval
            self._conn.settimeout(slice_s)
            try:
                wrote = self._conn.send(view[sent:])
            except socket.timeout:
                if check_alive is not None:
                    check_alive()
                continue
            if wrote <= 0:
                raise OSError("socket.send wrote 0 bytes")
            sent += wrote

    def close(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            except OSError:
                pass
            self._conn = None
        if self._server is not None:
            try:
                self._server.close()
            except OSError:
                pass
            self._server = None


class UnixSocketTransport(_SocketTransport):
    """POSIX Unix domain socket transport (Linux / macOS / Windows 10+ AF_UNIX)."""

    def __init__(self, socket_path: str, *, poll_interval: float = 0.25):
        if not hasattr(socket, "AF_UNIX"):
            raise RuntimeError("AF_UNIX sockets are not supported on this Python build")
        clean = socket_path[len("unix://") :] if socket_path.startswith("unix://") else socket_path
        self.socket_path = Path(clean)
        super().__init__(str(self.socket_path), poll_interval=poll_interval)

    def listen(self) -> None:
        if self._server is not None:
            return
        self.socket_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self.socket_path.unlink()
        except FileNotFoundError:
            pass
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        srv.bind(str(self.socket_path))
        srv.listen(1)
        self._server = srv

    def close(self) -> None:
        super().close()
        try:
            self.socket_path.unlink()
        except OSError:
            pass


class TcpTransport(_SocketTransport):
    """Cross-platform localhost TCP transport (``tcp://127.0.0.1:<port>``).

    Useful across Windows, Linux, macOS, and WSL2-to-Windows setups. Pass port ``0`` to
    let the OS choose a free ephemeral port (``transport.endpoint`` updates after ``listen()``).
    """

    def __init__(self, endpoint: str, *, poll_interval: float = 0.25):
        parsed = urlparse(endpoint if "://" in endpoint else f"tcp://{endpoint}")
        self.host = parsed.hostname or "127.0.0.1"
        self.port = int(parsed.port if parsed.port is not None else 0)
        super().__init__(f"tcp://{self.host}:{self.port}", poll_interval=poll_interval)

    def listen(self) -> None:
        if self._server is not None:
            return
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((self.host, self.port))
        srv.listen(1)
        self._server = srv
        actual_host, actual_port = srv.getsockname()[:2]
        self.host = str(actual_host)
        self.port = int(actual_port)
        self._endpoint = f"tcp://{self.host}:{self.port}"


def default_endpoint(worker_id: int) -> str:
    """Return the default platform-appropriate IPC endpoint string for ``worker_id``."""
    wid = int(worker_id)
    if os.name == "nt":
        return rf"\\.\pipe\ssbu_ipc_{wid}"
    return str(Path(tempfile.gettempdir()) / f"ssbu_ipc_{wid}.sock")


def make_transport(
    endpoint: Optional[str],
    worker_id: int = 0,
    *,
    poll_interval: float = 0.25,
) -> IPCTransport:
    """Instantiate the appropriate :class:`IPCTransport` for ``endpoint`` and OS."""
    ep = default_endpoint(worker_id) if endpoint is None else str(endpoint)
    lower = ep.lower()
    if lower.startswith("tcp://"):
        return TcpTransport(ep, poll_interval=poll_interval)
    if lower.startswith("unix://") or (os.name != "nt" and not ep.startswith("\\\\.\\pipe\\")):
        return UnixSocketTransport(ep, poll_interval=poll_interval)
    if ep.startswith("\\\\.\\pipe\\") or os.name == "nt":
        return WindowsPipeTransport(ep, poll_interval=poll_interval)
    return UnixSocketTransport(ep, poll_interval=poll_interval)


__all__ = [
    "ProcessExitedError",
    "IPCTransport",
    "WindowsPipeTransport",
    "UnixSocketTransport",
    "TcpTransport",
    "default_endpoint",
    "make_transport",
]
