#!/usr/bin/env python3
"""YiWise (一知) Open API CLI for Yucheng digital human video generation.

Zero third-party dependencies (Python standard library only).
Never prints or embeds AppKey. Reads credentials from:
  1. Environment variables: YIZHI_APP_ID / YIZHI_APP_KEY
  2. Default local env file: ~/.gemini/config/secrets/yizhi.env
  3. Optional --env-file argument
"""

import argparse
import datetime
import hashlib
import json
import mimetypes
import os
import re
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import uuid

BASE_URL = "https://meta.yiwise.com"
DEFAULT_OUT_DIR = r"E:\DYuchengMediaLibrary\input"
DEFAULT_ENV_FILE = os.path.join(os.path.expanduser("~"), ".gemini", "config", "secrets", "yizhi.env")

KNOWN_MODELS = {
    12559: ("禹橙-上海户外", "户外", False),
    12628: ("禹橙-户外1", "户外", False),
    5738:  ("禹橙户外", "户外", False),
    12629: ("禹橙-户外2", "户外", False),
    13543: ("禹橙迪拜", "迪拜", False),
    13544: ("禹橙迪拜2", "迪拜", False),
    13545: ("禹橙迪拜3", "迪拜", False),
    13556: ("禹橙迪拜5", "迪拜", False),
    13555: ("禹橙迪拜4", "迪拜", False),
    13557: ("禹橙迪拜6", "迪拜", False),
    13559: ("禹橙迪拜8", "迪拜", False),
    13568: ("禹橙迪拜11", "迪拜", False),
    13561: ("禹橙迪拜9", "迪拜", False),
    13558: ("禹橙迪拜7", "迪拜", False),
    13567: ("禹橙迪拜10", "迪拜", False),
    15259: ("禹橙香港一", "香港", False),
    15261: ("禹橙香港二", "香港", False),
    15263: ("禹橙香港四", "香港", False),
    15262: ("禹橙香港三", "香港", False),
    12323: ("禹橙大会场", "大会场/现场", False),
    12292: ("禹橙大会场1", "大会场/现场", False),
    6223:  ("禹橙熬鹰现场", "大会场/现场", False),
    6150:  ("禹橙熬鹰", "大会场/现场", False),
    6224:  ("禹橙熬鹰现场1", "大会场/现场", False),
    7907:  ("禹橙办公室2（重训）", "室内/直播", False),
    13695: ("禹橙家中钢铁侠", "室内/直播", False),
    7900:  ("禹橙办公室1", "室内/直播", False),
    14135: ("禹橙直播间", "室内/直播", False),
    14158: ("明心书院禹橙", "室内/直播", False),
    4866:  ("禹橙", "通用/绿幕", False),
    5608:  ("禹橙 数字人2", "通用/绿幕", False),
    7596:  ("禹橙数字人商业版", "通用/绿幕", False),
    11545: ("禹橙绿幕数字人", "通用/绿幕", True),
}

BLOCKED_MODELS = {14156, 14443, 14420, 14411, 12556, 13200, 15342, 13201, 15264}

KNOWN_VOICES = {
    1280: ("S_zbEd8iTV", "禹橙（主力默认）", 2),
    3464: ("S_h0npSIVB1", "禹橙（备选）", 2),
    3331: ("S_f7ByIGov1", "禹橙（新）", 2),
    1279: ("S_Dz1I4iTV", "禹橙（未启用）", 2),
}


