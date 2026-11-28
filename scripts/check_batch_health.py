#!/usr/bin/env python3
"""跑批健康检查：进程还在不在、工作正不正常。

★ 为什么不用 ps：这个沙箱里 `ps` 不可用（operation not permitted），
  而且**长驻进程会被回收** → ps 查不到 ≠ 进程死了。
  可靠信号是**可观测的活动**：
    ① 状态文件最后更新时间（跑批每 5 秒写一次）
    ② 日志最后一行的时间戳
    ③ 产物目录在增加（最硬的证据：产出在落盘）

判定：
  静默 < 5 分钟   → ✅ 健康（可能在等一次长 LLM 调用，正常）
  静默 5~15 分钟 → ⚠️ 偏慢（再等等；超过 15 分钟就按"疑似被杀"处理）
  静默 > 15 分钟 → ❌ 疑似已被回收（附恢复命令）

用法：python3 scripts/check_batch_health.py
"""
import glob
import json
import os
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG = os.path.join(ROOT, "work", "series_batch_runner.log")
OUT_ROOT = os.path.join(ROOT, "outputs", "合集_6046116")
RESUME_CMD = ("/Users/mac/.workbuddy/binaries/python/versions/3.14.3/bin/python3 -u "
              "scripts/run_series_batch.py --url "
              "https://www.bilibili.com/video/BV1rXXfBiECa/ "
              "--style zhangxuefeng --limit 0 --interval 10 "
              "--log /Users/mac/WorkBuddy/fei_man_price/work/series_batch_6046116.log")


def age_minutes(path):
    if not os.path.exists(path):
        return None
    return (time.time() - os.path.getmtime(path)) / 60


def latest_state():
    fs = sorted(glob.glob(os.path.join(ROOT, "work", "projects",
                                       "series_to_script_*.json")),
                key=os.path.getmtime)
    return fs[-1] if fs else None


def main():
    print("=" * 62)
    print("跑批健康检查 · " + time.strftime("%Y-%m-%d %H:%M:%S"))
    print("=" * 62)

    # ① 状态
    st_path = latest_state()
    if not st_path:
        print("❌ 没有任何跑批状态文件 —— 还没启动过，或已被清理")
        print(f"   启动命令：\n   {RESUME_CMD}")
        return 1
    d = json.load(open(st_path, encoding="utf-8"))
    r = d.get("result") or {}
    status = d.get("status")
    print(f"任务：{d.get('id')}")
    print(f"状态：{status}  阶段：{d.get('stage_label')}  "
          f"进度：{round(d.get('progress') or 0, 3)}")
    if r:
        print(f"计数：成功 {r.get('done')} / 失败 {r.get('failed')} / "
              f"跳过 {r.get('skipped')}（共 {r.get('selected')} 集）")

    # ② 各信号的新鲜度
    a_state = age_minutes(st_path)
    a_log = age_minutes(LOG)
    print("\n信号新鲜度：")
    print(f"  状态文件   {a_state:.1f} 分钟前更新"
          if a_state is not None else "  状态文件   不存在")
    if a_log is not None:
        print(f"  日志文件   {a_log:.1f} 分钟前更新")
    else:
        print("  日志文件   不存在")

    # ③ 产物（最硬的证据）
    if os.path.isdir(OUT_ROOT):
        dirs = sorted(d for d in os.listdir(OUT_ROOT)
                      if os.path.isdir(os.path.join(OUT_ROOT, d)))
        done = [d for d in dirs
                if os.path.exists(os.path.join(OUT_ROOT, d, "讲课稿.md"))]
        print(f"  产物目录   {len(done)} 集已有讲课稿（共 {len(dirs)} 个目录）")
    else:
        dirs, done = [], []

    # ④ 判定
    if status in ("done", "failed"):
        print(f"\n✅ 任务已结束：{status}")
        if status == "done":
            print(f"   成功 {r.get('done')} / 失败 {r.get('failed')} / 跳过 {r.get('skipped')}")
        else:
            print(f"   错误：{str(d.get('error'))[:200]}")
        return 0 if status == "done" else 1

    silent = min(x for x in (a_state, a_log) if x is not None)
    print(f"\n判定（静默 {silent:.1f} 分钟）：")
    if silent < 5:
        print("  ✅ 健康 —— 进程在跑。ASR/成稿这类 LLM 调用可能要 1~3 分钟无输出，正常。")
    elif silent < 15:
        print("  ⚠️ 偏慢 —— 可能正在一次长调用（成稿 30 万字稿会跑 90~180 秒）。再等等。")
    else:
        print("  ❌ 疑似已被回收（沙箱会杀长驻进程）—— 断点续跑即可，已完成的集不会重跑：")
        print(f"     cd {ROOT}")
        print(f"     {RESUME_CMD}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
