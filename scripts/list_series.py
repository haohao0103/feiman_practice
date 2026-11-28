#!/usr/bin/env python3
"""列出 B 站合集的全部分集（CLI 封装，真实实现见 webapp/core/series.py）。

用法：python3 scripts/list_series.py <URL或BVID>
"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from webapp.core.series import expand_series      # noqa: E402


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    t0 = time.time()
    info = expand_series(sys.argv[1])
    print(f"合集：《{info['title']}》  UP：{info['owner']}  共 {info['total']} 集"
          f"（{time.time()-t0:.1f}s）")
    if info.get("intro"):
        print(f"简介：{info['intro'][:100]}")
    total_min = sum(e["duration"] for e in info["episodes"]) / 60
    print(f"总时长：{total_min:.1f} 分钟")
    print()
    for e in info["episodes"]:
        print(f"  {e['index']:2d}. [{e['section']}] {e['title']}  "
              f"({e['duration']}秒)  {e['bvid']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
