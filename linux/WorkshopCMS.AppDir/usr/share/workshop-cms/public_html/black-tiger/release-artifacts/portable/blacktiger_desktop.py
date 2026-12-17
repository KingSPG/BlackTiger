#!/usr/bin/env python3
"""
BLACK TIGER v4.0.0 — Cross-Platform Standalone Desktop Launcher & Pure-Python HTTP Gateway.

Runs natively on Windows (including bundled Python 3.12 embeddable runtime with ZERO Node.js
or external dependencies), macOS, and Linux:
- Prepares writable persistent user storage (`blacktiger.db` + logs)
- Boots BLACK TIGER Python Core API (`backend.api`) internally
- Serves the built React UI (`dist/`) and proxies `/api/*` over a local HTTP gateway
- Opens the browser automatically and shows an optional Tkinter Desktop Control Center
"""

from __future__ import annotations

import argparse
import ctypes
import http.client
import mimetypes
import os
import platform
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any


def _resolve_app_root() -> Path:
    here = Path(__file__).resolve()
    # Installed or repo layout: <root>/backend/desktop_launcher.py
    cand = here.parent.parent
    if (cand / "backend" / "api.py").is_file():
        return cand
    # Portable layout: <root>/release-artifacts/portable/blacktiger_desktop.py
    cand2 = here.parent.parent.parent
    if (cand2 / "backend" / "api.py").is_file():
        return cand2
    return Path.cwd().resolve()


APP_ROOT = _resolve_app_root()
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))


def default_data_dir() -> Path:
    sys_name = platform.system()
    if sys_name == "Windows":
        base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
        return (base / "BLACK-TIGER" / "data").resolve()
    if sys_name == "Darwin":
        return (Path.home() / "Library" / "Application Support" / "BLACK-TIGER").resolve()
    return (Path.home() / ".local" / "share" / "black-tiger").resolve()


def validate_port(port: int) -> int:
    val = int(port)
    if not (1024 <= val <= 65535):
        raise ValueError(f"Port must be between 1024 and 65535 (got {port}).")
    return val


def _is_port_open(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.35):
            return True
    except OSError:
        return False


def _find_free_port(start: int, end: int) -> int:
    for cand in range(start, end + 1):
        if not _is_port_open("127.0.0.1", cand):
            return cand
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _probe_blacktiger(url: str, timeout_s: float = 1.2) -> bool:
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"{url.rstrip('/')}/api/health", timeout=timeout_s) as resp:
            if resp.status == 200:
                body = resp.read(512).decode("utf-8", errors="ignore")
                return "BLACK TIGER" in body or '"ok":true' in body.replace(" ", "").lower()
    except Exception:
        pass
    return False


def _show_error(title: str, message: str) -> None:
    if sys.stderr is not None:
        try:
            print(f"[{title}] {message}", file=sys.stderr, flush=True)
        except Exception:
            pass
    if os.name == "nt":
        try:
            ctypes.windll.user32.MessageBoxW(None, message, title, 0x10)
        except Exception:
            pass


mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("application/javascript", ".mjs")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("application/manifest+json", ".webmanifest")
mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("font/woff2", ".woff2")


