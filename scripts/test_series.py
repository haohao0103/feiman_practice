#!/usr/bin/env python3
"""合集展开的测试（含"不静默失败"这条红线）。

★ 背景：B 站的空间列表（space.bilibili.com/<mid>/video）被风控挡（352/412），
  合集页（medialist）yt-dlp 静默失败 —— 所以走 view API 的 ugc_season 字段。
  这条路必须稳：**认不出 BV 号 / 接口报错 / 不属于合集** 三种情况都要有明确行为，
  不能静默返回空（那是"看起来跑过了"）。

用法：python3 scripts/test_series.py [URL]
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from webapp.core import series as series_mod      # noqa: E402

FAILS = []


def check(name, cond, extra=""):
    print(f"  {'✓' if cond else '✗'} {name}" + (f"  {extra}" if extra else ""))
    if not cond:
        FAILS.append(name)


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else \
        "https://www.bilibili.com/video/BV1rXXfBiECa/"

    print("① parse_bvid：各种输入都能认出 BV 号")
    cases = [
        ("https://www.bilibili.com/video/BV1rXXfBiECa/", "BV1rXXfBiECa"),
        ("https://www.bilibili.com/video/BV1rXXfBiECa/?spm_id_from=333.1387"
         ".homepage.video_card.click&vd_source=ddf60bb7c416a7f09658422c20d3cda3",
         "BV1rXXfBiECa"),
        ("BV1rXXfBiECa", "BV1rXXfBiECa"),
        ("av123456", "av123456"),
    ]
    for raw, want in cases:
        got = series_mod.parse_bvid(raw)
        check(f"  {raw[:46]}", got == want, f"→ {got}")

    print("② 认不出 BV 号 → 必须报错（不能静默）")
    try:
        series_mod.expand_series("这不是一个链接")
        check("  无效输入报错", False, "→ 竟然没报错")
    except ValueError:
        check("  无效输入报错", True)
    except Exception as e:
        check("  无效输入报错", False, f"→ 抛的是 {type(e).__name__}（应为 ValueError）")

    print("③ 展开真实合集")
    info = series_mod.expand_series(url)
    check("  有合集标题", bool(info.get("title")), f"→ {info.get('title')}")
    check("  有分集列表", len(info["episodes"]) > 0, f"→ {len(info['episodes'])} 集")
    check("  每集都有 bvid", all(e["bvid"].startswith("BV") for e in info["episodes"]))
    check("  每集都有标题", all(e["title"] for e in info["episodes"]))
    check("  每集都有时长", all(isinstance(e["duration"], int) and e["duration"] > 0
                              for e in info["episodes"]))
    check("  序号连续", [e["index"] for e in info["episodes"]] ==
          list(range(1, len(info["episodes"]) + 1)))
    total_min = sum(e["duration"] for e in info["episodes"]) / 60
    print(f"     合集《{info['title']}》{info['total']} 集 / {total_min:.0f} 分钟")

    print("④ 单集（不属于合集）也要能处理")
    try:
        one = series_mod.expand_series("BV1TBtFzvEMD")   # 合集外的某个 BV（可能仍在合集里）
        check("  返回结构完整", bool(one.get("episodes")),
              f"→ {len(one.get('episodes') or [])} 集")
    except Exception as e:
        check("  返回结构完整", False, f"→ {type(e).__name__}: {e}")

    print()
    print("PASS: 合集展开行为正确" if not FAILS else f"FAIL: {FAILS}")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
