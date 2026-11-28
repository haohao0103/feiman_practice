#!/usr/bin/env python3
"""合集批量生成课件 —— **独立后台进程**跑批（不经 Web 服务）。

★ 为什么不用 Web API 提交：6.2 小时的任务不能依赖服务进程存活
  （服务重启 = 线程死 = 整批中断）。这个脚本自己就是进程，自己管状态。

★ 断点续跑：已完成的集（产物目录存在）自动跳过 → 中断后重跑同一条命令即可继续。

用法：
  python3 scripts/run_series_batch.py --url <任一集URL> [--style zhangxuefeng]
                                     [--limit 0] [--interval 10]
日志：同时打到 stdout（便于 tail -f）与 --log 指定的文件
"""
import argparse
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from webapp.core import config as cfgmod      # noqa: E402
from webapp.core import jobs                   # noqa: E402
from webapp.core import styles                 # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True, help="合集里任意一集的地址")
    ap.add_argument("--style", default="zhangxuefeng")
    ap.add_argument("--intensity", type=int, default=3)
    ap.add_argument("--notes", default="")
    ap.add_argument("--limit", type=int, default=0, help="最多处理几集（0=不限）")
    ap.add_argument("--interval", type=int, default=10, help="每集之间的间隔秒（防风控）")
    ap.add_argument("--log", default="", help="日志文件（默认只打 stdout）")
    args = ap.parse_args()

    if args.style not in styles.PRESETS:
        print(f"未知风格：{args.style}（可选：{'/'.join(styles.PRESETS)}）")
        return 2

    cfg = cfgmod.load()
    params = {"url": args.url, "style": args.style,
              "intensity": args.intensity, "notes": args.notes,
              "bvids": [], "limit": args.limit}

    task = jobs.create_task(cfg, "series_to_script", params)
    tid = task["id"]
    print(f"[batch] 批量任务已建：{tid}")
    print(f"[batch] 日志文件：{args.log or '(仅 stdout)'}")
    sys.stdout.flush()

    last_note = ""
    last_stage = ""
    while True:
        st = jobs.get_task(cfg, tid)
        if not st:
            print("[batch] 任务状态丢失（异常）")
            return 1
        note = f"{st.get('stage_label') or ''} {round(st.get('progress') or 0, 3)}"
        if note != last_note:
            print(f"[batch] {time.strftime('%H:%M:%S')} {note}")
            sys.stdout.flush()
            last_note = note
        # 增量打印日志
        logs = st.get("logs") or []
        seen = batch._seen
        for ln in logs[seen:]:
            print(f"    {ln}")
        batch._seen = len(logs)
        sys.stdout.flush()
        if st.get("status") in ("done", "failed"):
            r = st.get("result") or {}
            print(f"[batch] 结束：{st.get('status')} | "
                  f"成功 {r.get('done')} / 失败 {r.get('failed')} / 跳过 {r.get('skipped')}")
            if st.get("error"):
                print(f"[batch] 错误：{st['error']}")
            print(f"[batch] 产物目录：{r.get('out_root')}")
            return 0 if st.get("status") == "done" else 1
        time.sleep(5)


class _Batch:
    _seen = 0


batch = _Batch()

if __name__ == "__main__":
    sys.exit(main())
