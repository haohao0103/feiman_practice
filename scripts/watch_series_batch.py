#!/usr/bin/env python3
"""合集跑批监控：一眼看清跑到哪了。

用法：python3 scripts/watch_series_batch.py [日志路径]
"""
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG = sys.argv[1] if len(sys.argv) > 1 else \
    os.path.join(ROOT, "work", "series_batch_runner.log")


def main():
    # ① 状态文件（最新一个）
    states = sorted(glob.glob(os.path.join(ROOT, "work", "projects",
                                           "series_to_script_*.json")),
                    key=os.path.getmtime)
    if states:
        d = json.load(open(states[-1], encoding="utf-8"))
        r = d.get("result") or {}
        print(f"任务：{d.get('id')}  状态：{d.get('status')}  "
              f"阶段：{d.get('stage_label')}")
        if r:
            print(f"进度：成功 {r.get('done')} / 失败 {r.get('failed')} / "
                  f"跳过 {r.get('skipped')}（共 {r.get('selected')} 集，"
                  f"合集共 {r.get('total_in_series')} 集）")
            if r.get("out_root"):
                print(f"产物：{r['out_root']}")
        # 已完成集
        if r.get("episodes"):
            print(f"\n已生成：")
            for e in r["episodes"][-8:]:
                print(f"  ✓ {e.get('title','')[:44]}")
        if r.get("failed_items"):
            print(f"\n失败：")
            for f_ in r["failed_items"][-8:]:
                print(f"  ✗ {f_.get('title','')[:40]} —— "
                      f"{(f_.get('error') or '')[:80]}")
    else:
        print("还没找到状态文件")

    # ② 日志尾部
    if os.path.exists(LOG):
        print(f"\n--- 日志尾部（{LOG}）---")
        with open(LOG, encoding="utf-8", errors="replace") as f:
            lines = f.read().split("\n")
        for ln in lines[-12:]:
            print("  " + ln[:150])
    else:
        print(f"（日志不存在：{LOG}）")

    # ③ 产物目录计数
    out_root = os.path.join(ROOT, "outputs", "合集_6046116")
    if os.path.isdir(out_root):
        dirs = [d for d in os.listdir(out_root)
                if os.path.isdir(os.path.join(out_root, d))]
        print(f"\n产物目录已有 {len(dirs)} 集：{out_root}")


if __name__ == "__main__":
    main()
