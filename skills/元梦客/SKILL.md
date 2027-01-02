---
name: 元梦客
description: >-
  调用一知（YiWise）开放接口生成禹橙数字人口播视频：支持文案转语音（TTS）+ 数字人合成、
  真人录音直接驱动、绿幕抠像（11545）换背景、多形象批量复用同一段音频去重、查询账号余额与
  资产元数据。当用户提到“一知”“YiWise”“数字人视频”“禹橙数字人”“12559”等模型 ID，
  或粘贴可视化选择器生成的调用指令，或提到“元梦客”时，自动使用本技能。
---

# 一知（YiWise）数字人视频生成

使用内置零依赖 Python CLI 脚本 [yizhi_cli.py](./scripts/yizhi_cli.py) 完成全部一知开放接口操作，不要手动拼凑签名或硬编码密钥。

## 默认配置

* **密钥来源**（脚本自动按顺序读取，严禁在回复或日志中打印 `YIZHI_APP_KEY`）：
  1. 当前进程环境变量 `YIZHI_APP_ID` / `YIZHI_APP_KEY`
  2. 本机文件 `C:\Users\爱喝哇哈哈\.gemini\config\secrets\yizhi.env`
  3. 可选 `--env-file <路径>`
* **默认成片目录**：`E:\DYuchengMediaLibrary\input`
* **默认数字人模型**：`12559`（禹橙-上海户外，外滩夜景，高频主力）
* **默认音色**：`1280`（`templateId=S_zbEd8iTV`，`sourceType=2`，主力默认）
* **完整 33 个可用模型 & 4 个音色速查表**：按需阅读 [assets.md](./references/assets.md)
* **可视化选择器**（用户想看长相/试听音色时推荐）：`C:\Users\爱喝哇哈哈\.gemini\antigravity\scratch\yizhi-selector\index.html`

## 常用命令

### 1. 查询当前实时余额（只读，不扣额度）

```powershell
python "C:\Users\爱喝哇哈哈\.gemini\config\skills\元梦客\scripts\yizhi_cli.py" balance
```

### 2. 查询资产列表或校验指定模型/音色

```powershell
python "C:\Users\爱喝哇哈哈\.gemini\config\skills\元梦客\scripts\yizhi_cli.py" list-assets
python "C:\Users\爱喝哇哈哈\.gemini\config\skills\元梦客\scripts\yizhi_cli.py" inspect --model 12559 --audio 1280
```

### 3. 文案 → TTS → 数字人视频（最常用）

先用 `--dry-run` 可在不消耗额度的情况下检查余额、模型 `previewUrl`、音色 `sourceType` 与请求计划；正式生成时去掉 `--dry-run`：

```powershell
python "C:\Users\爱喝哇哈哈\.gemini\config\skills\元梦客\scripts\yizhi_cli.py" generate `
  --models 12559 `
  --voice 1280 `
  --speed 1.0 `
  --volume 100 `
  --name "2026-12-25_主题" `
  --text "这里放口播逐字稿" `
  --out-dir "E:\DYuchengMediaLibrary\input"
```

* 长文案建议写入临时 `.txt` 文件后用 `--text-file <路径>`（避免 PowerShell 引号转义问题）。
* **送 TTS 前必做阿拉伯数字转中文数字**：所有送入数字人合成的口播文案，先用 `scripts/tts_text_normalize.py` 把年份（`2027年` → `二零二七年`）、数量（`9` → `九`）、百分比（`60%` → `百分之六十`）等阿拉伯数字转为中文数字，防止数字人识别错读或吞字。
* 单模型需指定精确文件名时可加 `--out-file "自定义文件名.mp4"`（相对文件名仍保存在 `--out-dir` 下）。

### 4. 真人录音驱动（跳过 TTS）

```powershell
python "C:\Users\爱喝哇哈哈\.gemini\config\skills\元梦客\scripts\yizhi_cli.py" generate `
  --models 12559 `
  --audio "D:\audio\口播.mp3" `
  --name "真人驱动测试" `
  --out-dir "E:\DYuchengMediaLibrary\input"
```

### 5. 绿幕数字人 `11545` 换背景图

```powershell
python "C:\Users\爱喝哇哈哈\.gemini\config\skills\元梦客\scripts\yizhi_cli.py" generate `
  --models 11545 `
  --voice 1280 `
  --bg "D:\images\background.png" `
  --name "绿幕口播" `
  --text-file "script.txt"
```

### 6. 同文案多形象批量去重（只合成/上传一次音频，复用给全部模型）

```powershell
python "C:\Users\爱喝哇哈哈\.gemini\config\skills\元梦客\scripts\yizhi_cli.py" generate `
  --models 12559,13543,15259 `
  --voice 1280 `
  --name "矩阵批量" `
  --text-file "script.txt"
```

## 执行与异常处理规则

1. **禁止擅自换模型重试**：若接口返回错误或任务状态为 `FAIL`，直接输出 `resultMsg` / `failRemark` 并停止，告知用户原因。
2. **禁止使用不可用 ID**：9 个 `审核未过` / `训练失败` 模型已记录在 [assets.md](./references/assets.md)，调用前避免使用。
3. **成片交付**：完成后向用户汇报保存路径、每个任务的 `worksId`、成片时长（秒）以及最新剩余额度。
4. **安全底线**：这组密钥对应线上生产系统内置账号（共用额度），绝不在回复中回显完整 `YIZHI_APP_KEY`，也不要将其写入项目代码或公共仓库。
5. **接口避坑**：脚本已自动处理秒级时间戳 MD5 签名、`/compose` 返回字符串二次 `json.loads`、先 `/uploadAudio` 换 `audioId` 再调 `/composeWithAudio` 以及 Windows 文件名非法字符清理。
