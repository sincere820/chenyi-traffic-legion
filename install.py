#!/usr/bin/env python3
"""Install all skills in chenyi-traffic-legion into Antigravity (~/.agents/skills) and Codex (~/.codex/skills)."""
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
SRC_SKILLS = REPO_ROOT / "skills"
TARGETS = [
    Path.home() / ".agents" / "skills",
    Path.home() / ".codex" / "skills",
]
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".git", ".venv", "*.env", "feishu.json", "antigravity_bridge.json")


def main():
    if not SRC_SKILLS.is_dir():
        raise SystemExit(f"Missing skills dir: {SRC_SKILLS}")
    skill_dirs = [p for p in sorted(SRC_SKILLS.iterdir()) if p.is_dir()]
    for target in TARGETS:
        target.mkdir(parents=True, exist_ok=True)
        for sk in skill_dirs:
            dst = target / sk.name
            shutil.copytree(sk, dst, ignore=IGNORE, dirs_exist_ok=True)
        print(f"[OK] Installed {len(skill_dirs)} skills -> {target}")

    cfg_dir = Path.home() / ".chenyi"
    cfg_dir.mkdir(parents=True, exist_ok=True)

    cfg_path = cfg_dir / "config.json"
    if not cfg_path.exists():
        shutil.copy2(REPO_ROOT / "config.example.json", cfg_path)
        print(f"[OK] Created default config (obsidian_archive=false) -> {cfg_path}")
    else:
        print(f"[SKIP] Existing config preserved -> {cfg_path}")

    feishu_tpl = SRC_SKILLS / "feishu-intel-bot" / "config.example.json"
    feishu_dst = cfg_dir / "feishu.example.json"
    if feishu_tpl.exists():
        shutil.copy2(feishu_tpl, feishu_dst)
        print(f"[OK] Updated Feishu template (default off) -> {feishu_dst}")

    print("\nDone! Next steps:")
    print("1. Ensure FFmpeg & Python 3.10+ (pillow, numpy, opencv-python, faster-whisper, lark-oapi) are installed.")
    print("2. Connect your local media library drive (default: E:\\DYuchengMediaLibrary).")
    print("3. Optional: set \"obsidian_archive\": true in ~/.chenyi/config.json to enable Obsidian archiving.")
    print("4. Optional: copy ~/.chenyi/feishu.example.json -> feishu.json and follow skills/feishu-intel-bot/SKILL.md.")


if __name__ == "__main__":
    main()
