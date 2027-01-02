"""Normalize Chinese TTS scripts: convert Arabic numerals into natural spoken Chinese numerals.

Examples:
  - 2027年 -> 二零二七年
  - 1929年 -> 一九二九年
  - 75万亿 -> 七十五万亿
  - 1000岁 -> 一千岁
  - 3.5% -> 百分之三点五
  - 9样东西 -> 九样东西
  - 12月23日 -> 十二月二十三日
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

DIGITS = "零一二三四五六七八九"
UNITS = ["", "十", "百", "千"]
BIG_UNITS = ["", "万", "亿", "兆"]


def int_to_chinese(n: int) -> str:
    if n == 0:
        return "零"
    if n < 0:
        return "负" + int_to_chinese(-n)
    parts: list[str] = []
    big_idx = 0
    need_zero = False
    while n > 0:
        chunk = n % 10000
        if chunk == 0:
            if parts:
                need_zero = True
        else:
            chunk_str = _four_digits(chunk)
            if need_zero:
                parts.append("零")
                need_zero = False
            parts.append(chunk_str + BIG_UNITS[big_idx])
        n //= 10000
        big_idx += 1
    res = "".join(reversed(parts))
    # Natural spoken Chinese: 10..19 -> 十..十九 (when at start)
    if res.startswith("一十"):
        res = res[1:]
    return res


def _four_digits(num: int) -> str:
    s = ""
    zero_pending = False
    for idx in range(3, -1, -1):
        d = (num // (10**idx)) % 10
        if d == 0:
            if s:
                zero_pending = True
        else:
            if zero_pending:
                s += "零"
                zero_pending = False
            s += DIGITS[d] + UNITS[idx]
    return s


def digits_to_spoken(s: str) -> str:
    return "".join(DIGITS[int(ch)] for ch in s)


def decimal_to_chinese(num_str: str) -> str:
    if "." in num_str:
        whole, frac = num_str.split(".", 1)
        return f"{int_to_chinese(int(whole))}点{digits_to_spoken(frac)}"
    return int_to_chinese(int(num_str))


def normalize_tts_text(text: str) -> str:
    # 1. Years: 1900-2099 followed by 年 -> digit-by-digit (2027年 -> 二零二七年)
    text = re.sub(
        r"(?<!\d)(1\d{3}|20\d{2})年",
        lambda m: digits_to_spoken(m.group(1)) + "年",
        text,
    )
    # 2. Percentages: 3.5% or 50% -> 百分之三点五 / 百分之五十
    text = re.sub(
        r"(\d+(?:\.\d+)?)%",
        lambda m: "百分之" + decimal_to_chinese(m.group(1)),
        text,
    )
    # 3. Decimals & integers: 75.5 -> 七十五点五, 1000 -> 一千, 9 -> 九
    text = re.sub(
        r"\d+(?:\.\d+)?",
        lambda m: decimal_to_chinese(m.group(0)),
        text,
    )
    return text


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--text", help="Input script text")
    ap.add_argument("--in-file", type=Path, help="Input UTF-8 text file")
    ap.add_argument("--out-file", type=Path, help="Optional output UTF-8 file")
    args = ap.parse_args()

    if args.in_file:
        raw = args.in_file.read_text(encoding="utf-8")
    elif args.text is not None:
        raw = args.text
    else:
        raw = sys.stdin.read()

    out = normalize_tts_text(raw)
    if args.out_file:
        args.out_file.write_text(out, encoding="utf-8")
    else:
        print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
