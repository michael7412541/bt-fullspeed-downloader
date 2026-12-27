#!/usr/bin/env python3
import argparse
import datetime
import json
import signal
import sys
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from aria2_manager import (
    Aria2ProcessManager,
    fetch_latest_trackers,
    load_app_config,
    save_app_config,
    write_aria2_conf,
)

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

TASK_FIELDS = [
    "gid",
    "status",
    "totalLength",
    "completedLength",
    "uploadLength",
    "downloadSpeed",
    "uploadSpeed",
    "connections",
    "numSeeders",
    "dir",
    "files",
    "bittorrent",
    "errorCode",
    "errorMessage",
]


def format_task(raw: dict[str, Any]) -> dict[str, Any]:
    bt = raw.get("bittorrent") or {}
    info = bt.get("info") or {}
    name = info.get("name")
    if not name:
        files = raw.get("files") or []
        if files:
            path_str = files[0].get("path", "")
            if path_str:
                name = Path(path_str).name
            elif files[0].get("uris"):
                name = files[0]["uris"][0].get("uri", "")[:80]
    if not name:
        name = f"任務 {raw.get('gid', '')}"

    total = int(raw.get("totalLength", 0) or 0)
    completed = int(raw.get("completedLength", 0) or 0)
    dl_speed = int(raw.get("downloadSpeed", 0) or 0)
    ul_speed = int(raw.get("uploadSpeed", 0) or 0)

    progress = (completed / total * 100.0) if total > 0 else 0.0
    eta_seconds = int((total - completed) / dl_speed) if (dl_speed > 0 and total > completed) else None

    return {
        "gid": raw.get("gid"),
        "name": name,
        "status": raw.get("status"),
        "totalLength": total,
        "completedLength": completed,
        "uploadLength": int(raw.get("uploadLength", 0) or 0),
        "downloadSpeed": dl_speed,
        "uploadSpeed": ul_speed,
        "progress": round(progress, 2),
        "etaSeconds": eta_seconds,
        "connections": int(raw.get("connections", 0) or 0),
        "numSeeders": int(raw.get("numSeeders", 0) or 0),
        "dir": raw.get("dir", ""),
        "errorMessage": raw.get("errorMessage", ""),
        "isBt": bool(bt),
    }


class AppState:
    def __init__(self, cfg: dict[str, Any], manager: Aria2ProcessManager) -> None:
        self.cfg = cfg
        self.manager = manager


