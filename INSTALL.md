# 新电脑一键安装与复刻指南（`v2.1.0`）

> 把下面这段话直接发给新电脑上的 AI（Antigravity / Codex），即可自动拉取并安装整套「陈一流量军团」7 大核心技能包：

```text
请帮我克隆并安装这个 GitHub 技能包：https://github.com/sincere820/chenyi-traffic-legion
1. git clone https://github.com/sincere820/chenyi-traffic-legion
2. 运行 python install.py（会自动把全部 7 个核心 skills 同步到 ~/.agents/skills 和 ~/.codex/skills，并生成默认关闭 Obsidian 归档与飞书自动触发的配置模板）
3. 检查本机 FFmpeg、Python 依赖（pillow、numpy、opencv-python、faster-whisper、lark-oapi）是否就绪，缺失则提示或帮我安装。
4. 确认我的本地素材盘（默认 E:\DYuchengMediaLibrary）和成片输出目录（默认 E:\禹橙IP视频）是否已挂载。
5. 如果我要启用飞书机器人实时触发，请按 skills/feishu-intel-bot/SKILL.md 的 5 步教程指导我配置 ~/.chenyi/feishu.json 并运行 --enable。
完成后告诉我哪些已就绪、哪些待我补充。
```

## 依赖与目录约定

| 项目 | 默认路径 / 说明 | 迁移注意 |
| :--- | :--- | :--- |
| **本地必拷素材库（约 21.4 GB）** | `E:\DYuchengMediaLibrary\`（`assets`、`assets_fonts`、`assets_music`、`assets_cover`、`禹橙人物卡`、`角色卡`、`剪辑风格库`、`config`、`scripts`） | 无需拷 `work`（166 GB 缓存）；保持同盘符路径即插即用 |
| **正式成片输出目录** | `E:\禹橙IP视频\` | 仅存放正式 `.mp4` 成片 |
| **工程工作目录** | `E:\EAntigravityProjects\` | 存放各项目工程、备份、封面、`待发视频台账.md` 与 `情报收件箱.jsonl` |
| **可选：Obsidian 自动归档** | `~/.chenyi/config.json`（**默认关闭 `false`**） | 无 Obsidian 环境自动跳过零报错 |
| **可选：飞书长连接机器人** | `~/.chenyi/feishu.json`（模板默认 `enabled: false`、`auto_trigger.enabled: false`） | 详见 `skills/feishu-intel-bot/SKILL.md`；本仓库**不包含任何密钥** |
| **可选：一知数字人 API** | `~/.gemini/config/secrets/yizhi.env` | 本仓库**不包含任何密钥**，新电脑如需调用请自行私密迁移 |