def _make_gateway_handler(dist_dir: Path, py_port: int) -> type[BaseHTTPRequestHandler]:
    dist_resolved = dist_dir.resolve()

    class BlackTigerDesktopGateway(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:
            return

        def _proxy_python(self, target_path: str) -> None:
            length = int(self.headers.get("Content-Length", "0") or 0)
            body = self.rfile.read(length) if length > 0 else None

            headers: dict[str, str] = {}
            for k in ("Content-Type", "Authorization", "Accept"):
                v = self.headers.get(k)
                if v:
                    headers[k] = v

            conn = http.client.HTTPConnection("127.0.0.1", py_port, timeout=60)
            try:
                conn.request(self.command, target_path, body=body, headers=headers)
                resp = conn.getresponse()
                data = resp.read()
                self.send_response(resp.status)
                for hk, hv in resp.getheaders():
                    if hk.lower() in ("transfer-encoding", "connection"):
                        continue
                    self.send_header(hk, hv)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Connection", "close")
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(data)
            except Exception as exc:
                err_b = (
                    f'{{"error":"Local Python Core unavailable: {exc}"}}'.encode("utf-8", errors="replace")
                )
                self.send_response(502)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(err_b)))
                self.send_header("Connection", "close")
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(err_b)
            finally:
                try:
                    conn.close()
                except Exception:
                    pass

        def _serve_static(self, raw_path: str) -> None:
            clean = raw_path.split("?", 1)[0].split("#", 1)[0]
            rel = clean.lstrip("/") or "index.html"
            candidate = (dist_resolved / rel).resolve()

            # Block directory traversal
            if not str(candidate).startswith(str(dist_resolved)):
                self.send_error(403, "Forbidden")
                return

            if candidate.is_dir():
                candidate = candidate / "index.html"

            if not candidate.is_file():
                # SPA route fallback for client navigation
                candidate = dist_resolved / "index.html"

            if not candidate.is_file():
                msg = b"BLACK TIGER UI bundle (dist/index.html) not found."
                self.send_response(404)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(msg)))
                self.send_header("Connection", "close")
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(msg)
                return

            raw = candidate.read_bytes()
            ctype, _ = mimetypes.guess_type(str(candidate))
            if not ctype:
                ctype = "application/octet-stream"
            if ctype.startswith("text/") or ctype in ("application/javascript", "application/json", "application/manifest+json"):
                ctype = f"{ctype}; charset=utf-8"

            base = candidate.name
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(raw)))
            if base in ("index.html", "sw.js", "manifest.webmanifest") or base.startswith("workbox-"):
                self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
            elif "/assets/" in candidate.as_posix():
                self.send_header("Cache-Control", "public, max-age=31536000, immutable")
            self.send_header("Connection", "close")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(raw)

        def _dispatch(self) -> None:
            path_only = self.path.split("?", 1)[0]
            if path_only == "/api/health":
                self._proxy_python("/health")
                return
            if path_only.startswith("/api/") or path_only == "/health":
                self._proxy_python(self.path)
                return
            self._serve_static(self.path)

        def do_GET(self) -> None:
            self._dispatch()

        def do_HEAD(self) -> None:
            self._dispatch()

        def do_POST(self) -> None:
            self._dispatch()

        def do_PUT(self) -> None:
            self._dispatch()

        def do_DELETE(self) -> None:
            self._dispatch()

        def do_PATCH(self) -> None:
            self._dispatch()

    return BlackTigerDesktopGateway


class BlackTigerDesktopController:
    def __init__(self, port: int = 3000, data_dir: Path | None = None) -> None:
        self.port = validate_port(port)
        self.data_dir = (data_dir or default_data_dir()).resolve()
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.log_dir = self.data_dir / "logs"
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.py_port = 8765
        self.owns_server = False
        self.py_server: ThreadingHTTPServer | None = None
        self.web_server: ThreadingHTTPServer | None = None
        self.local_url = f"http://127.0.0.1:{self.port}/"

    def start(self) -> bool:
        # 1. Reuse already-running BLACK TIGER instance if healthy on requested port
        if _probe_blacktiger(self.local_url):
            self.owns_server = False
            return True

        # 2. Pick free ports so we never collide with Workshop CMS or other apps
        if _is_port_open("127.0.0.1", self.port):
            self.port = _find_free_port(self.port + 1, min(65535, self.port + 80))
            self.local_url = f"http://127.0.0.1:{self.port}/"

        self.py_port = _find_free_port(8765, 8850)

        # 3. Point SQLite vault into writable user data folder
        db_path = self.data_dir / "blacktiger.db"
        os.environ["BLACKTIGER_DB_PATH"] = str(db_path)
        os.environ["BLACKTIGER_PY_PORT"] = str(self.py_port)
        os.chdir(str(APP_ROOT))

        # 4. Boot Python Core API in-process (daemon thread -> zero console flicker or orphan PIDs)
        from backend import api as bt_api
        from backend.provenance import ensure_default_license
        from backend.security_shield import seal_core_vault

        bt_api._ensure_initial_snapshot()
        with bt_api.DB_LOCK:
            ensure_default_license(bt_api.CONN)
            seal_core_vault(bt_api.CONN, reason="desktop_boot_seal")

        self.py_server = ThreadingHTTPServer(("127.0.0.1", self.py_port), bt_api.BlackTigerHandler)
        py_thread = threading.Thread(target=self.py_server.serve_forever, daemon=True)
        py_thread.start()

        # 5. Boot pure-Python HTTP UI + API Gateway
        dist_dir = APP_ROOT / "dist"
        handler_cls = _make_gateway_handler(dist_dir, self.py_port)
        self.web_server = ThreadingHTTPServer(("127.0.0.1", self.port), handler_cls)
        web_thread = threading.Thread(target=self.web_server.serve_forever, daemon=True)
        web_thread.start()

        self.owns_server = True
        for _ in range(30):
            if _probe_blacktiger(self.local_url, timeout_s=0.6):
                return True
            time.sleep(0.15)
        return True

    def stop_all(self) -> None:
        if self.web_server is not None:
            try:
                self.web_server.shutdown()
                self.web_server.server_close()
            except Exception:
                pass
            self.web_server = None
        if self.py_server is not None:
            try:
                self.py_server.shutdown()
                self.py_server.server_close()
            except Exception:
                pass
            self.py_server = None


def _open_folder(folder: Path) -> None:
    sys_name = platform.system()
    try:
        if sys_name == "Windows":
            os.startfile(str(folder))  # type: ignore[attr-defined]
        elif sys_name == "Darwin":
            subprocess.Popen(["open", str(folder)])
        else:
            subprocess.Popen(["xdg-open", str(folder)])
    except Exception:
        pass


