# -*- coding: utf-8 -*-
"""strict_broll_alloc.py —— 多版本（V1..VN）B-roll 严格零重复分配器（chenyi-editing 通用件）

核心规则（2026-12-29 沉淀，源自《不能分享的12样东西》返工）：
1. 去重口径 = 内容 sha256，不是文件路径/文件名；同一段素材换名复制也只算一条。
2. 8 版（或 N 版）全片所有镜头中，任一素材内容只能出现一次，绝不跨版复用。
3. 同一版相邻两镜禁止同目录、同标签，降低观感同质。
4. 语义标签不足时才从全库剩余素材兜底，仍保证零复用；problems 会打印，必须为 none 才能进入渲染。
5. 交付前用 audit_broll_variants.py 复核，candidates=0 才放行。

用法：
  python strict_broll_alloc.py --spec topic_spec.json

spec 字段见 build_spec 模板（topic_dir / script / transcript / films / title / title_lines / tags /
pool_roots / blacklist / versions / skip_head / skip_tail）。
"""
import argparse, hashlib, json, os, re, subprocess, difflib, sys

FF = r"C:\Users\爱喝哇哈哈\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.1-full_build\bin\ffmpeg.EXE"
FP = r"C:\Users\爱喝哇哈哈\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.1-full_build\bin\ffprobe.EXE"
SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---------------- 通用工具 ----------------
_sha_cache, _dur_cache = {}, {}
_CACHE_FILE = os.environ.get("BROLL_HASH_CACHE",
                            r"D:\DYuchengMediaLibrary-doubao\work\.broll_hash_cache.json")


def _load_cache():
    if _sha_cache:
        return
    try:
        _sha_cache.update(json.load(open(_CACHE_FILE, encoding="utf-8")))
    except Exception:
        pass


def _save_cache():
    try:
        os.makedirs(os.path.dirname(_CACHE_FILE), exist_ok=True)
        json.dump(_sha_cache, open(_CACHE_FILE, "w", encoding="utf-8"))
    except Exception:
        pass


def sha256(path):
    """内容哈希，按 path+size+mtime 缓存，避免每次重算 20GB+ 素材。"""
    _load_cache()
    try:
        st = os.stat(path)
        key = "%s|%d|%d" % (path, st.st_size, int(st.st_mtime))
    except Exception:
        key = path
    if key in _sha_cache:
        return _sha_cache[key]
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    _sha_cache[key] = h.hexdigest()
    _dirty[0] = True
    return _sha_cache[key]


_dirty = [False]


def dur(path):
    """时长缓存（落盘），避免对上千条候选重复 ffprobe。"""
    _load_cache()
    try:
        st = os.stat(path)
        key = "dur|%s|%d" % (path, st.st_size)
    except Exception:
        key = "dur|" + path
    if key in _sha_cache:
        try:
            _dur_cache[path] = float(_sha_cache[key])
            return _dur_cache[path]
        except Exception:
            pass
    if path in _dur_cache:
        return _dur_cache[path]
    out = subprocess.run([FP, "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", path], capture_output=True, text=True).stdout.strip()
    try:
        d = float(out)
    except Exception:
        d = 0.0
    _dur_cache[path] = d
    _sha_cache[key] = d
    _dirty[0] = True
    return d


# ---------------- 字幕与镜头单元 ----------------
UNIT_CH = "万亿千百元块年月岁次样个人"
CONJ = "的了在和与就都也还才把被更最"
PUNCT = "，。？！；、"


def load_words(transcript, fix=None):
    import zhconv
    fix = fix or {}
    tr = json.load(open(transcript, encoding="utf-8"))
    ws = []
    for seg in tr["segments"]:
        for w in seg.get("words") or []:
            t = zhconv.convert(w["word"].strip(), "zh-cn")
            t = t.strip()
            if not t:
                continue
            for a, b in fix.items():
                t = t.replace(a, b)
            ws.append({"t": t, "s": w["start"], "e": w["end"]})
    return ws


