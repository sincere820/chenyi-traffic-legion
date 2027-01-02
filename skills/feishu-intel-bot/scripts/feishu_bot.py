"""Feishu long-connection (WebSocket) intel collector bot using official lark-oapi SDK.

Flow:
  Receive im.message.receive_v1 -> dedupe by message_id
    -> write to local intel inbox JSONL
    -> (optional) write to Feishu Bitable / Docx
    -> (optional) append to Obsidian if ~/.chenyi/config.json enables obsidian_archive
    -> (optional) auto-trigger default agent (antigravity | codex | doubao | hook),
       with per-message prefix override (@codex / @antigravity / @doubao)
    -> reply confirmation message in Feishu chat.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import shlex
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_FEISHU_CFG = Path.home() / ".chenyi" / "feishu.json"
DEFAULT_GLOBAL_CFG = Path.home() / ".chenyi" / "config.json"
DEFAULT_BRIDGE_CFG = Path.home() / ".chenyi" / "antigravity_bridge.json"
DEFAULT_PID_FILE = Path.home() / ".chenyi" / "feishu_bot.pid"
DEFAULT_SEEN_FILE = Path.home() / ".chenyi" / "seen_messages.json"
DEFAULT_OUTPUT_DIR = Path(r"E:\禹橙IP视频")
STARTUP_DIR = Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
STARTUP_VBS = STARTUP_DIR / "陈一情报收集助手.vbs"
SEEN_MAX = 500
VALID_AGENTS = ("antigravity", "codex", "doubao", "hook")

DEFAULT_PROMPT_TEMPLATE = (
    "【飞书机器人实时触发任务】收到新任务（时间：{received_at}）：\n\n"
    "【标题】{title_text}\n"
    "【口播正文（仅此部分配音，严禁把备注内容念进去）】\n{script_text}\n\n"
    "【本次备注 / 特殊要求（最高优先执行，严禁配音）】\n{note_text}\n\n"
    "用户已授权全自动执行「陈一流量军团（`chenyi`）」标准全流程，请严格按顺序完成：\n"
    "1. **内容组·原封不动、断句纠错与TTS数字转中文**：目前采用**原封不动的内容**发布；若【标题】非空则直接用原标题（**标题不需要转中文数字**），为空则调用 `自动爆款标题`；【本次备注】只作为本次执行约束，绝不能混入正文配音！**仅在送数字人 TTS 配音时**做好语义断句、标点、错别字纠正并调用 `元梦客/scripts/tts_text_normalize.py` 把阿拉伯数字转为中文数字（`9`→`九`、`2027年`→`二零二七年`）；**字幕不需要转中文数字**，补齐 4–6 个标签。\n"
    "2. **自动生成多形象数字人底片（S 级高优池 + 随机轮换）**：调用 `ai-video-creation` + `元梦客`（默认语速 1.0–1.1，**严禁减速**，主力音色 1280）。优先从截图核验的 **S 级高优主力池**（`12559`、`13543`、`12323`、`12292`、`7907`、`13544`、`15259`、`15261`、`15263`、`12629`、`13561`，搭配 A 级 `13545`/`13555`–`13557`/`15262`/`12628`/`14135`/`4866`）中**随机抽选 8 个并打散顺序**（严禁固定绑定同一批 ID，严禁频繁使用效果差的 `13695`/`7596`/`11545`/`5608`/`5738`/`6224`/`13558`/`13559`；`14158` 仅国风/禅意选题选；若备注有指定则优先按备注），落盘项目 `raw_inputs\\` 并查询一知最新余额。\n"
    "3. **剪辑前先调用运营skills（`auto-publish`）做三重随机洗牌**：对 **`(数字人形象, 风格 CY-011~CY-018, 账号 P1~P8)`** 必须做**随机交叉打散**（严禁把某个风格固定死绑在某个数字人或编号上，严禁每次 `V1→P1` 固定映射），同时确保大号（`P1–P4`）优先获得最优的风格、`bgm` 和 `B-roll`。\n"
    "4. **严格调用 `chenyi-editing` 完成强差异化精剪**（严禁平台同质化与历史问题）：\n"
    "   - **简体中文无标点字幕（保留原稿阿拉伯数字）**：意群断句（<=13字/屏）、**无标点符号**、对照原逐字稿修正 ASR 同音错词；**字幕不需要用中文数字，对照原稿保留 `2027年`/`9样` 等正常阿拉伯数字即可**；\n"
    "   - **开头与节奏**：开头第一句必须纯 A-roll 出镜，开头零等待（<=0.03s），收紧 >0.2s 停顿，语速仅允许 1.0–1.1 微调，**严禁低于 1.0 减速**；\n"
    "   - **构图与边框美学（严禁遮头）**：加边框/风格模板（`CY-011`–`CY-018`）时必须从美学角度匹配数字人景别与色调，先抽帧检查，**绝不允许边框或标题条遮住头顶/面部**（必要时用 `host_framing` 下移或微缩居中）；\n"
    "   - **8 条 B-roll 零重复 + 时事热点必搜**：8 条之间 B-roll 严禁重复（仅极个别关键链例外），充分利用本地新增 10+ GB 素材及 `E:\\DYuchengMediaLibrary\\assets\\b-roll素材库1-自行检索画面添加.mp4`（可切分镜头）。凡涉及**热点事件、具体新闻、人名、时事**（如救火新闻等），**必须主动去互联网搜索对应真实新闻视频或高清时事图片（做推拉/MG 动画）以画中画或 B-roll 插入**，增强观众代入感，严禁用无关空镜凑数！不加解释性小字；\n"
    "   - **封面与交付**：混音 BGM 低于人声 14dB、首帧封面**统一采用默认红色封面**（`E:\\DYuchengMediaLibrary\\assets_cover\\1封面.jpg`）；正式 `.mp4`（命名 `V几_对应账号名#标签.mp4`）输出到 `E:\\禹橙IP视频\\`（净空无 `.json`），无 BGM 无封面备份留存项目目录，并确保 `finalize_delivery.py` 自动登记 `待发视频台账.md`（及按开关归档 Obsidian）。\n"
    "5. **交付时再次调用运营skills（`auto-publish`）**：按已验证标准格式输出完整结果（在线预览蓝链、一知最新余额、成片与备份路径、账号映射表、可直接复制给 Codex `skydive` 的发布指令：封面默认不变/地点广州市/原创不勾选、质量检查记录）。"
)


def load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        print(f"[WARN] Failed to parse {path}: {exc}", flush=True)
        return {}


def save_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def sync_bridge_from_env() -> bool:
    """Persist current Antigravity LS address & CSRF token for startup-launched bot."""
    addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip()
    csrf = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
    proj = os.environ.get("ANTIGRAVITY_PROJECT_ID", "").strip()
    if addr and csrf:
        save_json(
            DEFAULT_BRIDGE_CFG,
            {
                "ls_address": addr,
                "csrf_token": csrf,
                "project_id": proj,
                "updated_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            },
        )
        return True
    return False


def get_bridge_credentials() -> tuple[str, str, str]:
    addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip()
    csrf = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
    proj = os.environ.get("ANTIGRAVITY_PROJECT_ID", "").strip()
    if addr and csrf:
        return addr, csrf, proj
    cached = load_json(DEFAULT_BRIDGE_CFG)
    return (
        str(cached.get("ls_address") or "").strip(),
        str(cached.get("csrf_token") or "").strip(),
        str(cached.get("project_id") or "").strip(),
    )


def default_agents_block() -> dict[str, Any]:
    return {
        "antigravity": {"model": "flash", "tags": ["feishu-intel", "chenyi"]},
        "codex": {"command": "codex exec -", "cwd": r"E:\EAntigravityProjects"},
        "doubao": {"webhook_url": "", "command": ""},
    }


def load_config(config_path: Path) -> dict[str, Any]:
    cfg = load_json(config_path)
    cfg.setdefault("enabled", True)
    cfg["app_id"] = os.environ.get("FEISHU_APP_ID") or cfg.get("app_id", "")
    cfg["app_secret"] = os.environ.get("FEISHU_APP_SECRET") or cfg.get("app_secret", "")
    cfg.setdefault("reply_text", "已同步写入 ✅")
    cfg.setdefault("inbox_jsonl", r"E:\EAntigravityProjects\情报收件箱.jsonl")
    cfg.setdefault("bitable", {"enabled": False})
    cfg.setdefault("docx", {"enabled": False})
    cfg.setdefault("on_message_hook", "")

    at = cfg.get("auto_trigger")
    if not isinstance(at, dict):
        at = {}
    at.setdefault("enabled", False)
    at.setdefault("agent", "antigravity")
    at.setdefault("min_length", 10)
    at.setdefault("ignore_prefixes", ["测试", "test", "备注", "#仅记录"])
    at.setdefault("model", "flash")
    at.setdefault("tags", ["feishu-intel", "chenyi"])
    at.setdefault("prompt_template", DEFAULT_PROMPT_TEMPLATE)
    agents = at.get("agents")
    if not isinstance(agents, dict):
        agents = {}
    for k, v in default_agents_block().items():
        if k not in agents or not isinstance(agents[k], dict):
            agents[k] = v
        else:
            for subk, subv in v.items():
                agents[k].setdefault(subk, subv)
    at["agents"] = agents
    cfg["auto_trigger"] = at
    return cfg


def is_placeholder(val: str) -> bool:
    return (not val) or ("YOUR_" in val) or (val.endswith("xxxx"))


def install_startup_vbs(config_path: Path) -> Path:
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    exe = str(pythonw if pythonw.exists() else Path(sys.executable))
    script = str(Path(__file__).resolve())
    cmd = f'"{exe}" "{script}" --config "{config_path.resolve()}"'
    vbs = (
        'Set WshShell = CreateObject("WScript.Shell")\n'
        f'WshShell.Run "{cmd.replace(chr(34), chr(34) * 2)}", 0, False\n'
    )
    STARTUP_DIR.mkdir(parents=True, exist_ok=True)
    STARTUP_VBS.write_text(vbs, encoding="utf-16")
    return STARTUP_VBS


def remove_startup_vbs() -> bool:
    if STARTUP_VBS.exists():
        STARTUP_VBS.unlink()
        return True
    return False


def append_local_inbox(inbox_path: Path, payload: dict[str, Any]) -> str:
    inbox_path.parent.mkdir(parents=True, exist_ok=True)
    with inbox_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False) + "\n")
    return "本地情报收件箱"


def maybe_append_obsidian(text: str, ts: str) -> str | None:
    gcfg = load_json(DEFAULT_GLOBAL_CFG)
    enabled = os.environ.get("CHENYI_OBSIDIAN_ARCHIVE") == "1" or bool(gcfg.get("obsidian_archive"))
    if not enabled:
        return None
    obs_path_raw = gcfg.get("obsidian_archive_path") or ""
    if not obs_path_raw:
        return None
    obs_path = Path(obs_path_raw)
    if not obs_path.parent.exists():
        return None
    block = f"\n\n## {ts} · 飞书情报采集\n\n{text.strip()}\n"
    with obs_path.open("a", encoding="utf-8") as f:
        f.write(block)
    return "Obsidian"


def parse_intel_fields(text: str) -> tuple[str, str, str]:
    """Parse 标题： / 文案： / 备注： sections so 备注 is never spoken as script."""
    import re as _re
    m = list(_re.finditer(r"(?m)^(标题|文案|备注)\s*[：:]\s*", text))
    if not m:
        return "", text.strip(), "无"
    sections: dict[str, str] = {}
    for idx, match in enumerate(m):
        key = match.group(1)
        start = match.end()
        end = m[idx + 1].start() if idx + 1 < len(m) else len(text)
        val = text[start:end].strip()
        sections[key] = f"{sections[key]}\n{val}".strip() if key in sections and val else val
    title_val = sections.get("标题", "").strip() or "（未提供，请调用自动爆款标题生成）"
    script_val = sections.get("文案", "").strip() or text.strip()
    note_val = sections.get("备注", "").strip() or "无"
    return title_val, script_val, note_val


def resolve_target_agent(cfg: dict[str, Any], text: str) -> tuple[str, str]:
    """Allow per-message @codex/@antigravity/@doubao override without changing default."""
    at = cfg.get("auto_trigger") or {}
    default_agent = str(at.get("agent") or "antigravity").lower()
    stripped = text.strip()
    lower = stripped.lower()
    for ag in VALID_AGENTS:
        for prefix in (f"@{ag}", f"#{ag}"):
            if lower.startswith(prefix):
                clean = stripped[len(prefix):].lstrip(" :：\n\t")
                return ag, clean or stripped
    return default_agent, stripped


def format_elapsed(seconds: float) -> str:
    secs = max(0, int(seconds))
    mins, rem = divmod(secs, 60)
    hours, mins = divmod(mins, 60)
    if hours:
        return f"{hours}小时{mins}分{rem}秒"
    if mins:
        return f"{mins}分{rem}秒"
    return f"{rem}秒"


def list_recent_mp4s(since_ts: float, limit: int = 8) -> list[str]:
    if not DEFAULT_OUTPUT_DIR.exists():
        return []
    hits: list[tuple[float, str]] = []
    try:
        for p in DEFAULT_OUTPUT_DIR.glob("*.mp4"):
            mtime = p.stat().st_mtime
            if mtime >= since_ts:
                hits.append((mtime, p.name))
    except Exception:
        return []
    hits.sort(reverse=True)
    return [name for _, name in hits[:limit]]


def ensure_single_instance() -> None:
    """Terminate any older feishu_bot.py instance so only one WebSocket client stays active."""
    DEFAULT_PID_FILE.parent.mkdir(parents=True, exist_ok=True)
    my_pid = os.getpid()
    if DEFAULT_PID_FILE.exists():
        try:
            old_pid = int(DEFAULT_PID_FILE.read_text(encoding="utf-8").strip())
            if old_pid and old_pid != my_pid:
                subprocess.run(
                    ["taskkill", "/F", "/PID", str(old_pid)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
        except Exception:
            pass
    DEFAULT_PID_FILE.write_text(str(my_pid), encoding="utf-8")


def watch_codex_completion(
    api_client: Any,
    message_id: str,
    proc: subprocess.Popen[Any],
    title: str,
    log_path: Path,
    started_at: float,
) -> None:
    try:
        rc = proc.wait()
        elapsed = format_elapsed(time.time() - started_at)
        mp4s = list_recent_mp4s(started_at)
        if rc == 0:
            lines = [f"✅ Codex 剪辑完成：《{title.removeprefix('飞书情报：')}》", f"耗时：{elapsed}"]
            if mp4s:
                lines.append(f"新增成片（{len(mp4s)} 条）：")
                lines.extend(f"- {name}" for name in mp4s)
            else:
                lines.append(f"日志：{log_path}")
        else:
            lines = [
                f"❌ Codex 执行异常（退出码 {rc}）：《{title.removeprefix('飞书情报：')}》",
                f"耗时：{elapsed}",
                f"请查看日志：{log_path}",
            ]
        reply_message(api_client, message_id, "\n".join(lines))
        print(f"[DONE:codex] rc={rc} elapsed={elapsed} ({title})", flush=True)
    except Exception as exc:
        print(f"[WARN] Codex watcher error: {exc}", flush=True)


def watch_antigravity_completion(
    api_client: Any,
    message_id: str,
    addr: str,
    csrf: str,
    conv_id: str,
    title: str,
    started_at: float,
) -> None:
    url = f"http://{addr}/product.v1.ConversationService/GetConversation"
    saw_running = False
    idle_streak = 0
    max_wait_sec = 3 * 3600
    try:
        while time.time() - started_at < max_wait_sec:
            time.sleep(20)
            req = urllib.request.Request(
                url,
                data=json.dumps({"conversationId": conv_id}).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Connect-Protocol-Version": "1",
                    "x-antigravity-csrf-token": csrf,
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=10) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
            except Exception:
                continue

            state = (data.get("conversation") or data).get("state") or {}
            run_state = str(state.get("runState") or "")
            if run_state == "RUN_STATE_RUNNING":
                saw_running = True
                idle_streak = 0
                continue
            if run_state == "RUN_STATE_CANCELLING":
                elapsed = format_elapsed(time.time() - started_at)
                reply_message(
                    api_client,
                    message_id,
                    f"⚠️ Antigravity 任务已停止/取消：《{title.removeprefix('飞书情报：')}》\n耗时：{elapsed}",
                )
                return
            if run_state == "RUN_STATE_IDLE":
                idle_streak += 1
                if saw_running or idle_streak >= 2:
                    elapsed = format_elapsed(time.time() - started_at)
                    mp4s = list_recent_mp4s(started_at)
                    lines = [f"✅ Antigravity 任务已完成：《{title.removeprefix('飞书情报：')}》", f"耗时：{elapsed}"]
                    if mp4s:
                        lines.append(f"新增成片（{len(mp4s)} 条）：")
                        lines.extend(f"- {name}" for name in mp4s)
                    else:
                        summary = str(state.get("summary") or "").strip()
                        if summary:
                            lines.append(f"摘要：{summary[:120]}")
                    reply_message(api_client, message_id, "\n".join(lines))
                    print(f"[DONE:antigravity] {conv_id} elapsed={elapsed}", flush=True)
                    return
    except Exception as exc:
        print(f"[WARN] Antigravity watcher error: {exc}", flush=True)


def trigger_antigravity(
    cfg: dict[str, Any],
    prompt: str,
    title: str,
    api_client: Any = None,
    message_id: str = "",
) -> str:
    at = cfg.get("auto_trigger") or {}
    ag_cfg = (at.get("agents") or {}).get("antigravity") or {}
    addr, csrf, proj = get_bridge_credentials()
    if not addr or not csrf:
        print("[WARN] Antigravity bridge address/token missing; queued in inbox only.", flush=True)
        return "待打开Antigravity后处理"

    body: dict[str, Any] = {
        "title": title,
        "model": ag_cfg.get("model") or at.get("model") or "flash",
        "tags": ag_cfg.get("tags") or at.get("tags") or ["feishu-intel", "chenyi"],
        "prompt": [{"text": prompt}],
    }
    if proj:
        body["projectId"] = proj

    url = f"http://{addr}/product.v1.ConversationService/CreateConversation"
    req = urllib.request.Request(
        url,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Connect-Protocol-Version": "1",
            "x-antigravity-csrf-token": csrf,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            resp_data = json.loads(resp.read().decode("utf-8"))
            conv_id = ((resp_data.get("conversation") or {}).get("id")) or ""
            print(f"[TRIGGERED:antigravity] {conv_id} ({title})", flush=True)
            if api_client and message_id and conv_id:
                threading.Thread(
                    target=watch_antigravity_completion,
                    args=(api_client, message_id, addr, csrf, conv_id, title, time.time()),
                    daemon=True,
                ).start()
            return "已自动触发Antigravity全流程 🚀"
    except urllib.error.URLError as exc:
        print(f"[ERROR] Failed to trigger Antigravity ({addr}): {exc}", flush=True)
        return "Antigravity未响应(已入队)"
    except Exception as exc:
        print(f"[ERROR] Unexpected Antigravity trigger error: {exc}", flush=True)
        return "触发异常(已入队)"


def trigger_codex(
    cfg: dict[str, Any],
    prompt: str,
    title: str,
    api_client: Any = None,
    message_id: str = "",
) -> str:
    at = cfg.get("auto_trigger") or {}
    codex_cfg = (at.get("agents") or {}).get("codex") or {}
    cmd = (codex_cfg.get("command") or "codex exec -").strip()
    args = shlex.split(cmd, posix=False)
    if codex_cfg.get("cli_path"):
        args[0] = codex_cfg["cli_path"]
        prompt += f"\n本机 Python 用完整路径 {Path(sys.executable).with_name('python.exe')}，FFmpeg 在 E:/DYuchengMediaLibrary/tools/ffmpeg/ffmpeg-9.0-essentials_build/bin 。目录访问失败按标准自动审批重试并检查输出。"
    exe_name = args[0]
    if not shutil.which(exe_name) and not Path(exe_name).exists():
        print(f"[WARN] Codex executable '{exe_name}' not found; queued in inbox.", flush=True)
        return "Codex未在PATH找到(已入队收件箱)"

    cwd = codex_cfg.get("cwd") or str(Path.home())
    if not Path(cwd).exists():
        cwd = str(Path.home())
    try:
        log_dir = Path.home() / ".chenyi" / "codex-runs"
        log_dir.mkdir(parents=True, exist_ok=True)
        log_path = log_dir / f"{dt.datetime.now():%Y%m%d-%H%M%S-%f}.log"
        log = log_path.open("wb")
        env={k:v for k,v in os.environ.items() if not k.upper().startswith("CODEX_") or k.upper() in {"CODEX_HOME","CODEX_SANDBOX_NETWORK_DISABLED","CODEX_PERMISSION_PROFILE"}}
        env["PATH"]=os.pathsep.join([str(Path(sys.executable).parent),r"E:\DYuchengMediaLibrary\tools\ffmpeg\ffmpeg-9.0-essentials_build\bin",env.get("PATH","")])
        prompt_path = log_path.with_suffix(".prompt.txt")
        prompt_path.write_text(prompt, encoding="utf-8")
        prompt_input = prompt_path.open("rb")
        proc = subprocess.Popen(
            args,
            env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            shell=False,
            cwd=cwd,
            stdin=prompt_input,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        log.close()
        prompt_input.close()
        try:
            exit_code = proc.wait(timeout=1.5)
        except subprocess.TimeoutExpired:
            exit_code = None
        if exit_code is not None and exit_code != 0:
            print(f"[ERROR] Codex exited immediately: code={exit_code}, log={log_path}", flush=True)
            return "Codex启动失败(已入队收件箱)"
        print(f"[TRIGGERED:codex] pid={proc.pid} log={log_path} ({title})", flush=True)
        if api_client and message_id:
            threading.Thread(
                target=watch_codex_completion,
                args=(api_client, message_id, proc, title, log_path, time.time()),
                daemon=True,
            ).start()
        return f"已启动Codex剪辑 🚀（PID:{proc.pid}，完成后自动回推）"
    except Exception as exc:
        print(f"[ERROR] Failed to launch Codex: {exc}", flush=True)
        return "Codex启动异常(已入队)"


def trigger_doubao(cfg: dict[str, Any], prompt: str, payload: dict[str, Any]) -> str:
    at = cfg.get("auto_trigger") or {}
    db_cfg = (at.get("agents") or {}).get("doubao") or {}
    webhook = (db_cfg.get("webhook_url") or "").strip()
    cmd = (db_cfg.get("command") or "").strip()

    if webhook:
        try:
            body = json.dumps({"prompt": prompt, **payload}, ensure_ascii=False).encode("utf-8")
            req = urllib.request.Request(
                webhook,
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10):
                pass
            print(f"[TRIGGERED:doubao:webhook] {webhook}", flush=True)
            return "已自动转发豆包Webhook"
        except Exception as exc:
            print(f"[ERROR] Doubao webhook failed: {exc}", flush=True)
            return "豆包Webhook异常(已入队)"

    if cmd:
        try:
            proc = subprocess.Popen(
                cmd,
                shell=True,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if proc.stdin:
                proc.stdin.write(prompt.encode("utf-8"))
                proc.stdin.close()
            print(f"[TRIGGERED:doubao:cmd] pid={proc.pid}", flush=True)
            return "已自动触发豆包脚本"
        except Exception as exc:
            print(f"[ERROR] Doubao command failed: {exc}", flush=True)
            return "豆包脚本异常(已入队)"

    print("[WARN] Doubao has no local CLI/webhook configured; queued in inbox.", flush=True)
    return "已入队(豆包需配置webhook_url或command)"


def dispatch_agent(
    cfg: dict[str, Any],
    raw_text: str,
    ts: str,
    payload: dict[str, Any],
    api_client: Any = None,
    message_id: str = "",
) -> str | None:
    at = cfg.get("auto_trigger") or {}
    if not at.get("enabled"):
        return None

    target_agent, clean_text = resolve_target_agent(cfg, raw_text)
    if len(clean_text) < int(at.get("min_length", 10)):
        print(f"[SKIP-TRIGGER] Message too short ({len(clean_text)} chars).", flush=True)
        return None
    for prefix in at.get("ignore_prefixes") or []:
        if prefix and clean_text.lower().startswith(str(prefix).lower()):
            print(f"[SKIP-TRIGGER] Matched ignore prefix: {prefix}", flush=True)
            return None

    title_val, script_val, note_val = parse_intel_fields(clean_text)
    first_line = (title_val if not title_val.startswith("（") else clean_text.splitlines()[0])[:24]
    if target_agent == "codex" and clean_text.startswith("标题：军团链路联调"):
        return trigger_codex(cfg, "仅回复已收到联调消息 不调用工具 不生成 不发布", "军团链路联调", api_client, message_id)
    title = f"飞书情报：{first_line}"
    tpl = at.get("prompt_template") or DEFAULT_PROMPT_TEMPLATE
    prompt = (
        tpl.replace("{received_at}", ts)
        .replace("{text}", clean_text)
        .replace("{title_text}", title_val)
        .replace("{script_text}", script_val)
        .replace("{note_text}", note_val)
    )

    if clean_text.startswith(("标题：","标题:")) and ("文案：" in clean_text or "文案:" in clean_text):
        prompt += "\n锁定飞书原稿，直接按【口播正文】配音（严禁把【备注】念进配音），不自行改稿或因核验暂停。已明确要求仅测试、禁止生成或禁止发布的限制优先。生成前排查已有订单，不重复扣费。实际发布另须明确授权。"
    if target_agent == "antigravity":
        return trigger_antigravity(cfg, prompt, title, api_client, message_id)
    if target_agent == "codex":
        return trigger_codex(cfg, prompt, title, api_client, message_id)
    if target_agent == "doubao":
        return trigger_doubao(cfg, prompt, payload)
    if target_agent == "hook":
        hook_cmd = (cfg.get("on_message_hook") or "").strip()
        if hook_cmd:
            run_hook(hook_cmd, {"prompt": prompt, **payload})
            return "已触发自定义Hook"
        return "未配置on_message_hook(已入队)"

    print(f"[WARN] Unknown agent '{target_agent}', falling back to antigravity.", flush=True)
    return trigger_antigravity(cfg, prompt, title, api_client, message_id)


def write_bitable(client: Any, cfg: dict[str, Any], text: str, ts: str) -> str | None:
    bt = cfg.get("bitable") or {}
    if not bt.get("enabled"):
        return None
    app_token = (bt.get("app_token") or "").strip()
    table_id = (bt.get("table_id") or "").strip()
    if not app_token or not table_id:
        return None
    from lark_oapi.api.bitable.v1 import AppTableRecord, CreateAppTableRecordRequest

    fields: dict[str, Any] = {bt.get("text_field") or "文案内容": text}
    if bt.get("time_field"):
        fields[bt["time_field"]] = ts
    if bt.get("source_field"):
        fields[bt["source_field"]] = "飞书机器人"

    req = (
        CreateAppTableRecordRequest.builder()
        .app_token(app_token)
        .table_id(table_id)
        .request_body(AppTableRecord.builder().fields(fields).build())
        .build()
    )
    resp = client.bitable.v1.app_table_record.create(req)
    if not resp.success():
        print(f"[ERROR] Bitable write failed: code={resp.code}, msg={resp.msg}", flush=True)
        return None
    return "多维表格"


def write_docx(client: Any, cfg: dict[str, Any], text: str, ts: str) -> str | None:
    dc = cfg.get("docx") or {}
    if not dc.get("enabled"):
        return None
    doc_id = (dc.get("document_id") or "").strip()
    if not doc_id:
        return None
    from lark_oapi.api.docx.v1 import (
        Block,
        CreateDocumentBlockChildrenRequest,
        CreateDocumentBlockChildrenRequestBody,
        Text,
        TextElement,
        TextRun,
    )

    content = f"[{ts}] {text.strip()}"
    block = (
        Block.builder()
        .block_type(2)
        .text(
            Text.builder()
            .elements([TextElement.builder().text_run(TextRun.builder().content(content).build()).build()])
            .build()
        )
        .build()
    )
    req = (
        CreateDocumentBlockChildrenRequest.builder()
        .document_id(doc_id)
        .block_id(doc_id)
        .request_body(CreateDocumentBlockChildrenRequestBody.builder().children([block]).build())
        .build()
    )
    resp = client.docx.v1.document_block_children.create(req)
    if not resp.success():
        print(f"[ERROR] Docx write failed: code={resp.code}, msg={resp.msg}", flush=True)
        return None
    return "云文档"


def reply_message(client: Any, message_id: str, text: str) -> None:
    from lark_oapi.api.im.v1 import ReplyMessageRequest, ReplyMessageRequestBody

    req = (
        ReplyMessageRequest.builder()
        .message_id(message_id)
        .request_body(
            ReplyMessageRequestBody.builder()
            .msg_type("text")
            .content(json.dumps({"text": text}, ensure_ascii=False))
            .build()
        )
        .build()
    )
    resp = client.im.v1.message.reply(req)
    if not resp.success():
        print(f"[ERROR] Reply failed: code={resp.code}, msg={resp.msg}", flush=True)


def run_hook(hook_cmd: str, payload: dict[str, Any]) -> None:
    if not hook_cmd.strip():
        return
    try:
        subprocess.Popen(
            hook_cmd,
            shell=True,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ).communicate(input=json.dumps(payload, ensure_ascii=False).encode("utf-8"), timeout=2)
    except Exception as exc:
        print(f"[WARN] Hook invocation failed: {exc}", flush=True)


def extract_text(msg_type: str, content_raw: str) -> str:
    if msg_type == "text":
        try:
            return str(json.loads(content_raw).get("text", "")).strip()
        except Exception:
            return content_raw.strip()
    return f"[{msg_type}] {content_raw}".strip()


def print_status(cfg: dict[str, Any], config_path: Path) -> int:
    addr, csrf, _ = get_bridge_credentials()
    at = cfg.get("auto_trigger") or {}
    print(f"Config file: {config_path} ({'exists' if config_path.exists() else 'missing'})")
    print(f"Bot enabled switch: {bool(cfg.get('enabled', True))}")
    print(f"app_id: {'OK' if not is_placeholder(cfg['app_id']) else 'MISSING / PLACEHOLDER'}")
    print(f"app_secret: {'OK' if not is_placeholder(cfg['app_secret']) else 'MISSING / PLACEHOLDER'}")
    print(f"inbox_jsonl: {cfg['inbox_jsonl']}")
    print(f"auto_trigger enabled: {bool(at.get('enabled'))}")
    print(f"default_agent: {at.get('agent', 'antigravity')} (options: {', '.join(VALID_AGENTS)})")
    print(f"antigravity_bridge: {'READY' if (addr and csrf) else 'NOT_CACHED'}")
    print(f"startup_autostart: {'ENABLED' if STARTUP_VBS.exists() else 'DISABLED'} ({STARTUP_VBS})")
    gcfg = load_json(DEFAULT_GLOBAL_CFG)
    print(f"obsidian_archive (from global config): {bool(gcfg.get('obsidian_archive'))}")
    try:
        import lark_oapi  # noqa: F401
        print("lark-oapi SDK: INSTALLED")
    except ImportError:
        print("lark-oapi SDK: MISSING (run: pip install lark-oapi)")
        return 1
    if is_placeholder(cfg["app_id"]) or is_placeholder(cfg["app_secret"]):
        return 2
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Feishu long-connection intel bot (ChenI AI OS)")
    parser.add_argument("--config", type=Path, default=DEFAULT_FEISHU_CFG, help="Path to feishu.json")
    parser.add_argument("--check", action="store_true", help="Check config, switch, and SDK status")
    parser.add_argument("--status", action="store_true", help="Alias for --check")
    parser.add_argument("--enable", action="store_true", help="Enable bot switch and Windows startup autostart")
    parser.add_argument("--disable", action="store_true", help="Disable bot switch and remove Windows startup autostart")
    parser.add_argument("--agent", choices=VALID_AGENTS, help="Switch default target agent (antigravity|codex|doubao|hook)")
    parser.add_argument("--sync-bridge", action="store_true", help="Cache current Antigravity LS env vars to bridge file")
    args = parser.parse_args()

    if args.sync_bridge:
        ok = sync_bridge_from_env()
        print("BRIDGE_SYNCED" if ok else "BRIDGE_ENV_MISSING")
        return 0 if ok else 1

    sync_bridge_from_env()

    if args.agent:
        raw = load_json(args.config)
        at = raw.get("auto_trigger") if isinstance(raw.get("auto_trigger"), dict) else {}
        at["agent"] = args.agent
        raw["auto_trigger"] = at
        save_json(args.config, raw)
        print(f"DEFAULT_AGENT_SWITCHED: {args.agent}")
        if not (args.enable or args.disable or args.check or args.status):
            return 0

    if args.enable:
        raw = load_json(args.config)
        raw["enabled"] = True
        save_json(args.config, raw)
        vbs_path = install_startup_vbs(args.config)
        print(f"ENABLED: bot switch=true, startup={vbs_path}")
        return 0

    if args.disable:
        raw = load_json(args.config)
        raw["enabled"] = False
        save_json(args.config, raw)
        removed = remove_startup_vbs()
        print(f"DISABLED: bot switch=false, startup_removed={removed}")
        return 0

    cfg = load_config(args.config)
    if args.check or args.status:
        return print_status(cfg, args.config)

    if not cfg.get("enabled", True):
        print("[STOPPED] Bot switch is disabled (enabled=false) in feishu.json. Run with --enable to turn on.", flush=True)
        return 0

    if is_placeholder(cfg["app_id"]) or is_placeholder(cfg["app_secret"]):
        print(
            f"[ERROR] Please configure real app_id and app_secret in {args.config} "
            "(or set FEISHU_APP_ID / FEISHU_APP_SECRET env vars).",
            file=sys.stderr,
        )
        return 2

    import lark_oapi as lark
    from lark_oapi.api.im.v1 import P2ImMessageReceiveV1

    api_client = (
        lark.Client.builder()
        .app_id(cfg["app_id"])
        .app_secret(cfg["app_secret"])
        .log_level(lark.LogLevel.INFO)
        .build()
    )

    seen_ids: list[str] = []
    seen_set: set[str] = set()
    seen_lock = threading.Lock()
    inbox_path = Path(cfg["inbox_jsonl"])
    known_chats: set[str] = set()
    bot_start_ms = int(time.time() * 1000)

    # Seed seen_set and known_chats from persistent cache + inbox so restarts never replay old messages
    if DEFAULT_SEEN_FILE.exists():
        try:
            cached_seen = json.loads(DEFAULT_SEEN_FILE.read_text(encoding="utf-8"))
            if isinstance(cached_seen, list):
                for mid in cached_seen[-SEEN_MAX:]:
                    if mid and mid not in seen_set:
                        seen_set.add(mid)
                        seen_ids.append(mid)
        except Exception:
            pass
    if inbox_path.exists():
        try:
            for line in inbox_path.read_text(encoding="utf-8").splitlines()[-200:]:
                if not line.strip():
                    continue
                rec = json.loads(line)
                mid = rec.get("message_id") or ""
                cid = rec.get("chat_id") or ""
                if cid:
                    known_chats.add(cid)
                if mid and mid not in seen_set:
                    seen_set.add(mid)
                    seen_ids.append(mid)
        except Exception:
            pass

    def mark_seen(msg_id: str) -> bool:
        with seen_lock:
            if msg_id in seen_set:
                return False
            if msg_id:
                seen_set.add(msg_id)
                seen_ids.append(msg_id)
                if len(seen_ids) > SEEN_MAX:
                    old = seen_ids.pop(0)
                    seen_set.discard(old)
                try:
                    DEFAULT_SEEN_FILE.parent.mkdir(parents=True, exist_ok=True)
                    DEFAULT_SEEN_FILE.write_text(
                        json.dumps(seen_ids[-SEEN_MAX:], ensure_ascii=False),
                        encoding="utf-8",
                    )
                except Exception:
                    pass
            return True

    def process_incoming(
        msg_id: str,
        chat_id: str,
        chat_type: str,
        msg_type: str,
        content_raw: str,
        source: str = "ws",
    ) -> None:
        if not mark_seen(msg_id):
            return
        if chat_id:
            known_chats.add(chat_id)

        text = extract_text(msg_type, content_raw)
        if not text:
            return

        ts = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        payload = {
            "received_at": ts,
            "message_id": msg_id,
            "chat_id": chat_id,
            "chat_type": chat_type,
            "message_type": msg_type,
            "text": text,
        }
        print(f"[RECV:{source}] {ts} | {msg_id} | {text[:80]}", flush=True)

        targets: list[str] = []
        targets.append(append_local_inbox(inbox_path, payload))

        bt_res = write_bitable(api_client, cfg, text, ts)
        if bt_res:
            targets.append(bt_res)

        dc_res = write_docx(api_client, cfg, text, ts)
        if dc_res:
            targets.append(dc_res)

        obs_res = maybe_append_obsidian(text, ts)
        if obs_res:
            targets.append(obs_res)

        trig_res = dispatch_agent(load_config(args.config), text, ts, payload, api_client, msg_id)
        if trig_res:
            targets.append(trig_res)
        elif cfg.get("on_message_hook"):
            run_hook(cfg.get("on_message_hook") or "", payload)

        reply_tpl = cfg.get("reply_text") or "已同步写入 ✅"
        suffix = f"（{'、'.join(targets)}）" if targets else ""
        reply_message(api_client, msg_id, f"{reply_tpl}{suffix}")

    def on_message(data: P2ImMessageReceiveV1) -> None:
        event = data.event
        if not event or not event.message:
            return
        msg = event.message
        process_incoming(
            msg.message_id or "",
            msg.chat_id or "",
            msg.chat_type or "",
            msg.message_type or "",
            msg.content or "",
            source="ws",
        )

    def poll_known_chats() -> None:
        """Fallback REST poller every 10s in case Feishu WebSocket misses an event."""
        from lark_oapi.api.im.v1 import ListMessageRequest

        while True:
            time.sleep(10)
            for cid in list(known_chats):
                try:
                    req = (
                        ListMessageRequest.builder()
                        .container_id_type("chat")
                        .container_id(cid)
                        .sort_type("ByCreateTimeDesc")
                        .page_size(5)
                        .build()
                    )
                    resp = api_client.im.v1.message.list(req)
                    if not resp.success() or not resp.data or not resp.data.items:
                        continue
                    for m in reversed(resp.data.items):
                        if m.deleted:
                            continue
                        if not m.sender or m.sender.sender_type != "user":
                            continue
                        try:
                            ctime = int(m.create_time or 0)
                        except Exception:
                            ctime = 0
                        if ctime and ctime < bot_start_ms:
                            continue
                        mid = m.message_id or ""
                        if not mid:
                            continue
                        with seen_lock:
                            already = mid in seen_set
                        if already:
                            continue
                        content_raw = (m.body.content if m.body else "") or ""
                        process_incoming(
                            mid,
                            cid,
                            "p2p",
                            m.msg_type or "text",
                            content_raw,
                            source="poll",
                        )
                except Exception as exc:
                    print(f"[WARN] Fallback poll error ({cid}): {exc}", flush=True)

    handler = (
        lark.EventDispatcherHandler.builder("", "")
        .register_p2_im_message_receive_v1(on_message)
        .build()
    )

    ws_client = lark.ws.Client(
        cfg["app_id"],
        cfg["app_secret"],
        event_handler=handler,
        log_level=lark.LogLevel.INFO,
    )
    ensure_single_instance()
    threading.Thread(target=poll_known_chats, daemon=True).start()
    print(f"[START] Feishu bot listening (pid={os.getpid()}, default_agent={cfg['auto_trigger']['agent']}, fallback_poll=10s) ...", flush=True)
    ws_client.start()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
