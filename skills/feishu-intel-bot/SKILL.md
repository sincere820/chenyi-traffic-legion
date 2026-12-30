---
name: feishu-intel-bot
description: 飞书自建长连接机器人（陈一流量军团 · 情报skills 模块）。基于飞书官方 lark-oapi SDK 使用 WebSocket 长连接监听单聊/群聊消息（无需公网 IP 和服务器），自动写入本地情报收件箱、飞书多维表格/云文档，可选联动 Obsidian 归档开关，并支持开关控制的 Antigravity 实时自动触发（收到标题和文案后直接新建对话执行「8底片 → 运营skills优先分配大号 → chenyi-editing严格去重精剪 → 运营skills输出交付」全流程）。支持 Windows 开机自启开关（--enable / --disable / --status）。
metadata:
  version: "2.0.0"
  author: "陈一"
  group: "情报skills"
---

# 飞书自建长连接机器人（`feishu-intel-bot` · `v2.0.0`）

归属：**`ChenI AI OS` → `陈一流量军团` → `情报skills`**  
核心作用：你在飞书里把 **标题 + 文案** 发给机器人 **`陈一情报收集助手`**，本地脚本秒收 → 落盘 + Obsidian →（开启 `auto_trigger` 时）**秒级自动触发 Antigravity 新对话直接执行整套出片全流程** → 飞书回复 **`已同步写入 ✅`**。

---

## 一、飞书后台 5 步搭建教程（新电脑 Agent 一键复刻用）