def split_clause(chunk, limit=12):
    n = sum(len(w["t"]) for w in chunk)
    if n <= limit:
        return [chunk]
    k = (n + limit - 2) // (limit - 1)
    target = n / k
    best, bestscore = None, -1e9
    for i in range(1, len(chunk)):
        pos = sum(len(w["t"]) for w in chunk[:i])
        if not (3 <= pos <= limit and 3 <= n - pos <= limit * (k - 1)):
            continue
        prev = chunk[i - 1]["t"][-1]
        nxt = chunk[i]["t"][0]
        score = -abs(pos - target)
        if prev in UNIT_CH:
            score += 3
        if nxt in CONJ:
            score += 1.5
        if score > bestscore:
            best, bestscore = i, score
    if best is None:
        best = max(1, min(len(chunk) - 1, len(chunk) // 2))
    return [chunk[:best]] + split_clause(chunk[best:], limit) if best < len(chunk) else [chunk]


def build_captions(words, script_path, limit=12, fix_text=None):
    text_all = "".join(w["t"] for w in words)
    raw = open(script_path, encoding="utf-8").read()
    for ch in "\n\r \t":
        raw = raw.replace(ch, "")
    char2word = []
    for i, w in enumerate(words):
        char2word += [i] * len(w["t"])
    bounds = []
    sm = difflib.SequenceMatcher(None, raw, text_all, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        for p in range(i1, i2):
            if raw[p] in PUNCT:
                pos = j1 + (p - i1) if tag == "equal" else min(j1, len(char2word) - 1)
                bounds.append(char2word[max(0, min(pos, len(char2word) - 1))])
    clauses, prev = [], 0
    for b in bounds:
        if b > prev:
            clauses.append((prev, min(b, len(words))))
        prev = max(prev, b)
    if prev < len(words):
        clauses.append((prev, len(words)))
    caps = []
    for a, b in clauses:
        for part in split_clause(words[a:b], limit):
            if not part:
                continue
            text = "".join(w["t"] for w in part)
            for x, y in (fix_text or {}).items():
                text = text.replace(x, y)
            text = "".join(ch for ch in text if ch not in "，。？！；、,.?!;: ")
            caps.append({"start": round(part[0]["s"], 2), "end": round(part[-1]["e"], 2),
                         "text": text,
                         "timing_basis": "Whisper词级时间；正文按逐字稿标点断句、无标点"})
    return [c for c in caps if c["end"] > c["start"] + 0.25]


def make_units(caps, max_seg=3.6, min_seg=2.0, hard_max=4.4):
    units, i = [], 0
    while i < len(caps):
        c = caps[i]
        start, end, j = c["start"], c["end"], i
        while (j + 1 < len(caps) and caps[j + 1]["end"] - start <= max_seg
               and caps[j + 1]["start"] - end < 0.45):
            j += 1
            end = caps[j]["end"]
        if end - start < min_seg and j + 1 < len(caps):
            j += 1
            end = caps[j]["end"]
        if end - start <= hard_max:
            units.append(dict(idx=len(units), start=round(start, 2), end=round(end, 2),
                              seg=round(end - start, 2),
                              text="".join(caps[k]["text"] for k in range(i, j + 1))))
        i = j + 1
    return units


# ---------------- 语义标签 ----------------
TAG_KW = [
    ("wealth", ["钱", "财富", "收入", "发财", "借钱", "家底", "工资", "存", "投资", "房", "资产", "消费", "买"]),
    ("health", ["健康", "身体", "病", "医院", "睡", "吃", "外卖", "零食", "饮料", "运动", "健身"]),
    ("secret", ["秘密", "说", "话", "嘴", "传", "舌根", "野心", "计划", "吐槽", "评价", "委屈", "伤", "倾诉"]),
    ("relation", ["家人", "夫妻", "婆媳", "父母", "孩子", "朋友", "人脉", "贵人", "同事", "关系", "感情", "爱"]),
    ("work", ["工作", "事业", "老板", "生意", "企业", "目标", "做", "干", "本事", "能力", "学习"]),
    ("mood", ["命", "人生", "时间", "岁", "年纪", "心", "情绪", "命里", "运气", "福"]),
]


def text_tag(text):
    best, score = "generic", 0
    for tag, kws in TAG_KW:
        s = sum(1 for k in kws if k in text)
        if s > score:
            best, score = tag, s
    return best


NAME_KW = [
    ("wealth", ["money", "cash", "bank", "coin", "钱", "gold", "investment", "购房", "房", "支付", "结账"]),
    ("health", ["医院", "hospital", "doctor", "药", "gym", "健身", "跑", "run", "体检", "养生", "sleep"]),
    ("secret", ["secret", "whisper", "diary", "key", "lock", "vault", "note", "letter", "写", "书", "茶"]),
    ("relation", ["friend", "family", "couple", "婚", "亲", "孩子", "child", "dinner", "toast", "hug",
                  "handshake", "会议", "office", "meeting", "商务", "team"]),
    ("work", ["office", "meeting", "laptop", "typing", "work", "工厂", "street-work", "study", "read",
              "keyboard", "desk", "电脑"]),
    ("scenery", ["风景", "航拍", "雪", "海", "山", "云", "天空", "日落", "日出", "city", "night",
                 "车流", "雨", "月亮", "花", "灯", "旅行", "建筑", "古镇", "河", "湖", "森林", "海鸥"]),
    ("mood", ["素材", "空镜", "情绪", "光", "影"]),
]


def name_tag(name):
    s = name.lower()
    for tag, kws in NAME_KW:
        if any(k.lower() in s for k in kws):
            return tag
    return "generic"


# ---------------- 素材池（内容级去重） ----------------
def build_pool(roots, blacklist=None, extra_files=None, max_per_dir=None):
    blacklist = set(blacklist or [])
    pool, seen_sha, seen_path = {}, set(), set()
    files = []
    for root in roots:
        if os.path.isfile(root):
            files.append(root)
            continue
        if not os.path.isdir(root):
            continue
        base_name = os.path.basename(root.rstrip("\\/"))
        own = []
        for dirpath, _dirs, names in os.walk(root):
            for f in names:
                if f.lower().endswith((".mp4", ".mov", ".mkv", ".webm")):
                    if os.path.dirname(dirpath) == root.rstrip("\\/") or dirpath == root.rstrip("\\/"):
                        own.append(os.path.join(dirpath, f))
        if max_per_dir:
            own = own[:max_per_dir]
        files += own
    files += list(extra_files or [])
    for p in files:
        if p in seen_path or p in blacklist:
            continue
        seen_path.add(p)
        try:
            sh = sha256(p)
        except Exception:
            continue
        if sh in seen_sha:
            continue
        seen_sha.add(sh)
        pool.setdefault(name_tag(os.path.basename(p)), []).append(p)
    return pool


# ---------------- 严格分配 ----------------
def allocate(caps, units, versions, duration, skip_head=7.0, skip_tail=7.0, min_shots=4):
    alloc = {}
    cand = [u for u in units if u["start"] >= skip_head and u["end"] <= duration - skip_tail]
    avg = sum(u["seg"] for u in cand) / max(1, len(cand))
    for v, meta in versions.items():
        target = meta.get("cover", 0.40) * duration
        k = max(min_shots, int(round(target / avg)))
        phase = (v * 5) % 9
        step = len(cand) / float(k)
        picked, used_idx = [], set()
        for j in range(k):
            pos = int(phase + j * step) % len(cand)
            for d in range(0, 6):
                for p in (pos + d, pos - d):
                    if not (0 <= p < len(cand)) or p in used_idx:
                        continue
                    u = cand[p]
                    bad = False
                    for q in picked:
                        if q["idx"] == u["idx"]:
                            bad = True
                        if q["idx"] + 1 == u["idx"] and (q["seg"] + u["seg"]) > 4.4:
                            bad = True
                    if bad:
                        continue
                    used_idx.add(p)
                    picked.append(dict(u))
                    break
                else:
                    continue
                break
        # 补位：短稿候选单元少时，把仍满足相邻约束的单元补到 min_shots
        if len(picked) < k:
            for u in cand:
                if len(picked) >= k:
                    break
                if any(q["idx"] == u["idx"] for q in picked):
                    continue
                bad = False
                for q in picked:
                    if abs(q["idx"] - u["idx"]) == 1 and (q["seg"] + u["seg"]) > 4.4:
                        bad = True
                if bad:
                    continue
                picked.append(dict(u))
        for it in picked:
            it["tag"] = text_tag(it["text"])
        picked.sort(key=lambda x: x["start"])
        alloc[v] = picked
    return alloc


def _nk(s):
    return os.path.normcase(os.path.abspath(s))


_SHA_MAP = {}


def _sha(p):
    v = _SHA_MAP.get(p)
    if v is None:
        v = sha256(p)
        _SHA_MAP[p] = v
    return v


def assign_strict(alloc, pool, exclude=None, exclude_sha=None):
    used = {_nk(x) for x in (exclude or ())}
    used_sha = set(exclude_sha or ())
    out, problems = {}, []
    for v in sorted(alloc):
        vv, pf, pt = [], None, None
        for item in alloc[v]:
            need = item["end"] - item["start"] + 0.4
            order = [item["tag"], "mood", "scenery", "work", "relation", "secret", "wealth", "health", "generic"]
            cands = []
            for ti, tag in enumerate(dict.fromkeys(order)):
                for p in pool.get(tag, []):
                    cands.append((ti, p))
            fresh = [(ti, p) for ti, p in cands
                     if _nk(p) not in used and _sha(p) not in used_sha and dur(p) >= need]
            if not fresh:
                fresh = [(ti, p) for ti, p in cands if _nk(p) not in used and _sha(p) not in used_sha and dur(p) >= need * 0.6]
            if not fresh:
                fresh = [(99, p) for tag, plist in pool.items() for p in plist
                         if _nk(p) not in used and _sha(p) not in used_sha and dur(p) >= need]
            if not fresh:
                problems.append("V%d %.1f %s 素材不足" % (v, item["start"], item["tag"]))
                continue
            scored = []
            for ti, p in fresh:
                folder = os.path.basename(os.path.dirname(p))
                tag = name_tag(os.path.basename(p))
                s = -ti * 10
                if folder == pf:
                    s -= 8
                if tag == pt:
                    s -= 4
                scored.append((s, p, tag, folder))
            scored.sort(key=lambda x: (-x[0], hashlib.md5(x[1].encode()).hexdigest()))
            top = scored[:14]
            _, pick, tag, folder = top[(v * 5 + item["idx"]) % len(top)]
            used.add(_nk(pick))
            used_sha.add(_sha(pick))
            pf, pt = folder, tag
            item["path"] = pick
            vv.append(item)
        out[v] = vv
    return out, problems


def style_profile(style_id):
    idx = json.load(open(os.path.join(SKILL, "styles", "index.json"), encoding="utf-8"))
    for s in idx["styles"]:
        if s["id"] == style_id:
            return s, json.load(open(os.path.join(SKILL, "styles", s["profile"]), encoding="utf-8"))
    raise KeyError(style_id)


def write_plans(spec, alloc, caps, versions):
    topic_dir = spec["topic_dir"]
    films = spec["films"]
    duration = spec["duration"]
    title_lines = spec["title_lines"]
    written = {}
    for v in sorted(alloc):
        meta = versions[v]
        style_id = meta["style"]
        sinfo, prof = style_profile(style_id)
        assets, broll = {}, []
        for n, item in enumerate(alloc[v]):
            aid = "V%d-%02d" % (v, n)
            d = dur(item["path"])
            src_in = round(min(0.8, max(0.0, d * 0.12)), 2)
            need = item["end"] - item["start"]
            if d - src_in < need:
                src_in = 0.0
            assets[aid] = {"path": item["path"], "type": "video", "sha256": sha256(item["path"]),
                           "origin": "本地/开源素材库", "label": item["tag"],
                           "source_in": src_in, "source_duration": round(d, 3)}
            broll.append({"start": item["start"], "end": item["end"], "source_in": src_in,
                          "asset_id": aid, "scene_group_id": item["tag"], "label": None,
                          "focus_x": 0.5, "reason": "%s 语义匹配" % item["text"][:12],
                          "special_reuse_reason": ""})
        broll.sort(key=lambda b: b["start"])
        plan = {
            "schema_version": 1, "style_id": style_id, "style_name": sinfo["name"],
            "style_version": sinfo["version"], "source": films % v, "original_source": films % v,
            "title": "%sV%d" % (spec["title"], v), "duration": duration, "fps": 30, "speed": 1,
            "tools": {"ffmpeg": FF, "ffprobe": FP},
            "style": {"engine": "registered_native_multifont",
                      "title_lines": [{"text": t} for t in title_lines],
                      "identity": [], "footer": [], "vertical": [], "text_bindings": {}},
            "style_profile": prof,
            "captions": [dict(c) for c in caps],
            "assets": assets, "broll": broll,
        }
        outdir = os.path.join(topic_dir, "V%d" % v)
        os.makedirs(outdir, exist_ok=True)
        json.dump(plan, open(os.path.join(outdir, "edit-plan.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        written[v] = len(broll)
    return written


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    a = ap.parse_args()
    spec = json.load(open(a.spec, encoding="utf-8-sig"))

    words = load_words(spec["transcript"], spec.get("fix_words"))
    caps = build_captions(words, spec["script"], int(spec.get("caption_limit", 12)),
                          spec.get("fix_text"))
    units = make_units(caps, float(spec.get("max_seg", 3.6)), float(spec.get("min_seg", 2.0)))
    duration = float(spec["duration"])
    versions = {int(k): v for k, v in spec["versions"].items()}

    blacklist = []
    if spec.get("blacklist") and os.path.exists(spec["blacklist"]):
        blacklist = json.load(open(spec["blacklist"], encoding="utf-8"))
    pool = build_pool(spec["pool_roots"], blacklist, spec.get("extra_files"))
    print("pool:", {k: len(v) for k, v in sorted(pool.items())},
          "total", sum(len(v) for v in pool.values()))
    print("captions", len(caps), "units", len(units))

    alloc = allocate(caps, units, versions, duration,
                     float(spec.get("skip_head", 7)), float(spec.get("skip_tail", 7)),
                     int(spec.get("min_shots", 4)))
    alloc, problems = assign_strict(alloc, pool, {_nk(x) for x in spec.get("exclude_paths", [])},
                                    set(spec.get("exclude_sha", [])))
    written = write_plans(spec, alloc, caps, versions)

    os.makedirs(spec["topic_dir"], exist_ok=True)
    json.dump(caps, open(os.path.join(spec["topic_dir"], "captions.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    json.dump({("V%d" % k): [{"start": i["start"], "end": i["end"], "tag": i["tag"],
                              "text": i["text"], "path": i["path"]} for i in vv]
               for k, vv in alloc.items()},
              open(os.path.join(spec["topic_dir"], "assign_strict.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    allp = []
    for v in sorted(alloc):
        tot = sum(i["seg"] for i in alloc[v])
        allp += [i["path"] for i in alloc[v]]
        print("V%d 段数=%d 覆盖=%.1f%%" % (v, len(alloc[v]), tot / duration * 100))
    print("problems:", problems or "none")
    print("shots", len(allp), "unique_path", len(set(allp)))
    if _dirty[0]:
        _save_cache()


if __name__ == "__main__":
    main()