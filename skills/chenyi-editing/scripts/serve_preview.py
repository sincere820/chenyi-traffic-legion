"""Serve a local batch preview HTML and E:\\禹橙IP视频 MP4s over HTTP so chat links open in browser."""
import argparse
import functools
import http.server
import json
import socketserver
from pathlib import Path
from urllib.parse import quote, unquote

from build_batch_preview import build_html


class PreviewHandler(http.server.BaseHTTPRequestHandler):
    def __init__(self, *args, html_bytes: bytes, video_dir: Path, **kwargs):
        self.html_bytes = html_bytes
        self.video_dir = video_dir
        super().__init__(*args, **kwargs)

    def do_GET(self):
        path = unquote(self.path.split("?", 1)[0])
        if path in ("/", "/index.html", "/preview.html"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(self.html_bytes)))
            self.end_headers()
            self.wfile.write(self.html_bytes)
            return
        if path.startswith("/videos/"):
            fname = path[len("/videos/"):]
            fpath = (self.video_dir / fname).resolve()
            if fpath.is_file() and fpath.parent == self.video_dir.resolve():
                size = fpath.stat().st_size
                range_hdr = self.headers.get("Range")
                start, end = 0, size - 1
                status = 200
                if range_hdr and range_hdr.startswith("bytes="):
                    parts = range_hdr[6:].split("-", 1)
                    if parts[0]:
                        start = int(parts[0])
                    if len(parts) > 1 and parts[1]:
                        end = int(parts[1])
                    status = 206
                length = end - start + 1
                self.send_response(status)
                self.send_header("Content-Type", "video/mp4")
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", str(length))
                if status == 206:
                    self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.end_headers()
                with fpath.open("rb") as f:
                    f.seek(start)
                    rem = length
                    while rem > 0:
                        chunk = f.read(min(65536, rem))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        rem -= len(chunk)
                return
        self.send_error(404)

    def log_message(self, format, *args):
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--video-dir", default=r"E:\禹橙IP视频")
    ap.add_argument("--port", type=int, default=0)
    args = ap.parse_args()

    data = json.loads(Path(args.manifest).read_text(encoding="utf-8-sig"))
    items = []
    for it in data["items"]:
        cp = dict(it)
        cp["video_url"] = f"/videos/{quote(Path(it['video']).name)}"
        items.append(cp)
    html_bytes = build_html(data["title"], items, data.get("notes", [])).encode("utf-8")

    handler = functools.partial(PreviewHandler, html_bytes=html_bytes, video_dir=Path(args.video_dir))
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("127.0.0.1", args.port), handler) as httpd:
        port = httpd.server_address[1]
        print(f"Serving preview at http://127.0.0.1:{port}/", flush=True)
        httpd.serve_forever()


if __name__ == "__main__":
    main()
