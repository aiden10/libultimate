"""Launch and drive OpenSmash-Ultimate workers over the named-pipe IPC bridge.

Supports both:
  1. A libmelee-style imperative loop (``console.run()`` -> ``console.connect()`` ->
     ``console.step()`` + ``controller.flush()`` / ``console.send()``).
  2. High-throughput callback loops (``console.serve(policy)`` and
     ``console.serve_matches(policy, matches=...)``).
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import os
import random
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Set, Union

from .config import ConsoleConfig
from .controller import Controller, ControllerAction, PortController, make_action_packet
from .enums import ActionFlags, MatchState, Port
from .gamestate import (
    ACTION_PACKET_SIZE,
    STATE_PACKET_SIZE,
    GameState,
    unpack_state_packet,
)
from .match import (
    DEFAULT_MENU_SEQUENCE,
    MatchConfig,
    build_debug_match,
    default_menu_sequence,
    default_multi_menu_sequence,
    format_match_entry,
)
from .save import complete_worker_save

if os.name != "nt":
    raise ImportError("libultimate.console currently supports Windows named pipes only")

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


class ConfigurationError(FileNotFoundError):
    """Raised when OpenSmash-Ultimate executable or native bridge mods cannot be located."""


@dataclass
class MatchRecord:
    """Summary of one completed (or partial) match observed over IPC."""

    match_id: int
    first_packet_index: int
    last_packet_index: int
    packet_count: int = 0
    first_frame: int = 0
    last_frame: int = 0
    min_frame: int = 0
    max_frame: int = 0
    frame_contiguous: bool = True
    saw_results: bool = False
    winner_port: int = -1
    stage_id: int = 0
    first_state: Optional[GameState] = None
    last_state: Optional[GameState] = None


def _write_match_list(path: Path, matches: Iterable) -> int:
    lines = [format_match_entry(m) for m in matches]
    lines = [ln for ln in lines if ln]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return len(lines)


def _count_match_list(path: Path) -> int:
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return 0
    return sum(1 for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#"))


def _default_workers_base() -> Path:
    env_dir = os.environ.get("LIBULTIMATE_WORKERS_DIR")
    if env_dir:
        return Path(env_dir)
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        return Path(local_app_data) / "libultimate" / "workers"
    return Path.home() / ".cache" / "libultimate" / "workers"


def _bundled_mods_dir() -> Optional[Path]:
    candidate = Path(__file__).resolve().parent / "mods"
    if candidate.is_dir() and any(candidate.iterdir()):
        return candidate
    return None


class Console:
    """Launches one OpenSmash-Ultimate worker and serves its lock-step named pipe.

    Paths can be provided explicitly or configured via environment variables:
      * ``OPENSMASH_PATH`` (or ``LIBULTIMATE_OPENSMASH_PATH``): OpenSmash-Ultimate root dir
      * ``LIBULTIMATE_EXE``: explicit path to ``ssbu.exe``
      * ``LIBULTIMATE_MODS_DIR``: directory containing the native ControlModule bridge mod
      * ``LIBULTIMATE_WORKERS_DIR``: base directory for isolated per-worker save/cache dirs
    """

    def __init__(
        self,
        worker_id: Optional[Union[int, ConsoleConfig]] = None,
        *,
        config: Optional[ConsoleConfig] = None,
        opensmash_path: Optional[Union[str, Path]] = None,
        ssbu_root: Optional[Union[str, Path]] = None,
        ssbu_ai_root: Optional[Union[str, Path]] = None,
        exe: Optional[Union[str, Path]] = None,
        mods_dir: Optional[Union[str, Path]] = None,
        worker_root: Optional[Union[str, Path]] = None,
        save_template: Optional[Union[str, Path]] = None,
        shader_cache_template: Optional[Union[str, Path]] = None,
        copy_shader_cache: Optional[bool] = None,
        read_timeout: Optional[float] = None,
        connect_timeout: Optional[float] = None,
        pipe_name: Optional[str] = None,
    ):
        if isinstance(worker_id, ConsoleConfig):
            if config is not None:
                raise TypeError("cannot pass ConsoleConfig both positionally and as config=")
            config = worker_id
            worker_id = None

        cfg = config.replace() if config is not None else ConsoleConfig()
        self.config: ConsoleConfig = cfg

        self.worker_id = int(cfg.worker_id if worker_id is None else worker_id)

        # Resolve OpenSmash-Ultimate root and ssbu.exe
        ai_root_arg = ssbu_ai_root if ssbu_ai_root is not None else cfg.ssbu_ai_root
        explicit_ai_root = Path(ai_root_arg) if ai_root_arg is not None else None
        self.ssbu_ai_root = explicit_ai_root or Path(__file__).resolve().parent.parent

        env_opensmash = os.environ.get("OPENSMASH_PATH") or os.environ.get("LIBULTIMATE_OPENSMASH_PATH")
        env_exe = os.environ.get("LIBULTIMATE_EXE")
        raw_root = (
            opensmash_path
            if opensmash_path is not None
            else (ssbu_root if ssbu_root is not None else cfg.opensmash_path)
        )
        exe_arg = exe if exe is not None else cfg.exe

        resolved_exe: Optional[Path] = (
            Path(exe_arg) if exe_arg is not None else (Path(env_exe) if env_exe else None)
        )
        if raw_root is not None:
            resolved_root = Path(raw_root)
        elif env_opensmash:
            resolved_root = Path(env_opensmash)
        elif resolved_exe is not None:
            resolved_root = (
                resolved_exe.parent.parent
                if resolved_exe.parent.name.lower() == "build"
                else resolved_exe.parent
            )
        else:
            resolved_root = self.ssbu_ai_root.parent / "OpenSmash-Ultimate"

        self.ssbu_root: Path = resolved_root
        self.opensmash_path: Path = resolved_root

        if resolved_exe is not None:
            self.exe = resolved_exe
        else:
            direct_exe = self.ssbu_root / "ssbu.exe"
            build_exe = self.ssbu_root / "build" / "ssbu.exe"
            self.exe = direct_exe if direct_exe.is_file() and not build_exe.is_file() else build_exe

        # Resolve mods directory (explicit -> config -> env -> bundled -> legacy ssbu_ai_root -> opensmash/mods)
        env_mods = os.environ.get("LIBULTIMATE_MODS_DIR")
        mods_arg = mods_dir if mods_dir is not None else cfg.mods_dir
        if mods_arg is not None:
            self.mods_dir = Path(mods_arg)
        elif env_mods:
            self.mods_dir = Path(env_mods)
        else:
            bundled = _bundled_mods_dir()
            if bundled is not None:
                self.mods_dir = bundled
            elif explicit_ai_root is not None:
                self.mods_dir = explicit_ai_root / "mods"
            elif (self.ssbu_ai_root / "mods").is_dir():
                self.mods_dir = self.ssbu_ai_root / "mods"
            else:
                self.mods_dir = self.ssbu_root / "mods"

        # Resolve per-worker isolation directory
        worker_root_arg = worker_root if worker_root is not None else cfg.worker_root
        if worker_root_arg is not None:
            self.worker_root = Path(worker_root_arg)
        elif explicit_ai_root is not None:
            self.worker_root = explicit_ai_root / "data" / "workers" / f"w{self.worker_id}"
        else:
            self.worker_root = _default_workers_base() / f"w{self.worker_id}"

        save_tpl_arg = save_template if save_template is not None else cfg.save_template
        shader_tpl_arg = (
            shader_cache_template if shader_cache_template is not None else cfg.shader_cache_template
        )
        self.save_template = Path(save_tpl_arg or self.ssbu_root / "save")
        self.shader_cache_template = Path(shader_tpl_arg or self.ssbu_root / "dump" / "shadercache")
        self.copy_shader_cache = bool(
            cfg.copy_shader_cache if copy_shader_cache is None else copy_shader_cache
        )
        self.read_timeout = float(cfg.read_timeout if read_timeout is None else read_timeout)
        self.connect_timeout = float(
            cfg.connect_timeout if connect_timeout is None else connect_timeout
        )

        pipe_arg = pipe_name if pipe_name is not None else cfg.pipe_name
        self.pipe_name = pipe_arg if pipe_arg is not None else rf"\\.\pipe\ssbu_ipc_{self.worker_id}"
        self._pipe = INVALID_HANDLE_VALUE
        self._event = None
        self._proc: Optional[subprocess.Popen] = None
        self._log_file = None
        self.log_path: Optional[Path] = None
        self.frames_received = 0
        self.last_state: Optional[GameState] = None
        self.states: List[GameState] = []
        self.expected_matches: Optional[int] = None
        self.debug_match_list_path: Optional[Path] = None
        self.inter_match_timeout: float = max(self.read_timeout, 120.0)

        # Imperative step()/flush() state
        self._controllers: Dict[Port, PortController] = {}
        self._staged_controller: Controller = Controller()
        self._flushed_ports: Set[Port] = set()
        self._pending_frame: Optional[int] = None
        self._pending_flags: int = int(ActionFlags.NONE)
        self._shutdown_sent: bool = False

    # ---- controller registration (libmelee-style API) ---------------------
    def controller(self, port: Union[Port, int] = Port.P1) -> PortController:
        """Create (or return the existing) :class:`PortController` bound to ``port``."""
        p = Port(int(port))
        existing = self._controllers.get(p)
        if existing is not None:
            return existing
        return PortController(console=self, port=p)

    def _register_controller(self, ctrl: PortController) -> None:
        self._controllers[ctrl.port] = ctrl

    def _unregister_controller(self, ctrl: PortController) -> None:
        if self._controllers.get(ctrl.port) is ctrl:
            del self._controllers[ctrl.port]

    def _flush_port(
        self,
        port: Port,
        action: ControllerAction,
        *,
        flags: Union[ActionFlags, int] = ActionFlags.NONE,
    ) -> bool:
        self._staged_controller.set(port, action)
        self._pending_flags |= int(flags)
        self._flushed_ports.add(port)
        if self._pending_frame is None:
            return False
        registered = set(self._controllers.keys())
        if not registered or registered.issubset(self._flushed_ports):
            self.send(self._staged_controller, flags=self._pending_flags)
            return True
        return False

    # ---- named pipe -------------------------------------------------------
    def create_pipe(self) -> None:
        if self._pipe != INVALID_HANDLE_VALUE:
            return
        handle = _k32.CreateNamedPipeA(
            self.pipe_name.encode("ascii"),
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
            raise OSError(err, f"CreateNamedPipeA({self.pipe_name}) failed")
        self._pipe = handle
        self._event = _k32.CreateEventW(None, True, False, None)
        if not self._event:
            err = ctypes.get_last_error()
            self.close()
            raise OSError(err, "CreateEventW failed")

    def _wait_event(self, timeout: float, what: str) -> None:
        ms = max(1, int(timeout * 1000))
        w = _k32.WaitForSingleObject(self._event, ms)
        if w == WAIT_TIMEOUT:
            _k32.CancelIo(self._pipe)
            raise TimeoutError(f"timed out waiting for {what} ({timeout:.1f}s)")
        if w != WAIT_OBJECT_0:
            err = ctypes.get_last_error()
            _k32.CancelIo(self._pipe)
            raise OSError(err, f"WaitForSingleObject failed while waiting for {what}")

    def connect(self, timeout: Optional[float] = None) -> bool:
        """Wait for the OpenSmash native bridge client to connect to the named pipe."""
        self.create_pipe()
        timeout = self.connect_timeout if timeout is None else float(timeout)
        ov = OVERLAPPED()
        ov.hEvent = self._event
        _k32.ResetEvent(self._event)
        ok = _k32.ConnectNamedPipe(self._pipe, ctypes.byref(ov))
        if ok:
            return True
        err = ctypes.get_last_error()
        if err == ERROR_PIPE_CONNECTED:
            return True
        if err != ERROR_IO_PENDING:
            raise OSError(err, "ConnectNamedPipe failed")
        self._wait_event(timeout, "IPC client connection")
        got = wt.DWORD(0)
        if not _k32.GetOverlappedResult(self._pipe, ctypes.byref(ov), ctypes.byref(got), True):
            err = ctypes.get_last_error()
            if err not in (ERROR_PIPE_CONNECTED, ERROR_BROKEN_PIPE):
                raise OSError(err, "GetOverlappedResult(ConnectNamedPipe) failed")
        return True

    def _read_exact(self, n: int, timeout: Optional[float] = None) -> Optional[bytes]:
        timeout = self.read_timeout if timeout is None else float(timeout)
        deadline = time.monotonic() + timeout
        out = bytearray()
        while len(out) < n:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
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
                self._wait_event(remaining, "IPC state packet")
                if not _k32.GetOverlappedResult(self._pipe, ctypes.byref(ov), ctypes.byref(got), True):
                    err2 = ctypes.get_last_error()
                    if err2 in (ERROR_BROKEN_PIPE, ERROR_NO_DATA):
                        return None if not out else bytes(out)
                    raise OSError(err2, "GetOverlappedResult(ReadFile) failed")
            chunk = buf.raw[:got.value]
            if not chunk:
                return None if not out else bytes(out)
            out.extend(chunk)
        return bytes(out)

    def _write_all(self, data: bytes, timeout: Optional[float] = None) -> None:
        timeout = self.read_timeout if timeout is None else float(timeout)
        deadline = time.monotonic() + timeout
        sent = 0
        while sent < len(data):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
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
                self._wait_event(remaining, "IPC action packet")
                if not _k32.GetOverlappedResult(self._pipe, ctypes.byref(ov), ctypes.byref(wrote), True):
                    err2 = ctypes.get_last_error()
                    raise OSError(err2, "GetOverlappedResult(WriteFile) failed")
            if wrote.value == 0:
                raise OSError("WriteFile wrote 0 bytes")
            sent += wrote.value

    # ---- filesystem / process launch -------------------------------------
    def prepare_worker_dirs(self, *, skip_shader_cache: bool = False) -> None:
        self.worker_root.mkdir(parents=True, exist_ok=True)
        worker_save = self.worker_root / "save"
        if not worker_save.exists() and self.save_template.exists():
            shutil.copytree(self.save_template, worker_save)
        elif not worker_save.exists():
            worker_save.mkdir(parents=True, exist_ok=True)
        complete_worker_save(self.worker_root)

        if self.copy_shader_cache and not skip_shader_cache:
            worker_cache = self.worker_root / "shadercache"
            if not worker_cache.exists() and self.shader_cache_template.exists():
                shutil.copytree(self.shader_cache_template, worker_cache)

        for name, src in (
            ("display.ini", self.ssbu_root / "config" / "display.ini"),
            ("controllers.ini", self.ssbu_root / "config" / "controllers.ini"),
        ):
            dst = self.worker_root / name
            if not dst.exists() and src.exists():
                shutil.copy2(src, dst)

    def build_env(
        self,
        extra_env: Optional[dict] = None,
        *,
        headless: bool = True,
        fast_forward: bool = True,
        mute: bool = True,
        debug_match: Optional[str] = None,
        debug_match_list: Optional[Union[str, Path]] = None,
        seq: Optional[str] = None,
        seq2: Optional[str] = None,
        debug_end: Optional[Union[int, str]] = None,
        deterministic: bool = False,
        fixed_seed: Optional[int] = None,
        normalize_amiibo: bool = False,
        skip_movies: Union[int, str] = 120,
        renderer: Optional[str] = None,
    ) -> dict:
        env = {k: v for k, v in os.environ.items() if not k.startswith("SSBU_")}
        env.update({
            "SSBU_WORKER_ID": str(self.worker_id),
            "SSBU_IPC_ENDPOINT": self.pipe_name,
            "SSBU_MODS": str(self.mods_dir.resolve()),
            "SSBU_DATA_ROOT": str(self.worker_root.resolve()),
            "SSBU_HEADLESS": "1" if headless else "0",
            "SSBU_FFW": "1" if fast_forward else "0",
            "SSBU_SPEED": "0" if fast_forward else "1",
            "SSBU_VOLUME": "0" if mute else "100",
            "SSBU_SKIP_MOVIES": str(skip_movies),
            "SSBU_ERROR_DIALOG": "0",
            "SSBU_SHADER_CACHE": str((self.worker_root / "shadercache").resolve()),
            "SSBU_DISPLAY": str((self.worker_root / "display.ini").resolve()),
            "SSBU_CONTROLLERS": str((self.worker_root / "controllers.ini").resolve()),
        })
        if headless and renderer is None:
            renderer = "null"
        if renderer:
            env["SSBU_RENDERER"] = renderer
        if debug_match is not None:
            env["SSBU_DEBUG_MATCH"] = debug_match
        if debug_match_list is not None:
            env["SSBU_DEBUG_MATCH_LIST"] = str(Path(debug_match_list).resolve())
        if seq is not None:
            env["SSBU_SEQ"] = seq
        if seq2 is not None:
            env["SSBU_SEQ2"] = seq2
        if debug_end is not None:
            env["SSBU_DEBUG_END"] = str(debug_end)
        if deterministic:
            env["SSBU_DETERMINISTIC"] = "1"
        if fixed_seed is not None:
            env["SSBU_FIXED_SEED"] = str(int(fixed_seed))
        if normalize_amiibo:
            env["SSBU_NORMALIZE_AMIIBO"] = "1"
        if extra_env:
            env.update({str(k): str(v) for k, v in extra_env.items()})
        return env

    def _validate_launch_paths(self) -> None:
        if not self.exe.is_file():
            raise ConfigurationError(
                f"OpenSmash executable not found at {self.exe}. "
                "Pass opensmash_path=... / exe=... to Console(...) or set the OPENSMASH_PATH "
                "(or LIBULTIMATE_EXE) environment variable."
            )
        if not self.mods_dir.is_dir():
            raise ConfigurationError(
                f"Native bridge mods directory not found at {self.mods_dir}. "
                "Pass mods_dir=... to Console(...) or set the LIBULTIMATE_MODS_DIR environment variable."
            )

    def launch(
        self,
        *,
        match: Optional[Union[MatchConfig, str]] = None,
        matches: Optional[Iterable[Union[MatchConfig, str, dict]]] = None,
        debug_match: Optional[str] = None,
        debug_match_list: Optional[Union[str, Path, Iterable]] = None,
        seq: Optional[str] = None,
        seq2: Optional[str] = None,
        debug_end: Optional[Union[int, str]] = None,
        deterministic: Optional[bool] = None,
        fixed_seed: Optional[int] = None,
        normalize_amiibo: Optional[bool] = None,
        skip_movies: Optional[Union[int, str]] = None,
        headless: Optional[bool] = None,
        fast_forward: Optional[bool] = None,
        mute: Optional[bool] = None,
        renderer: Optional[str] = None,
        extra_env: Optional[dict] = None,
        extra_args: Optional[Iterable[str]] = None,
    ) -> "Console":
        if self._proc is not None:
            raise RuntimeError("Console already launched")
        self._validate_launch_paths()

        cfg = self.config
        eff_headless = True if (headless is None and cfg.headless is None) else bool(
            cfg.headless if headless is None else headless
        )
        eff_fast_forward = True if (fast_forward is None and cfg.fast_forward is None) else bool(
            cfg.fast_forward if fast_forward is None else fast_forward
        )
        eff_mute = True if (mute is None and cfg.mute is None) else bool(
            cfg.mute if mute is None else mute
        )
        eff_renderer = renderer if renderer is not None else cfg.renderer
        eff_deterministic = cfg.deterministic if deterministic is None else bool(deterministic)
        eff_fixed_seed = cfg.fixed_seed if fixed_seed is None else fixed_seed
        eff_normalize_amiibo = cfg.normalize_amiibo if normalize_amiibo is None else bool(normalize_amiibo)
        eff_skip_movies = cfg.skip_movies if skip_movies is None else skip_movies
        merged_env = dict(cfg.extra_env)
        if extra_env:
            merged_env.update(extra_env)
        merged_args = list(cfg.extra_args)
        if extra_args:
            merged_args.extend(extra_args)

        if match is not None and debug_match is None:
            debug_match = format_match_entry(match)
        if matches is not None and debug_match_list is None:
            debug_match_list = list(matches)

        if eff_renderer is None and eff_headless:
            eff_renderer = "null"
        self.prepare_worker_dirs(skip_shader_cache=(eff_renderer == "null"))

        list_path: Optional[Path] = None
        if debug_match_list is not None:
            if isinstance(debug_match_list, (str, Path)):
                list_path = Path(debug_match_list)
                self.expected_matches = _count_match_list(list_path)
            else:
                list_path = self.worker_root / "debug_match_list.txt"
                self.expected_matches = _write_match_list(list_path, debug_match_list)
            self.debug_match_list_path = list_path
            if seq is None and self.expected_matches:
                seq = default_multi_menu_sequence(self.expected_matches)
        else:
            self.expected_matches = None
            self.debug_match_list_path = None
            if seq is None and debug_match is not None:
                seq = default_menu_sequence()

        self.create_pipe()
        env = self.build_env(
            merged_env or None,
            headless=eff_headless,
            fast_forward=eff_fast_forward,
            mute=eff_mute,
            debug_match=debug_match,
            debug_match_list=list_path,
            seq=seq,
            seq2=seq2,
            debug_end=debug_end,
            deterministic=eff_deterministic,
            fixed_seed=eff_fixed_seed,
            normalize_amiibo=eff_normalize_amiibo,
            skip_movies=eff_skip_movies,
            renderer=eff_renderer,
        )
        self.log_path = self.worker_root / "worker.log"
        self._log_file = open(self.log_path, "wb")
        args = [str(self.exe), "dump\\modules", *merged_args]
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self._proc = subprocess.Popen(
            args,
            cwd=str(self.ssbu_root),
            env=env,
            stdout=self._log_file,
            stderr=subprocess.STDOUT,
            creationflags=creationflags,
        )
        return self

    def run(
        self,
        *,
        match: Optional[Union[MatchConfig, str]] = None,
        matches: Optional[Iterable[Union[MatchConfig, str, dict]]] = None,
        headless: Optional[bool] = None,
        fast_forward: Optional[bool] = None,
        mute: Optional[bool] = None,
        renderer: Optional[str] = None,
        **launch_kwargs,
    ) -> "Console":
        """libmelee-friendly launcher with sensible defaults for windowed or headless play.

        Inherits launch defaults from :attr:`config` (:class:`ConsoleConfig`) when set;
        otherwise defaults to ``headless=False`` (windowed real-time with audio). Any
        explicit keyword argument overrides ``ConsoleConfig``.
        """
        cfg = self.config
        eff_headless = (
            bool(headless)
            if headless is not None
            else (bool(cfg.headless) if cfg.headless is not None else False)
        )
        eff_ffw = (
            bool(fast_forward)
            if fast_forward is not None
            else (bool(cfg.fast_forward) if cfg.fast_forward is not None else eff_headless)
        )
        eff_mute = (
            bool(mute)
            if mute is not None
            else (bool(cfg.mute) if cfg.mute is not None else eff_headless)
        )
        eff_renderer = (
            renderer
            if renderer is not None
            else (cfg.renderer if cfg.renderer is not None else ("null" if eff_headless else "auto"))
        )
        return self.launch(
            match=match,
            matches=matches,
            headless=eff_headless,
            fast_forward=eff_ffw,
            mute=eff_mute,
            renderer=eff_renderer,
            **launch_kwargs,
        )

    # ---- imperative lock-step API (libmelee style) ------------------------
    def _encode_action(
        self,
        action_obj: Union[None, Controller, ControllerAction, PortController, bytes],
        frame: int,
        flags: int,
    ) -> bytes:
        if action_obj is None:
            return Controller.passthrough_packet(frame, flags)
        if isinstance(action_obj, bytes):
            if len(action_obj) != ACTION_PACKET_SIZE:
                raise ValueError(
                    f"action bytes must be {ACTION_PACKET_SIZE} bytes, got {len(action_obj)}"
                )
            if flags:
                ctrl = Controller.from_bytes(action_obj)
                return ctrl.to_bytes(frame, flags)
            return action_obj
        if isinstance(action_obj, ControllerAction):
            return make_action_packet(frame, action_obj, None, flags)
        if isinstance(action_obj, PortController):
            ctrl = Controller()
            ctrl.set(action_obj.port, action_obj.to_action())
            return ctrl.to_bytes(frame, flags)
        if isinstance(action_obj, Controller):
            return action_obj.to_bytes(frame, flags)
        raise TypeError(f"unsupported action type: {type(action_obj)!r}")

    def send(
        self,
        action: Union[None, Controller, ControllerAction, PortController, bytes] = None,
        *,
        flags: Union[ActionFlags, int] = ActionFlags.NONE,
        timeout: Optional[float] = None,
    ) -> None:
        """Send one 56-byte ``ActionPacket`` in reply to the last :meth:`step` frame."""
        if self._pending_frame is None:
            raise RuntimeError("send() called with no pending frame; call step() first")
        frame = self._pending_frame
        flag_bits = int(flags)
        payload = self._staged_controller if action is None else action
        raw = self._encode_action(payload, frame, flag_bits)
        self._write_all(raw, timeout=timeout)
        self._pending_frame = None
        self._flushed_ports.clear()
        self._pending_flags = int(ActionFlags.NONE)
        if flag_bits & int(ActionFlags.SHUTDOWN):
            self._shutdown_sent = True

    def step(
        self,
        timeout: Optional[float] = None,
        *,
        auto_flush: bool = True,
        record_state: bool = False,
    ) -> Optional[GameState]:
        """Read the next frame's :class:`GameState` from the engine (``None`` on disconnect).

        If a previous frame has not yet had its ``ActionPacket`` sent:
          * When ``auto_flush=True`` (default), any staged controller actions (or passthrough)
            are automatically sent before reading the next frame.
          * When ``auto_flush=False``, raises :class:`RuntimeError` to enforce strict
            explicit ``flush()`` / ``send()`` calls.
        """
        if self._pending_frame is not None:
            if not auto_flush:
                raise RuntimeError(
                    f"step() called before sending action for frame {self._pending_frame}; "
                    "call controller.flush() or console.send() first"
                )
            self.send(self._staged_controller, flags=self._pending_flags, timeout=timeout)

        raw = self._read_exact(STATE_PACKET_SIZE, timeout=timeout)
        if raw is None or len(raw) != STATE_PACKET_SIZE:
            return None
        state = unpack_state_packet(raw)
        self.frames_received += 1
        self.last_state = state
        if record_state:
            self.states.append(state)

        self._pending_frame = state.frame
        self._flushed_ports.clear()
        self._pending_flags = int(ActionFlags.NONE)
        self._staged_controller = Controller()
        for port, ctrl in self._controllers.items():
            self._staged_controller.set(port, ctrl.to_action())
        return state

    def stop(self, wait_timeout: float = 5.0) -> None:
        """Gracefully request engine shutdown if connected, wait briefly, and release handles."""
        if self._pipe != INVALID_HANDLE_VALUE and self._pending_frame is not None and not self._shutdown_sent:
            try:
                self.send(Controller(), flags=ActionFlags.SHUTDOWN, timeout=min(self.read_timeout, 2.0))
            except Exception:
                pass
        if self._proc is not None and self._proc.poll() is None:
            if self._shutdown_sent:
                try:
                    self._proc.wait(timeout=wait_timeout)
                except subprocess.TimeoutExpired:
                    self.terminate()
            else:
                self.terminate()
        self.close(terminate=False)

    # ---- callback lock-step loops (backwards-compatible) ------------------
    def serve(
        self,
        policy: Optional[
            Callable[[GameState], Union[None, Controller, ControllerAction, bytes, tuple]]
        ] = None,
        *,
        max_frames: Optional[int] = None,
        shutdown_on_exit: bool = True,
        connect_timeout: Optional[float] = None,
        record_states: bool = False,
    ) -> int:
        self.connect(connect_timeout)
        stop = False
        shutdown_sent = False
        failed = False
        try:
            while not stop:
                raw = self._read_exact(STATE_PACKET_SIZE)
                if raw is None or len(raw) != STATE_PACKET_SIZE:
                    break
                state = unpack_state_packet(raw)
                self.frames_received += 1
                self.last_state = state
                if record_states:
                    self.states.append(state)

                action_obj: Union[None, Controller, ControllerAction, PortController, bytes] = None
                extra_flags = 0
                if policy is not None:
                    action_obj = policy(state)
                    if isinstance(action_obj, tuple):
                        action_obj, extra_flags = action_obj[0], int(action_obj[1])

                flags = int(extra_flags)
                policy_shutdown = bool(flags & int(ActionFlags.SHUTDOWN))
                max_reached = max_frames is not None and self.frames_received >= max_frames
                send_shutdown = policy_shutdown or (max_reached and shutdown_on_exit)
                if send_shutdown:
                    flags |= int(ActionFlags.SHUTDOWN)

                action = self._encode_action(action_obj, state.frame, flags)
                self._write_all(action)
                if send_shutdown:
                    shutdown_sent = True
                    stop = True
        except Exception:
            failed = True
            raise
        finally:
            if shutdown_sent:
                if self._proc is not None and self._proc.poll() is None:
                    try:
                        self._proc.wait(timeout=5.0)
                    except subprocess.TimeoutExpired:
                        self.terminate()
            elif failed and self._proc is not None and self._proc.poll() is None:
                self.terminate()
            elif self._proc is not None and self._proc.poll() is None:
                self.terminate()
            self.close(terminate=False)
        return self.frames_received

    def serve_matches(
        self,
        policy: Optional[
            Callable[[GameState], Union[None, Controller, ControllerAction, bytes, tuple]]
        ] = None,
        *,
        matches: Optional[Iterable] = None,
        match_list: Optional[Union[str, Path]] = None,
        max_matches: Optional[int] = None,
        max_frames: Optional[int] = None,
        max_frames_per_match: Optional[int] = None,
        connect_timeout: Optional[float] = None,
        record_states: bool = False,
        shutdown_on_last_results: bool = True,
        inter_match_timeout: Optional[float] = None,
        on_match_start: Optional[Callable[[MatchRecord], None]] = None,
        on_match_end: Optional[Callable[[MatchRecord], None]] = None,
        seq: Optional[str] = None,
        launch_kwargs: Optional[dict] = None,
    ) -> List[MatchRecord]:
        """Serve a multi-match run, grouping StatePackets by clean ``match_id`` boundaries."""
        if self._proc is None:
            kw = dict(launch_kwargs or {})
            list_arg = None
            if match_list is not None:
                list_arg = Path(match_list)
                expected = _count_match_list(list_arg)
            elif matches is not None:
                if isinstance(matches, (str, Path)):
                    list_arg = Path(matches)
                    expected = _count_match_list(list_arg)
                else:
                    entries = list(matches)
                    expected = len(entries)
                    list_arg = entries
            else:
                expected = None
            if list_arg is not None:
                kw["debug_match_list"] = list_arg
            if seq is not None:
                kw["seq"] = seq
            elif "seq" not in kw or kw.get("seq") is None:
                n_for_seq = max_matches if max_matches is not None else (expected or 1)
                if max_matches is not None and expected:
                    n_for_seq = min(max_matches, expected)
                kw["seq"] = default_multi_menu_sequence(max(n_for_seq, 1))
            self.launch(**kw)

        target = max_matches if max_matches is not None else self.expected_matches
        if target is None and self.debug_match_list_path is not None:
            target = _count_match_list(self.debug_match_list_path)
        if max_matches is not None and self.expected_matches is not None:
            target = min(max_matches, self.expected_matches)
        menu_timeout = (
            self.inter_match_timeout if inter_match_timeout is None else float(inter_match_timeout)
        )

        records: List[MatchRecord] = []
        current: Optional[MatchRecord] = None
        shutdown_sent = False
        failed = False
        stop = False

        def finalize(rec: Optional[MatchRecord]) -> None:
            if rec is None:
                return
            records.append(rec)
            if on_match_end is not None:
                on_match_end(rec)

        self.connect(connect_timeout)
        try:
            while not stop:
                timeout = self.read_timeout
                if current is not None and current.saw_results:
                    timeout = menu_timeout
                raw = self._read_exact(STATE_PACKET_SIZE, timeout=timeout)
                if raw is None or len(raw) != STATE_PACKET_SIZE:
                    break
                state = unpack_state_packet(raw)
                self.frames_received += 1
                self.last_state = state
                if record_states:
                    self.states.append(state)

                if current is None or state.match_id != current.match_id:
                    finalize(current)
                    current = MatchRecord(
                        match_id=state.match_id,
                        first_packet_index=self.frames_received,
                        last_packet_index=self.frames_received,
                        packet_count=0,
                        first_frame=state.frame,
                        last_frame=state.frame,
                        min_frame=state.frame,
                        max_frame=state.frame,
                        frame_contiguous=True,
                        stage_id=state.stage_id,
                        first_state=state,
                        last_state=state,
                    )
                    if on_match_start is not None:
                        on_match_start(current)
                else:
                    if state.frame != current.last_frame + 1 and state.frame != current.last_frame:
                        current.frame_contiguous = False
                    current.last_frame = state.frame
                    current.min_frame = min(current.min_frame, state.frame)
                    current.max_frame = max(current.max_frame, state.frame)
                    current.last_state = state
                    if state.stage_id:
                        current.stage_id = state.stage_id
                current.packet_count += 1
                current.last_packet_index = self.frames_received
                if state.match_state == MatchState.RESULTS:
                    current.saw_results = True
                    current.winner_port = state.winner_port
                    if state.stage_id:
                        current.stage_id = state.stage_id

                action_obj: Union[None, Controller, ControllerAction, PortController, bytes] = None
                extra_flags = 0
                if policy is not None:
                    action_obj = policy(state)
                    if isinstance(action_obj, tuple):
                        action_obj, extra_flags = action_obj[0], int(action_obj[1])

                flags = int(extra_flags)
                policy_shutdown = bool(flags & int(ActionFlags.SHUTDOWN))
                max_reached = max_frames is not None and self.frames_received >= max_frames
                per_match_reached = (
                    max_frames_per_match is not None
                    and current.packet_count >= max_frames_per_match
                )
                auto_shutdown = bool(
                    shutdown_on_last_results
                    and target is not None
                    and state.match_state == MatchState.RESULTS
                    and len(records) + 1 >= target
                )
                send_shutdown = policy_shutdown or max_reached or per_match_reached or auto_shutdown
                if send_shutdown:
                    flags |= int(ActionFlags.SHUTDOWN)

                action = self._encode_action(action_obj, state.frame, flags)
                self._write_all(action)
                if send_shutdown:
                    shutdown_sent = True
                    stop = True
            finalize(current)
        except Exception:
            failed = True
            raise
        finally:
            if shutdown_sent:
                if self._proc is not None and self._proc.poll() is None:
                    try:
                        self._proc.wait(timeout=5.0)
                    except subprocess.TimeoutExpired:
                        self.terminate()
            elif failed and self._proc is not None and self._proc.poll() is None:
                self.terminate()
            elif self._proc is not None and self._proc.poll() is None:
                self.terminate()
            self.close(terminate=False)
        return records

    def wait(self, timeout: Optional[float] = None) -> int:
        if self._proc is None:
            return 0
        return self._proc.wait(timeout=timeout)

    def terminate(self) -> None:
        if self._proc is not None and self._proc.poll() is None:
            try:
                self._proc.kill()
            except OSError:
                pass
            try:
                self._proc.wait(timeout=5)
            except Exception:
                pass

    def close(self, terminate: bool = False) -> None:
        if terminate:
            self.terminate()
        if self._pipe != INVALID_HANDLE_VALUE:
            try:
                _k32.DisconnectNamedPipe(self._pipe)
            except Exception:
                pass
            _k32.CloseHandle(self._pipe)
            self._pipe = INVALID_HANDLE_VALUE
        if self._event:
            _k32.CloseHandle(self._event)
            self._event = None
        if self._log_file is not None:
            try:
                self._log_file.flush()
                self._log_file.close()
            except Exception:
                pass
            self._log_file = None
        self._pending_frame = None
        self._flushed_ports.clear()
        self._pending_flags = int(ActionFlags.NONE)

    def __enter__(self) -> "Console":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.stop()


def run_match(
    worker_id: Optional[Union[int, ConsoleConfig]] = None,
    policy: Optional[Callable] = None,
    *,
    config: Optional[ConsoleConfig] = None,
    match: Optional[MatchConfig] = None,
    p1: str = "fox",
    p2: str = "mario",
    p1_type: str = "cpu",
    p2_type: str = "cpu",
    cpu: int = 9,
    cpu1: Optional[int] = None,
    cpu2: Optional[int] = None,
    stage: str = "battle_field",
    debug_match: Optional[str] = None,
    seq: Optional[str] = None,
    debug_end: Optional[Union[int, str]] = None,
    max_frames: Optional[int] = None,
    record_states: bool = False,
    deterministic: Optional[bool] = None,
    fixed_seed: Optional[int] = None,
    **console_kwargs,
) -> Console:
    console = Console(worker_id, config=config, **console_kwargs)
    if match is not None:
        debug_match = match.to_debug_match()
    elif debug_match is None:
        debug_match = build_debug_match(
            p1, p2, p1_type=p1_type, p2_type=p2_type, cpu=cpu, cpu1=cpu1, cpu2=cpu2, stage=stage
        )
    if seq is None:
        seq = default_menu_sequence()
    eff_det = console.config.deterministic if deterministic is None else deterministic
    eff_seed = console.config.fixed_seed if fixed_seed is None else fixed_seed
    if eff_det and eff_seed is None:
        eff_seed = random.SystemRandom().randrange(1, 1 << 63)
    console.launch(
        debug_match=debug_match,
        seq=seq,
        debug_end=debug_end,
        deterministic=eff_det,
        fixed_seed=eff_seed,
    )
    console.serve(policy, max_frames=max_frames, record_states=record_states)
    console.wait(timeout=15)
    return console


__all__ = [
    "ConfigurationError",
    "DEFAULT_MENU_SEQUENCE",
    "Console",
    "MatchRecord",
    "build_debug_match",
    "default_menu_sequence",
    "default_multi_menu_sequence",
    "run_match",
]