def run_gui_or_cli(ctrl: BlackTigerDesktopController, open_browser: bool) -> int:
    try:
        ctrl.start()
    except Exception as exc:
        _show_error("BLACK TIGER — Startup Error", f"Could not start BLACK TIGER local runtime:\n{exc}")
        return 1

    has_display = (
        platform.system() in ("Windows", "Darwin")
        or bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    )

    if has_display:
        try:
            import tkinter as tk

            root = tk.Tk()
            root.title("BLACK TIGER v4.0.0 — Desktop Control Center")
            root.geometry("540x340")
            root.configure(bg="#07080b")

            tk.Label(
                root,
                text="BLACK TIGER v4.0.0",
                font=("Segoe UI", 18, "bold"),
                fg="#fb923c",
                bg="#07080b",
            ).pack(pady=(24, 4))

            tk.Label(
                root,
                text="Think Like an Attacker. Defend Like an Expert.",
                font=("Segoe UI", 10),
                fg="#9ca3af",
                bg="#07080b",
            ).pack(pady=(0, 12))

            tk.Label(
                root,
                text=f"Local Runtime: {ctrl.local_url}",
                font=("Consolas", 11, "bold"),
                fg="#34d399",
                bg="#07080b",
            ).pack(pady=(0, 18))

            btn_frame = tk.Frame(root, bg="#07080b")
            btn_frame.pack(pady=6)

            tk.Button(
                btn_frame,
                text="Open BLACK TIGER Console",
                width=24,
                bg="#f97316",
                fg="#09090b",
                font=("Segoe UI", 10, "bold"),
                command=lambda: webbrowser.open(ctrl.local_url),
            ).grid(row=0, column=0, padx=8, pady=6)

            tk.Button(
                btn_frame,
                text="Open Data Vault Folder",
                width=22,
                bg="#1e293b",
                fg="#f8fafc",
                font=("Segoe UI", 10),
                command=lambda: _open_folder(ctrl.data_dir),
            ).grid(row=0, column=1, padx=8, pady=6)

            tk.Label(
                root,
                text=f"Vault DB: {ctrl.data_dir}",
                font=("Consolas", 9),
                fg="#6b7280",
                bg="#07080b",
            ).pack(pady=(16, 4))

            tk.Label(
                root,
                text="Keep this window open while using the BLACK TIGER desktop console.",
                font=("Segoe UI", 9),
                fg="#6b7280",
                bg="#07080b",
            ).pack(pady=(2, 8))

            if open_browser:
                threading.Timer(0.25, lambda: webbrowser.open(ctrl.local_url)).start()

            def _on_close() -> None:
                ctrl.stop_all()
                root.destroy()

            root.protocol("WM_DELETE_WINDOW", _on_close)
            root.mainloop()
            return 0
        except Exception:
            pass

    if sys.stdout is not None:
        try:
            print(f"[BLACK TIGER Desktop] Live at: {ctrl.local_url}", flush=True)
            print(f"[BLACK TIGER Desktop] Data dir: {ctrl.data_dir}", flush=True)
        except Exception:
            pass

    if open_browser and has_display:
        webbrowser.open(ctrl.local_url)

    if not ctrl.owns_server:
        return 0

    stop_ev = threading.Event()

    def _sig_handler(_s: int, _f: Any) -> None:
        stop_ev.set()

    signal.signal(signal.SIGINT, _sig_handler)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _sig_handler)

    try:
        while not stop_ev.is_set():
            stop_ev.wait(0.5)
    finally:
        ctrl.stop_all()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="BLACK TIGER Cross-Platform Desktop Launcher")
    parser.add_argument("--port", type=int, default=3040, help="Local HTTP port (default 3040)")
    parser.add_argument("--data-dir", default=None, help="Persistent data folder")
    parser.add_argument("--no-browser", action="store_true", help="Do not open browser automatically")
    parser.add_argument("--check", action="store_true", help="Verify desktop runtime environment and exit")
    args = parser.parse_args()

    data_path = Path(args.data_dir).resolve() if args.data_dir else default_data_dir()
    data_path.mkdir(parents=True, exist_ok=True)
    dist_ok = (APP_ROOT / "dist" / "index.html").is_file()

    if args.check:
        print(
            f"BLACK TIGER v4.0.0 | OS={platform.system()} Arch={platform.machine()} "
            f"AppRoot={APP_ROOT} DataDir={data_path} DistReady={dist_ok} Port={validate_port(args.port)}"
        )
        return 0

    ctrl = BlackTigerDesktopController(port=args.port, data_dir=data_path)
    return run_gui_or_cli(ctrl, open_browser=not args.no_browser)


if __name__ == "__main__":
    raise SystemExit(main())