def make_handler(state: AppState):
    class RequestHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:
            # Keep terminal output clean; only log errors if needed
            pass

        def _send_json(self, status: int, data: Any) -> None:
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_file(self, file_path: Path, content_type: str) -> None:
            if not file_path.exists():
                self.send_error(HTTPStatus.NOT_FOUND, "File not found")
                return
            data = file_path.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _read_json_body(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return {}
            raw = self.rfile.read(length)
            return json.loads(raw.decode("utf-8"))

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path

            if path == "/" or path == "/index.html":
                self._send_file(STATIC_DIR / "index.html", "text/html; charset=utf-8")
                return

            if path == "/api/status":
                try:
                    rpc = state.manager.rpc
                    global_stat = rpc.call("aria2.getGlobalStat")
                    active = rpc.call("aria2.tellActive", [TASK_FIELDS])
                    waiting = rpc.call("aria2.tellWaiting", [0, 100, TASK_FIELDS])
                    stopped = rpc.call("aria2.tellStopped", [0, 100, TASK_FIELDS])

                    tasks = (
                        [format_task(t) for t in active]
                        + [format_task(t) for t in waiting]
                        + [format_task(t) for t in reversed(stopped)]
                    )
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "ok": True,
                            "global": {
                                "downloadSpeed": int(global_stat.get("downloadSpeed", 0) or 0),
                                "uploadSpeed": int(global_stat.get("uploadSpeed", 0) or 0),
                                "numActive": int(global_stat.get("numActive", 0) or 0),
                                "numWaiting": int(global_stat.get("numWaiting", 0) or 0),
                                "numStopped": int(global_stat.get("numStopped", 0) or 0),
                            },
                            "tasks": tasks,
                            "trackerCount": len(state.cfg.get("trackers") or []),
                            "trackersUpdatedAt": state.cfg.get("trackers_updated_at"),
                        },
                    )
                except Exception as exc:
                    self._send_json(
                        HTTPStatus.INTERNAL_SERVER_ERROR,
                        {"ok": False, "error": str(exc)},
                    )
                return

            if path == "/api/config":
                safe_cfg = {
                    "download_dir": state.cfg.get("download_dir"),
                    "max_concurrent_downloads": state.cfg.get("max_concurrent_downloads"),
                    "max_overall_download_limit": state.cfg.get("max_overall_download_limit"),
                    "max_overall_upload_limit": state.cfg.get("max_overall_upload_limit"),
                    "bt_max_peers": state.cfg.get("bt_max_peers"),
                    "seed_time": state.cfg.get("seed_time"),
                    "tracker_count": len(state.cfg.get("trackers") or []),
                    "trackers_updated_at": state.cfg.get("trackers_updated_at"),
                }
                self._send_json(HTTPStatus.OK, {"ok": True, "config": safe_cfg})
                return

            self.send_error(HTTPStatus.NOT_FOUND, "Not found")

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path

            try:
                body = self._read_json_body()
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": f"無效的 JSON: {exc}"})
                return

            rpc = state.manager.rpc

            try:
                if path == "/api/add-magnet":
                    uris = body.get("uris") or []
                    if isinstance(uris, str):
                        uris = [u.strip() for u in uris.splitlines() if u.strip()]
                    if not uris:
                        self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "請提供磁力連結或下載網址"})
                        return
                    gids = []
                    for uri in uris:
                        gid = rpc.call("aria2.addUri", [[uri]])
                        gids.append(gid)
                    self._send_json(HTTPStatus.OK, {"ok": True, "gids": gids})
                    return

                if path == "/api/add-torrent":
                    torrent_b64 = body.get("torrent", "")
                    if not torrent_b64:
                        self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "請提供 .torrent 檔案內容"})
                        return
                    gid = rpc.call("aria2.addTorrent", [torrent_b64])
                    self._send_json(HTTPStatus.OK, {"ok": True, "gid": gid})
                    return

                if path == "/api/task/pause":
                    gid = body.get("gid", "")
                    rpc.call("aria2.pause", [gid])
                    self._send_json(HTTPStatus.OK, {"ok": True})
                    return

                if path == "/api/task/resume":
                    gid = body.get("gid", "")
                    rpc.call("aria2.unpause", [gid])
                    self._send_json(HTTPStatus.OK, {"ok": True})
                    return

                if path == "/api/task/remove":
                    gid = body.get("gid", "")
                    status = body.get("status", "")
                    if status in ("complete", "error", "removed"):
                        rpc.call("aria2.removeDownloadResult", [gid])
                    else:
                        rpc.call("aria2.forceRemove", [gid])
                        try:
                            rpc.call("aria2.removeDownloadResult", [gid])
                        except Exception:
                            pass
                    self._send_json(HTTPStatus.OK, {"ok": True})
                    return

                if path == "/api/trackers/update":
                    trackers, source_url = fetch_latest_trackers()
                    state.cfg["trackers"] = trackers
                    state.cfg["trackers_updated_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    save_app_config(state.cfg)
                    write_aria2_conf(state.cfg)
                    rpc.call("aria2.changeGlobalOption", [{"bt-tracker": ",".join(trackers)}])
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "ok": True,
                            "count": len(trackers),
                            "source": source_url,
                            "updatedAt": state.cfg["trackers_updated_at"],
                        },
                    )
                    return

                if path == "/api/config":
                    download_dir = str(body.get("download_dir", state.cfg["download_dir"])).strip()
                    if download_dir:
                        Path(download_dir).mkdir(parents=True, exist_ok=True)
                        state.cfg["download_dir"] = download_dir

                    state.cfg["max_concurrent_downloads"] = max(
                        1, int(body.get("max_concurrent_downloads", state.cfg["max_concurrent_downloads"]))
                    )
                    state.cfg["max_overall_download_limit"] = str(
                        body.get("max_overall_download_limit", state.cfg["max_overall_download_limit"])
                    ).strip() or "0"
                    state.cfg["max_overall_upload_limit"] = str(
                        body.get("max_overall_upload_limit", state.cfg["max_overall_upload_limit"])
                    ).strip() or "0"
                    state.cfg["bt_max_peers"] = max(
                        0, int(body.get("bt_max_peers", state.cfg["bt_max_peers"]))
                    )
                    state.cfg["seed_time"] = max(
                        0, int(body.get("seed_time", state.cfg["seed_time"]))
                    )

                    save_app_config(state.cfg)
                    write_aria2_conf(state.cfg)

                    rpc.call(
                        "aria2.changeGlobalOption",
                        [
                            {
                                "dir": state.cfg["download_dir"],
                                "max-concurrent-downloads": str(state.cfg["max_concurrent_downloads"]),
                                "max-overall-download-limit": state.cfg["max_overall_download_limit"],
                                "max-overall-upload-limit": state.cfg["max_overall_upload_limit"],
                            }
                        ],
                    )
                    self._send_json(HTTPStatus.OK, {"ok": True})
                    return

                self.send_error(HTTPStatus.NOT_FOUND, "Not found")
            except Exception as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": str(exc)})

    return RequestHandler


def main() -> None:
    parser = argparse.ArgumentParser(description="全速 BT 下載器 Web UI")
    parser.add_argument("--host", default="127.0.0.1", help="監聽位址 (預設: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=None, help="Web UI 連接埠 (預設: 8080)")
    parser.add_argument("--open", action="store_true", help="啟動後自動開啟瀏覽器")
    args = parser.parse_args()

    cfg = load_app_config()
    web_port = args.port or int(cfg.get("web_port", 8080))
    manager = Aria2ProcessManager(cfg)

    try:
        print("正在啟動 aria2 全速下載引擎...")
        manager.start()
    except Exception as exc:
        print(f"啟動失敗: {exc}", file=sys.stderr)
        sys.exit(1)

    state = AppState(cfg, manager)
    server = ThreadingHTTPServer((args.host, web_port), make_handler(state))

    def shutdown_handler(signum: int, frame: Any) -> None:
        print("\n正在儲存下載進度並關閉引擎...")
        manager.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown_handler)
    signal.signal(signal.SIGTERM, shutdown_handler)

    url = f"http://{args.host}:{web_port}"
    print(f"BT 全速下載器已啟動！請在瀏覽器開啟: {url}")
    print(f"下載儲存目錄: {cfg['download_dir']}")
    print("按 Ctrl+C 可安全結束程式。")

    if args.open:
        webbrowser.open(url)

    try:
        server.serve_forever()
    finally:
        manager.stop()


if __name__ == "__main__":
    main()
