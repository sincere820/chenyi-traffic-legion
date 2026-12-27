"""Generate a dark-mode local HTML batch video preview switcher page."""
import argparse
import html
import json
from pathlib import Path
from urllib.parse import quote


def to_file_url(path_str: str) -> str:
    p = Path(path_str).resolve()
    return "file:///" + quote(p.as_posix(), safe="/:")


def build_html(title: str, items: list[dict], notes: list[str]) -> str:
    for it in items:
        if "video_url" not in it:
            it["video_url"] = to_file_url(it["video"])
    data_json = json.dumps(items, ensure_ascii=False)
    notes_html = "\n".join(f"<li>{html.escape(n)}</li>" for n in notes)
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>{html.escape(title)} · 成片预览</title>
<style>
  :root {{ --bg:#161718; --panel:#202225; --border:#34373c; --text:#eef0f3; --muted:#9aa1aa; --active:#2b3038; --accent:#f5c518; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--text); font-family:"Microsoft YaHei","PingFang SC",system-ui,sans-serif; padding:28px 36px; }}
  .wrap {{ max-width:1160px; margin:0 auto; }}
  h1 {{ font-size:20px; font-weight:600; margin:0 0 18px; color:#d8dde4; }}
  .grid {{ display:grid; grid-template-columns:360px 1fr; gap:32px; align-items:start; }}
  .player-box {{ background:#000; border-radius:10px; overflow:hidden; border:1px solid var(--border); aspect-ratio:9/16; }}
  video {{ width:100%; height:100%; display:block; background:#000; }}
  .title-main {{ font-size:26px; font-weight:700; margin:6px 0 8px; }}
  .meta {{ font-size:15px; color:var(--muted); margin:0 0 20px; }}
  .btns {{ display:flex; flex-wrap:wrap; gap:10px; margin:0 0 26px; max-width:560px; }}
  button {{ background:var(--panel); color:var(--text); border:1px solid var(--border); border-radius:8px; padding:10px 14px; font-size:13px; cursor:pointer; transition:.15s; }}
  button:hover {{ border-color:#5a626e; }}
  button.active {{ background:var(--active); border-color:var(--accent); color:#fff; font-weight:600; }}
  ul {{ list-style:none; padding:0; margin:0; color:#c8ced6; font-size:14px; line-height:1.9; }}
  .path {{ margin-top:14px; font-size:12px; color:var(--muted); word-break:break-all; }}
  @media (max-width:860px) {{ .grid {{ grid-template-columns:1fr; }} }}
</style>
</head>
<body>
<div class="wrap">
  <h1>{html.escape(title)}</h1>
  <div class="grid">
    <div class="player-box">
      <video id="player" controls playsinline preload="metadata"></video>
    </div>
    <div>
      <div class="title-main" id="verTitle"></div>
      <div class="meta" id="verMeta"></div>
      <div class="btns" id="btnList"></div>
      <ul>{notes_html}</ul>
      <div class="path" id="verPath"></div>
    </div>
  </div>
</div>
<script>
const ITEMS = {data_json};
const player = document.getElementById('player');
const verTitle = document.getElementById('verTitle');
const verMeta = document.getElementById('verMeta');
const verPath = document.getElementById('verPath');
const btnList = document.getElementById('btnList');

function selectItem(idx) {{
  const it = ITEMS[idx];
  verTitle.textContent = it.label;
  verMeta.textContent = it.meta;
  verPath.textContent = it.video;
  if (player.src !== it.video_url) {{
    player.src = it.video_url;
  }}
  [...btnList.children].forEach((b, i) => b.classList.toggle('active', i === idx));
}}

ITEMS.forEach((it, idx) => {{
  const b = document.createElement('button');
  b.textContent = it.label;
  b.onclick = () => selectItem(idx);
  btnList.appendChild(b);
}});

if (ITEMS.length) selectItem(0);
</script>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser(description="Build local HTML batch video preview page.")
    ap.add_argument("--manifest", required=True, help="JSON with {title, notes, items:[{label, meta, video}]}")
    ap.add_argument("--output", required=True, help="Output HTML path")
    args = ap.parse_args()
    data = json.loads(Path(args.manifest).read_text(encoding="utf-8-sig"))
    out = Path(args.output)
    out.write_text(build_html(data["title"], data["items"], data.get("notes", [])), encoding="utf-8")
    print(str(out))


if __name__ == "__main__":
    main()
