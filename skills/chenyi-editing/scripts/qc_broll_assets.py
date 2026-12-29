# -*- coding: utf-8 -*-
"""B-roll 素材自动质检：绿幕数字人、近黑、低对比（PPT 感）标为不可用。

用法:
  python qc_broll_assets.py --assign <project>/analysis_broll_assign.json --out <project>/asset_rejects.json
  python qc_broll_assets.py --path a.mp4 --path b.mp4 --out rejects.json

分配阶段读取 asset_rejects.json，凡在名单里的素材直接跳过。
人工目检后再手工补 "manual:原因" 条目（内容与语义不符的素材机检抓不出来）。
"""
import argparse, json, os, subprocess, tempfile

FF = "ffmpeg"
BAD_GREEN, BAD_DARK, BAD_FLAT = 0.10, 26.0, 10.0


def frame(path, outdir):
    out = os.path.join(outdir, os.path.basename(path) + ".jpg")
    subprocess.run([FF, "-v", "error", "-y", "-ss", "0.8", "-i", path, "-frames:v", "1",
                    "-vf", "scale=270:-1", out], capture_output=True)
    return out


def judge(path, outdir):
    import numpy as np
    from PIL import Image
    if not os.path.exists(path):
        return "missing"
    try:
        im = Image.open(frame(path, outdir)).convert("RGB")
    except Exception:
        return "no-frame"
    a = np.asarray(im).astype(np.float32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    green = ((g > 110) & (g > r * 1.6) & (g > b * 1.6)).mean()
    lum, std = a.mean(), a.std()
    why = []
    if green > BAD_GREEN:
        why.append("green%.2f" % green)
    if lum < BAD_DARK:
        why.append("dark%.0f" % lum)
    if std < BAD_FLAT:
        why.append("flat%.0f" % std)
    return ",".join(why)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--assign", help="analysis_broll_assign.json（取其 path 字段）")
    ap.add_argument("--path", action="append", default=[], help="单条素材路径，可重复")
    ap.add_argument("--out", required=True, help="输出 asset_rejects.json")
    args = ap.parse_args()

    paths = list(args.path)
    if args.assign:
        d = json.load(open(args.assign, encoding="utf-8"))
        for v in d.values():
            for it in v:
                if isinstance(it, dict) and it.get("path"):
                    paths.append(it["path"])
    paths = sorted(set(paths))
    outdir = tempfile.mkdtemp(prefix="qc_broll_")
    bad = {}
    for p in paths:
        why = judge(p, outdir)
        if why:
            bad[p] = why
    json.dump(bad, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("%d rejected / %d scanned -> %s" % (len(bad), len(paths), args.out))
    for k, v in bad.items():
        print(v, os.path.basename(k))


if __name__ == "__main__":
    main()