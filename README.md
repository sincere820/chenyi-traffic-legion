# 陈一流量军团（`chenyi-traffic-legion`）· `v2.1.0`

> `ChenI AI OS` 上的首发业务军团：**可迁移、可复刻的通用短视频流量生产与全矩阵分发工作流**。  
> **总调用入口**：`chenyi`（默认内置禹橙 IP，可扩展至张琦、臧其超等任意 IP）。

## 新电脑一键安装

详见 [INSTALL.md](INSTALL.md)。把仓库链接 `https://github.com/sincere820/chenyi-traffic-legion` 发给新电脑上的 AI，运行 `python install.py` 即可将全部 **7 大核心技能**同步到 `~/.agents/skills/` 与 `~/.codex/skills/`。

## 六组 Skills 编制（责任制）

| 职能组 | 技能组名 | 负责交什么 | 已打包 Skills |
| :--- | :--- | :--- | :--- |
| **总控入口** | `chenyi` | 一句话总调度、多 IP 配置切换、五环全自动工作流 | `skills/chenyi/` |
| **情报组** | **情报skills** | 飞书长连接实时采集 + 实时触发 Antigravity 全流程 | `skills/feishu-intel-bot/`（+ 按需安装 `agent-reach`） |
| **内容组** | **内容skills** | 选题决策、双行爆款标题、话题标签 | `skills/自动爆款标题/` |
| **制作组** | **制作skills** | 8 底片筹备、一知数字人合成、去气口精剪、B-roll 匹配、统一默认红幕封面 | `skills/ai-video-creation/`、`skills/元梦客/`、`skills/chenyi-editing/` |
| **运营组** | **运营skills** | 剪辑前锁定大号优先权、`P1–P8` 优先级、防同质化轮换、预览蓝链、`skydive` 指令、台账 | `skills/auto-publish/` |
| **投流组** | **投流skills** | ADQ 素材测试、加热平台投放（独立预留） | 预留扩展位 |
| **复盘组** | **复盘skills** | 跨版去重审计、质量验收、Obsidian 可选自动归档 | `finalize_delivery.py` 内置开关 + `audit_broll_variants.py` |

## `v2.1.0` 更新内容

1. **新增 `feishu-intel-bot`（`情报skills` · `v2.0.0`）**：
   - 基于飞书官方 `lark-oapi` WebSocket 长连接（免公网 IP / 免服务器），内置完整 5 步飞书建应用教程；
   - 支持开关控制的 **Antigravity 实时自动触发**（收到标题+文案直接新建对话执行「8 底片 → 剪辑前调运营skills优先分配大号 → `chenyi-editing` 严格去重精剪 → 运营skills交付」）；
   - 支持 Windows 开机静默自启开关（`--enable` / `--disable` / `--status`）；新电脑模板默认关闭，绝不含任何真实密钥。
2. **新增 `元梦客`（`制作skills`）**：纳入一知数字人开放接口调用 CLI 与资产参考文档（不含任何 `YIZHI_APP_KEY`）。
3. **全局统一默认红幕封面规则**：在 `chenyi`、`chenyi-editing`、`口播发布封面.md`、`feishu_bot.py` 中统一改为**全部版本采用默认红色封面 `1封面.jpg`**（移除旧的“严禁 8 版第 0 帧同图”冲突条款），待后续多版本封面完成后再切换。
4. **强化 `chenyi-editing` 防复发硬控**：
   - 开头第一句强制纯 A-roll 出镜（讲完钩子前禁盖 B-roll）；
   - 具象实体 B-roll 强制真匹配，缺库必须全网检索合规实拍；
   - 简体中文、无标点、`<=13` 字/屏、跨版重复率 `<10%`（目标 `0%`）；
   - 剪辑前先调运营skills锁定大号优先权。

## `v2.0.0` 核心能力保留

- `finalize_delivery.py` 自动登记 `待发视频台账.md` + 默认关闭的 Obsidian 自动归档开关（`~/.chenyi/config.json`）。
- `auto-publish` 10 账号矩阵 `P1–P8` 严格顺序 + 跨选题拉丁方轮换 + 视频号后台字段规范 + 在线预览蓝链。
- 零密钥、零 `.venv`、零大体积素材，配合移动硬盘 `E:\DYuchengMediaLibrary`（约 21.4 GB 必拷）即可 100% 复刻。
