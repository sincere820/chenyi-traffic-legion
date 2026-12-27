# 陈一流量军团（`chenyi-traffic-legion`）· `v2.0.0`

> `ChenI AI OS` 上的首发业务军团：**可迁移、可复刻的通用短视频流量生产与全矩阵分发工作流**。  
> **总调用入口**：`chenyi`（默认内置禹橙 IP，可扩展至张琦、臧其超等任意 IP）。

## 新电脑一键安装

详见 [INSTALL.md](INSTALL.md)。把仓库链接 `https://github.com/sincere820/chenyi-traffic-legion` 发给新电脑上的 AI，运行 `python install.py` 即可将全部 5 大核心技能同步到 `~/.agents/skills/` 与 `~/.codex/skills/`。

## 六组 Skills 编制（责任制）

| 职能组 | 技能组名 | 负责交什么 | 已打包 Skills |
| :--- | :--- | :--- | :--- |
| **总控入口** | `chenyi` | 一句话总调度、多 IP 配置切换 | `skills/chenyi/` |
| **情报组** | **情报skills** | 可追溯的热点事实、争议、爆款拆解 | `agent-reach`（按需安装）/ 网页检索 |
| **内容组** | **内容skills** | 选题决策、双行爆款标题、话题标签 | `skills/自动爆款标题/` |
| **制作组** | **制作skills** | 多底片筹备、去气口精剪、8 风格、B-roll 匹配 | `skills/ai-video-creation/`、`skills/chenyi-editing/` |
| **运营组** | **运营skills** | `P1–P8` 优先级、防同质化轮换、预览蓝链、`skydive` 指令、台账 | `skills/auto-publish/` |
| **投流组** | **投流skills** | ADQ 素材测试、加热平台投放（独立预留） | 预留扩展位 |
| **复盘组** | **复盘skills** | 跨版去重审计、质量验收、Obsidian 可选自动归档 | `finalize_delivery.py` 内置开关 + `audit_broll_variants.py` |

## `v2.0.0` 重大升级内容

1. **完整可迁移打包**：聚合 `chenyi`、`auto-publish`、`chenyi-editing`、`ai-video-creation`、`自动爆款标题` 5 大技能 + `install.py` + `INSTALL.md` + `config.example.json`（已剔除 `.venv` 与所有密钥）。
2. **B-roll 视觉筛选与精准匹配规范（`chenyi-editing`）**：抽关键帧看真实画面（拒绝只靠文件名盲配）、置信度 `< 0.6` 宁缺毋滥、连续 3 镜头防同源、快切一句一画面无多余小字、先出 `matches.json` 复核再渲染。
3. **底层脚本级自动入台账（`finalize_delivery.py`）**：无论新旧/并发对话，出片交付至 `E:\禹橙IP视频\` 即自动按标题去重登记到 `待发视频台账.md`（标 `未发`）。
4. **Obsidian 自动归档开关（默认关闭）**：通过 `~/.chenyi/config.json`（`"obsidian_archive": true/false`）或 `CHENYI_OBSIDIAN_ARCHIVE=1` 控制，迁移到无 Obsidian 电脑零报错。
5. **10 账号矩阵与防同质化轮换（`auto-publish`）**：
   - `P1` 禹橙-商业AI赋能 → `P2` 禹橙-AI商业 → `P3` 禹橙思维圈 = 禹橙聊新商业AI = 禹橙-商之道（3号同发）→ `P4` 禹橙商务 → `P5` 禹橙-思维AI赋能 → `P6` 禹橙.禹你同行 → `P7` 禹橙-AI商业思维 → `P8` 商业思维认知观；
   - 跨选题拉丁方错位轮换（避免同一数字人连续发同一个号）、视频号后台字段规范（首帧封面不动 / 描述+短标题 / 广州市 / 原创默认不勾选）、必附在线预览蓝链。
6. **简体中文字幕规范**：强制输出简体中文、无标点按意群断句。