def load_env_file(path):
    vals = {}
    if not path or not os.path.exists(path):
        return vals
    with open(path, "r", encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            vals[k] = v
    return vals


def get_credentials(env_file=None):
    app_id = os.environ.get("YIZHI_APP_ID")
    app_key = os.environ.get("YIZHI_APP_KEY")
    if not (app_id and app_key):
        for candidate in [env_file, DEFAULT_ENV_FILE]:
            vals = load_env_file(candidate)
            app_id = app_id or vals.get("YIZHI_APP_ID")
            app_key = app_key or vals.get("YIZHI_APP_KEY")
            if app_id and app_key:
                break
    if not (app_id and app_key):
        raise RuntimeError(
            "未找到 YIZHI_APP_ID / YIZHI_APP_KEY。请设置环境变量或配置 "
            f"{DEFAULT_ENV_FILE}。"
        )
    return app_id, app_key


class YiZhiClient:
    def __init__(self, app_id, app_key):
        self.app_id = app_id
        self.app_key = app_key

    def _headers(self, content_type=None):
        ts = str(int(time.time()))
        sign = hashlib.md5(f"{self.app_id}{self.app_key}{ts}".encode("utf-8")).hexdigest()
        h = {
            "req_from": "C",
            "timestamp": ts,
            "app_id": self.app_id,
            "authorization": sign,
        }
        if content_type:
            h["Content-Type"] = content_type
        return h

    def get(self, path, params=None, timeout=30):
        url = BASE_URL + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers=self._headers(), method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            res = json.loads(r.read().decode("utf-8"))
        if res.get("code") != 200:
            raise RuntimeError(f"GET {path} 失败 (code={res.get('code')}): {res.get('resultMsg')}")
        return res.get("data")

    def post_json(self, path, payload, timeout=60):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            BASE_URL + path,
            data=body,
            headers=self._headers("application/json; charset=utf-8"),
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as r:
            res = json.loads(r.read().decode("utf-8"))
        if res.get("code") != 200:
            raise RuntimeError(f"POST {path} 失败 (code={res.get('code')}): {res.get('resultMsg')}")
        return res.get("data")

    def upload_file(self, path, file_path, timeout=180):
        if not os.path.isfile(file_path):
            raise FileNotFoundError(f"上传文件不存在: {file_path}")
        boundary = uuid.uuid4().hex
        filename = os.path.basename(file_path)
        mime = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        with open(file_path, "rb") as f:
            file_bytes = f.read()
        prefix = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
            f"Content-Type: {mime}\r\n\r\n"
        ).encode("utf-8")
        suffix = f"\r\n--{boundary}--\r\n".encode("utf-8")
        req = urllib.request.Request(
            BASE_URL + path,
            data=prefix + file_bytes + suffix,
            headers=self._headers(f"multipart/form-data; boundary={boundary}"),
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as r:
            res = json.loads(r.read().decode("utf-8"))
        if res.get("code") != 200:
            raise RuntimeError(f"UPLOAD {path} 失败 (code={res.get('code')}): {res.get('resultMsg')}")
        return res.get("data")

    def get_balance(self):
        return self.get("/openApiDigitalPerson/customer/getUserVideoInfo")

    def get_model(self, asset_id):
        data = self.get("/openApiDigitalPerson/customer/customizeAssets", {"digitalPersonAssetsId": asset_id})
        if not data:
            raise RuntimeError(f"未查到数字人模型: {asset_id}")
        return data[0]

    def get_voice(self, audio_asset_id):
        return self.get("/openApiDigitalPerson/customer/getAudioAssetsById", {"audioAssetsId": audio_asset_id})


def sanitize_filename(name):
    name = re.sub(r'[<>:"/\\|?*\r\n\t]+', "_", name).strip(" ._")
    return name or "yizhi_video"


def resolve_voice_id(voice_arg):
    s = str(voice_arg).strip()
    if s.isdigit():
        return int(s)
    for aid, (tid, _, _) in KNOWN_VOICES.items():
        if tid == s:
            return aid
    raise ValueError(f"无法识别音色参数 '{voice_arg}'，请传 audioAssetsId（如 1280）或已知 templateId（如 S_zbEd8iTV）。")


def download_file(url, dest_path, timeout=300):
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as r, open(dest_path, "wb") as f:
        while True:
            chunk = r.read(1024 * 256)
            if not chunk:
                break
            f.write(chunk)


def print_json(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def cmd_balance(client, _args):
    info = client.get_balance()
    print_json({
        "userId": info.get("userId"),
        "name": info.get("name"),
        "videoComposeMin": info.get("videoComposeMin"),
        "videoComposeSec": info.get("videoComposeSec"),
        "remainComposeTime": info.get("remainComposeTime"),
        "remainModelNum": info.get("remainModelNum"),
    })


def cmd_list_assets(_client, args):
    models = []
    for mid, (name, cat, matting) in KNOWN_MODELS.items():
        if args.cat and args.cat not in cat:
            continue
        if args.query and args.query.lower() not in name.lower() and args.query not in str(mid):
            continue
        models.append({"id": mid, "name": name, "category": cat, "isMatting": matting})
    voices = [
        {"audioAssetsId": aid, "templateId": tid, "name": name, "sourceType": st}
        for aid, (tid, name, st) in KNOWN_VOICES.items()
    ]
    print_json({"models": models, "voices": voices, "blockedModelIds": sorted(BLOCKED_MODELS)})


def cmd_inspect(client, args):
    out = {}
    if args.model:
        m = client.get_model(args.model)
        out["model"] = {
            "digitalPersonAssetsId": m.get("digitalPersonAssetsId"),
            "name": m.get("name"),
            "type": m.get("type"),
            "expire": m.get("expire"),
            "isMatting": m.get("isMatting"),
            "resolution": m.get("resolution"),
            "videoDuration": m.get("videoDuration"),
            "previewUrl": m.get("previewUrl"),
        }
    if args.audio:
        aid = resolve_voice_id(args.audio)
        v = client.get_voice(aid)
        out["voice"] = {
            "audioAssetsId": v.get("audioAssetsId"),
            "name": v.get("name"),
            "templateId": v.get("templateId"),
            "sourceType": v.get("sourceType"),
            "type": v.get("type"),
            "expire": v.get("expire"),
        }
    print_json(out)


def cmd_generate(client, args):
    model_ids = [int(x.strip()) for x in args.models.split(",") if x.strip()]
    if not model_ids:
        raise ValueError("请通过 --models 指定至少一个 digitalPersonAssetsId。")
    for mid in model_ids:
        if mid in BLOCKED_MODELS:
            raise ValueError(f"模型 {mid} 属于审核未过/训练失败状态，已阻止调用。")

    if args.audio and (args.text or args.text_file):
        raise ValueError("--audio（真人录音驱动）与 --text / --text-file（TTS）不能同时指定。")
    if not args.audio and not (args.text or args.text_file):
        raise ValueError("请提供 --text / --text-file（TTS）或 --audio（本地录音文件）。")

    script_text = None
    if args.text_file:
        with open(args.text_file, "r", encoding="utf-8-sig") as f:
            script_text = f.read().strip()
    elif args.text:
        script_text = args.text.strip()

    if not args.audio and not script_text:
        raise ValueError("口播文案为空。")

    if args.audio and not os.path.isfile(args.audio):
        raise FileNotFoundError(f"本地音频文件不存在: {args.audio}")
    if args.bg and not os.path.isfile(args.bg):
        raise FileNotFoundError(f"背景图文件不存在: {args.bg}")

    out_dir = args.out_dir or DEFAULT_OUT_DIR
    os.makedirs(out_dir, exist_ok=True)

    # 1. Check balance
    balance_before = client.get_balance()

    # 2. Fetch model metadata
    models_meta = []
    for mid in model_ids:
        m = client.get_model(mid)
        if m.get("type") != "CUSTOMIZED" or m.get("expire"):
            raise RuntimeError(f"模型 {mid} 当前不可用: type={m.get('type')}, expire={m.get('expire')}")
        if not m.get("previewUrl"):
            raise RuntimeError(f"模型 {mid} 缺少 previewUrl。")
        models_meta.append(m)

    # 3. Fetch voice metadata (if TTS)
    voice_meta = None
    if not args.audio:
        voice_id = resolve_voice_id(args.voice)
        voice_meta = client.get_voice(voice_id)
        if voice_meta.get("type") != "CUSTOMIZED" or voice_meta.get("expire"):
            raise RuntimeError(f"音色 {voice_id} 当前不可用: type={voice_meta.get('type')}, expire={voice_meta.get('expire')}")

    # Normalize speechStr
    speed_val = float(args.speed)
    speech_str = int(speed_val) if speed_val.is_integer() else speed_val

    plan = {
        "mode": "custom_audio" if args.audio else "tts",
        "models": [
            {"id": m["digitalPersonAssetsId"], "name": KNOWN_MODELS.get(m["digitalPersonAssetsId"], (m.get("name"), "", False))[0], "isMatting": m.get("isMatting")}
            for m in models_meta
        ],
        "voice": None if not voice_meta else {
            "audioAssetsId": voice_meta.get("audioAssetsId"),
            "templateId": voice_meta.get("templateId"),
            "sourceType": voice_meta.get("sourceType"),
            "speed": speech_str,
            "volume": args.volume,
        },
        "customAudio": args.audio,
        "backgroundImage": args.bg,
        "outDir": out_dir,
        "resolution": args.resolution,
        "balanceBefore": f"{balance_before.get('videoComposeMin')}分{balance_before.get('videoComposeSec')}秒",
    }

    if args.dry_run:
        plan["dryRun"] = True
        print_json(plan)
        return

    # 4. Prepare audio (shared across all models in batch!)
    tmp_tts_path = None
    try:
        if args.audio:
            upload_src = args.audio
        else:
            tts_raw = client.post_json("/openApiDigitalPerson/customer/compose", {
                "voice": voice_meta["templateId"],
                "sourceType": voice_meta["sourceType"],
                "textList": [script_text],
                "volume": int(args.volume),
                "speechStr": speech_str,
                "role": "Default",
                "lang": "zh-CN",
                "style": "default",
            })
            tts = json.loads(tts_raw) if isinstance(tts_raw, str) else tts_raw
            if not tts or not tts.get("url"):
                raise RuntimeError(f"TTS 合成返回异常: {tts_raw}")
            ext = os.path.splitext(urllib.parse.urlparse(tts["url"]).path)[1] or ".wav"
            fd, tmp_tts_path = tempfile.mkstemp(prefix="yizhi_tts_", suffix=ext)
            os.close(fd)
            download_file(tts["url"], tmp_tts_path)
            upload_src = tmp_tts_path

        audio_info = client.upload_file("/openApiDigitalPerson/customer/uploadAudio", upload_src)
        if not audio_info or not audio_info.get("audioId") or not audio_info.get("url"):
            raise RuntimeError(f"uploadAudio 返回异常: {audio_info}")
    finally:
        if tmp_tts_path and os.path.exists(tmp_tts_path):
            try:
                os.remove(tmp_tts_path)
            except OSError:
                pass

    # 5. Optional background upload
    bg_track = None
    if args.bg:
        bg_info = client.upload_file("/openApiDigitalPerson/customer/uploadBackground", args.bg)
        if not bg_info or not bg_info.get("backgroundId") or not bg_info.get("url"):
            raise RuntimeError(f"uploadBackground 返回异常: {bg_info}")
        bg_track = {
            "backgroundId": bg_info["backgroundId"],
            "mediaURL": bg_info["url"],
        }

    # 6. Submit composeWithAudio for each model
    base_title = args.name or datetime.datetime.now().strftime("yizhi_%Y%m%d_%H%M%S")
    tasks = []
    for idx, m in enumerate(models_meta):
        mid = m["digitalPersonAssetsId"]
        label = KNOWN_MODELS.get(mid, (m.get("name") or str(mid), "", False))[0]
        task_name = base_title if len(models_meta) == 1 else f"{base_title}_{label}_{mid}"

        track_po = {
            "audioTrack": [{
                "duration": audio_info["duration"],
                "digitalPersonWorksUploadAudioId": audio_info["audioId"],
                "mediaURL": audio_info["url"],
            }],
            "digitalPersonTrack": [{
                "digitalPersonAssetsId": mid,
                "scale": 1,
                "type": "Video",
                "mediaURL": m["previewUrl"],
                "name": m.get("name") or label,
                "x": 0, "y": 0, "z": 1,
                "width": 1080, "height": 1920,
                "startFrame": 0,
            }],
        }
        if bg_track:
            track_po["backGroundImageTrack"] = bg_track

        works_id = client.post_json("/openApiDigitalPerson/customer/composeWithAudio", {
            "name": task_name,
            "align": 1,
            "resolution": args.resolution,
            "sceneVOList": [{
                "orderBy": 1,
                "trackPO": track_po,
            }],
        })
        if args.out_file and len(models_meta) == 1:
            dest = args.out_file if os.path.isabs(args.out_file) else os.path.join(out_dir, args.out_file)
        else:
            dest = os.path.join(out_dir, sanitize_filename(task_name) + ".mp4")
        tasks.append({
            "modelId": mid,
            "modelName": label,
            "taskName": task_name,
            "worksId": works_id,
            "destPath": dest,
            "status": "PENDING",
        })
        print(f"[提交成功] 模型 {mid} ({label}) -> worksId={works_id}", file=sys.stderr, flush=True)

    # 7. Poll all tasks until finished
    deadline = time.time() + args.timeout
    pending = list(tasks)
    while pending and time.time() < deadline:
        time.sleep(args.poll_interval)
        still_pending = []
        for t in pending:
            detail = client.get("/openApiDigitalPerson/customer/detail", {"digitalPersonWorksId": t["worksId"]})
            status = detail.get("status")
            t["status"] = status
            if status == "SUCCESS":
                works_url = detail.get("worksUrl")
                if not works_url:
                    raise RuntimeError(f"任务 {t['worksId']} SUCCESS 但缺少 worksUrl。")
                download_file(works_url, t["destPath"])
                t["duration"] = detail.get("duration")
                t["worksUrl"] = works_url
                t["fileSize"] = os.path.getsize(t["destPath"])
                print(f"[完成] worksId={t['worksId']} 时长={t['duration']}s -> {t['destPath']}", file=sys.stderr, flush=True)
            elif status == "FAIL":
                t["failRemark"] = detail.get("failRemark")
                raise RuntimeError(f"任务 {t['worksId']} (模型 {t['modelId']}) 合成失败: {t['failRemark']}")
            else:
                print(f"[进行中] worksId={t['worksId']} 状态={status}", file=sys.stderr, flush=True)
                still_pending.append(t)
        pending = still_pending

    if pending:
        raise TimeoutError(f"等待超时（{args.timeout}s），仍有未完成任务: {[t['worksId'] for t in pending]}")

    balance_after = client.get_balance()
    print_json({
        "audioDuration": audio_info.get("duration"),
        "tasks": tasks,
        "balanceAfter": f"{balance_after.get('videoComposeMin')}分{balance_after.get('videoComposeSec')}秒",
        "remainModelNum": balance_after.get("remainModelNum"),
    })


def main():
    parser = argparse.ArgumentParser(description="一知（YiWise）数字人视频生成 CLI")
    parser.add_argument("--env-file", default=None, help="可选 .env 路径（默认读取 ~/.gemini/config/secrets/yizhi.env）")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("balance", help="查询当前剩余时长与模型额度")

    p_list = sub.add_parser("list-assets", help="列出内置可用数字人与音色清单")
    p_list.add_argument("--cat", default="", help="按分类筛选（户外/迪拜/香港/大会场/室内/通用）")
    p_list.add_argument("--query", default="", help="按名称或 ID 搜索")

    p_ins = sub.add_parser("inspect", help="实时校验指定模型与音色元数据")
    p_ins.add_argument("--model", type=int, default=0)
    p_ins.add_argument("--audio", default="")

    p_gen = sub.add_parser("generate", help="生成数字人口播视频")
    p_gen.add_argument("--models", default="12559", help="数字人 ID，多个用英文逗号分隔，如 12559,13543")
    p_gen.add_argument("--voice", default="1280", help="音色 audioAssetsId（如 1280）或 templateId（如 S_zbEd8iTV）")
    p_gen.add_argument("--text", default="", help="口播逐字稿文本")
    p_gen.add_argument("--text-file", default="", help="UTF-8 口播逐字稿文件路径")
    p_gen.add_argument("--audio", default="", help="本地真人录音路径（指定后跳过 TTS）")
    p_gen.add_argument("--bg", default="", help="背景图路径（绿幕模型 11545 使用）")
    p_gen.add_argument("--name", default="", help="视频任务名称（也是默认文件名）")
    p_gen.add_argument("--speed", type=float, default=1.0, help="语速 speechStr，默认 1.0")
    p_gen.add_argument("--volume", type=int, default=100, help="音量，默认 100")
    p_gen.add_argument("--resolution", default="1080P", help="分辨率，默认 1080P")
    p_gen.add_argument("--out-dir", default=DEFAULT_OUT_DIR, help=f"成片保存目录，默认 {DEFAULT_OUT_DIR}")
    p_gen.add_argument("--out-file", default="", help="单模型时自定义输出文件名或绝对路径")
    p_gen.add_argument("--poll-interval", type=int, default=10, help="轮询间隔（秒），默认 10")
    p_gen.add_argument("--timeout", type=int, default=900, help="最大等待时间（秒），默认 900")
    p_gen.add_argument("--dry-run", action="store_true", help="仅校验余额与元数据并打印计划，不消耗额度")

    args = parser.parse_args()
    if args.cmd == "list-assets":
        cmd_list_assets(None, args)
        return

    app_id, app_key = get_credentials(args.env_file)
    client = YiZhiClient(app_id, app_key)

    if args.cmd == "balance":
        cmd_balance(client, args)
    elif args.cmd == "inspect":
        cmd_inspect(client, args)
    elif args.cmd == "generate":
        cmd_generate(client, args)


if __name__ == "__main__":
    main()