1. **创建应用**：登录 [飞书开放平台](https://open.feishu.cn/app)，创建一个「企业自建应用」（建议命名：`陈一情报收集助手`），记下 `App ID`。
2. **开启机器人能力**：应用后台 → 「添加应用能力」 → 启用 **机器人**。
3. **开通权限**（「权限管理」→ 应用身份）：
   - 必开消息权限：`im:message`、`im:message.p2p_msg:readonly`、`im:message.group_at_msg:readonly`、`im:message:readonly`、`im:message:send_as_bot`
   - 可选写入权限：多维表格 `bitable:app`、云文档 `docx:document`
4. **配置事件订阅（关键一步）**：
   - 先在本机填好 `~/.chenyi/feishu.json` 并启动一次 `feishu_bot.py`；
   - 再进入「事件与回调」→ 订阅方式选 **「使用长连接接收事件」** → 保存；
   - 添加事件：**`im.message.receive_v1`**（接收消息 v2.0）。
5. **发布并使用**：在「版本管理与发布」创建版本 `1.0.0` 并发布（审核通过后状态为「已启用」）。之后在飞书搜索应用名打开对话窗口即可使用。

> **安全红线**：`App Secret` 仅保存在本地 `~/.chenyi/feishu.json`（或环境变量 `FEISHU_APP_SECRET`），严禁写入脚本、技能文档、聊天记录或上传至 GitHub。

---

## 二、配置文件与开关说明（`~/.chenyi/feishu.json`）

新电脑复制 `config.example.json` 为 `~/.chenyi/feishu.json`（**新电脑默认 `enabled: false` 与 `auto_trigger.enabled: false`**，避免未配置时误运行或误扣额度；主力机可开启为 `true`）：

```json
{
  "enabled": false,
  "app_id": "cli_YOUR_APP_ID",
  "app_secret": "YOUR_APP_SECRET",
  "reply_text": "已同步写入 ✅",
  "inbox_jsonl": "E:\\EAntigravityProjects\\情报收件箱.jsonl",
  "bitable": { "enabled": false, "app_token": "", "table_id": "", "text_field": "文案内容", "time_field": "采集时间", "source_field": "来源" },
  "docx": { "enabled": false, "document_id": "" },
  "auto_trigger": {
    "enabled": false,
    "min_length": 10,
    "ignore_prefixes": ["测试", "test", "备注", "#仅记录"],
    "model": "flash",
    "tags": ["feishu-intel", "chenyi"]
  },
  "on_message_hook": ""
}
```

### 常用控制命令（含开机自启开关）

```powershell
# 1. 安装依赖（只需一次）
pip install lark-oapi

# 2. 打开「陈一情报收集助手」（开启总开关 + 写入 Windows 开机静默自启）
python scripts/feishu_bot.py --enable

# 3. 关闭「陈一情报收集助手」（关闭总开关 + 移除开机自启）
python scripts/feishu_bot.py --disable

# 4. 查看状态（总开关 / 实时触发 / 桥接缓存 / 开机自启 / Obsidian 开关）
python scripts/feishu_bot.py --status

# 5. 启动长连接监听（保存飞书后台长连接前必须先跑一次）
python scripts/feishu_bot.py
```

---

## 三、全自动联动工作流（开启 `auto_trigger` 后）

收到飞书消息（标题 + 文案）后，自动通过 Antigravity 本地 `ConversationService/CreateConversation` 接口创建新对话，并严格按以下顺序执行：

1. **解析标题与文案**（缺标签补 4–6 个，缺标题调 `自动爆款标题`）；
2. **生成 8 个不同形象数字人底片**（`ai-video-creation` + `元梦客`，语速 `1.1`，主力音色 `1280`，查最新余额）；
3. **剪辑前先调运营skills（`auto-publish`）**：按严格 `P1–P8` 优先级与跨选题拉丁方轮换确定账号分配表，**把最优风格、`bgm`、和 `B-roll` 素材优先给大号（`P1–P4`）**；
4. **严格调用 `chenyi-editing` 精剪**（严禁重复历史错误：必须**简体中文、无标点、`<=13`字/屏**、对照原逐字稿修 ASR 错词、开头零等待 `<=0.03s`、收紧 `>0.2s` 停顿、B-roll 关键帧审片/`<0.6` 门控/3镜头防单调/`1.5–3.5s` 快切/无解释小字/跨版零重复、BGM 低于人声 `14dB`、`host_framing` 居中、正式 `.mp4` 输出到 `E:\禹橙IP视频\` 且净空无 `.json`、`finalize_delivery.py` 自动登记 `待发视频台账.md` 并按开关同步 Obsidian）；
5. **交付时再次调运营skills（`auto-publish`）**：输出在线预览蓝链、一知余额、成片与备份路径、账号映射表、可直接复制给 Codex `skydive` 的发布指令（封面默认不变、地点 `广州市`、原创不勾选）、质量检查记录。

> **重启提示**：开机自启后 `feishu_bot.py` 会自动读取 `~/.chenyi/antigravity_bridge.json` 中缓存的连接地址；若 Antigravity 尚未打开或已重启刷新了连接 Token，消息会**安全落盘排队在 `情报收件箱.jsonl`**，不会丢失任何一条文案。在 Antigravity 内重新打开监听或执行 `--sync-bridge` 即可刷新桥接。

---

## 四、触发机制详解：如何触发 Antigravity 与 Codex

### 1. 如何实时触发 Antigravity（当前默认方案）
1. `feishu_bot.py` 通过飞书官方 `lark-oapi` WebSocket 长连接收到 `im.message.receive_v1` 事件。
2. 先完成本地落盘（`情报收件箱.jsonl`）及可选 Obsidian / 多维表格 / 云文档写入。
3. 随后直接向 **Antigravity 内置本地 HTTP+JSON 接口**发起 `POST` 请求：
   ```text
   POST http://<ANTIGRAVITY_LS_ADDRESS>/product.v1.ConversationService/CreateConversation
   Headers:
     Content-Type: application/json
     Connect-Protocol-Version: 1
     x-antigravity-csrf-token: <ANTIGRAVITY_CSRF_TOKEN>
   ```
   （优先读环境变量，开机自启无环境变量时自动回退读取 `~/.chenyi/antigravity_bridge.json` 缓存。）
4. 接口会在 Antigravity 左侧对话列表**立即新建一个对话**（标题 `飞书情报：<首行标题>`），并把完整任务指令喂进去直接开跑 5 环全流程。

### 2. 多 Agent 可选项与随时切换（Antigravity / Codex / 豆包）
**结论：不需要新建飞书机器人！** 同一个飞书机器人内置 `auto_trigger.agent` 可选项（**默认 `antigravity`**），支持以下两种方式随时切换：

1. **永久切换默认 Agent**（改 `~/.chenyi/feishu.json` 的 `auto_trigger.agent`，或直接运行命令行）：
   ```powershell
   python scripts/feishu_bot.py --agent antigravity   # 默认：调用 Antigravity CreateConversation
   python scripts/feishu_bot.py --agent codex         # 切换为 Codex CLI（codex exec -）
   python scripts/feishu_bot.py --agent doubao        # 切换为 豆包（需配置 agents.doubao.webhook_url 或 command）
   ```
2. **单条消息临时指定（不改默认配置）**：
   在飞书发送文案时在最前面加上 `@codex`、`@antigravity` 或 `@doubao`（如 `@codex 标题：...`），该条会临时路由到对应 Agent，下一条依然走默认 Agent。

> **说明**：同一份机器人脚本本身就是跨 Agent 的“总入口”，它只负责接收、落盘、去重和转发；下游无论是调 Antigravity、Codex 还是豆包，都不需要在飞书后台重复开第二个应用。

### 3. 飞书标准输入模板（`标题：` / `文案：` / `备注：`）
在飞书给机器人发消息时，支持三段式结构：
```text
标题：四名大学生高速救火，这才是中国少年的模样
文案：12月23日凌晨6点多，宁夏固原的福银高速上……（这里放纯口播正文，做好语义断句与标点）
备注：本次优先用香港系列和大会场数字人，必须上网搜高速救火新闻图片做画中画
```
- **`标题：`** 可选（有则用原标题，无则自动调用 `自动爆款标题`）。
- **`文案：`** 仅此处进入数字人配音，**`备注：` 绝不会被念进视频里**。
- **`备注：`** 作为本次执行的最高优先级指令（如指定风格、形象、账号或画面要求）。

### 4. 飞书双向进度通知 & 单实例互斥（Codex + Antigravity 通用）
- **开始通知**：收到消息并触发后，飞书秒回 `已同步写入 ✅（...已自动触发Antigravity全流程 🚀 / 已启动Codex剪辑 🚀）`。
- **完成/异常回推**：后台守护线程会自动盯住该任务，完成后在原消息下**自动再回一条**：
  - **Codex**：监听子进程退出，回推耗时 + 本轮新增 `.mp4` 成片清单（若异常退出则回推退出码与日志路径）。
  - **Antigravity**：每 20 秒轮询 `ConversationService/GetConversation`，当状态从 `RUNNING` 转为 `IDLE`（或取消）时，回推耗时 + 本轮新增 `.mp4` 成片清单（或摘要）。
- **单实例互斥**：启动时通过 `~/.chenyi/feishu_bot.pid` 自动清理旧进程，避免多个进程抢同一条飞书消息。
