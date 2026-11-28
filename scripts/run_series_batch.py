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
    ap.add_argument("--max-src-min", type=int, default=0,
                    help="每批源时长上限（分钟）。★ 推荐用这个而不是 --count："
                         "处理耗时 ≈ 源时长×0.7，源时长 35 分钟 ≈ 处理 25 分钟，"
                         "留足沙箱 41 分钟上限的余量。")
    ap.add_argument("--count", type=int, default=0,
                    help="本次最多处理几个**未完成**的集（0=不限）。"
                         "★ 沙箱会回收后台进程（实测约 40 分钟），所以分批跑："
                         "每批跑几个就退出，再起下一批，已完成的会自动跳过。")
    ap.add_argument("--interval", type=int, default=10, help="每集之间的间隔秒（防风控）")
    ap.add_argument("--log", default="", help="日志文件（默认只打 stdout）")
    args = ap.parse_args()

    if args.style not in styles.PRESETS:
        print(f"未知风格：{args.style}（可选：{'/'.join(styles.PRESETS)}）")
        return 2

    cfg = cfgmod.load()
    # 先展开合集 → 算出"还没产物的集" → 本次只取前 --count 个（其余留给下一批）
    bvids = []
    if args.max_src_min > 0:
        # ★ 按**源时长预算**贪心选集（从最长的未完成集开始）——
        #   实测处理耗时 ≈ 源时长 × 0.6~0.77，而沙箱约 41 分钟会 SIGTERM。
        #   按集数分批不可靠（源时长差 3 倍：13 分钟 vs 41 分钟）。
        from webapp.core import series as series_mod
        info = series_mod.expand_series(args.url)
        out_root = os.path.join(cfg["outputs_dir"],
                                f"合集_{info.get('series_id') or 'x'}")
        todo = [e for e in info["episodes"]
                if not os.path.exists(os.path.join(
                    out_root, f"{e['index']:02d}_{e['bvid']}", "讲课稿.md"))]
        # ★ 按**合集原顺序** + 源时长预算取集（不是按时长降序）：
        #   降序贪心会让最长集把预算吃满 → 每批只剩 1 集（实测最差策略）。
        #   原顺序则能自然把连续的短集凑成一批。
        picked, total_min = [], 0
        for e in todo:
            m = e["duration"] / 60
            if picked and total_min + m > args.max_src_min:
                break             # 顺序遍历 → 遇到放不下的就停（不跳着选）
            picked.append(e)
            total_min += m
        print(f"[batch] 未完成 {len(todo)} 集，本次取 {len(picked)} 集"
              f"（源时长合计 {total_min:.0f} 分钟，预算 {args.max_src_min}）")
        if not picked:
            print("[batch] 没有待处理的集")
            return 0
        bvids = [e["bvid"] for e in picked]
    elif args.count > 0:
        from webapp.core import series as series_mod
        info = series_mod.expand_series(args.url)
        out_root = os.path.join(cfg["outputs_dir"],
                                f"合集_{info.get('series_id') or 'x'}")
        todo = [e for e in info["episodes"]
                if not os.path.exists(os.path.join(
                    out_root, f"{e['index']:02d}_{e['bvid']}", "讲课稿.md"))]
        print(f"[batch] 共 {info['total']} 集，未完成 {len(todo)} 集；"
              f"本次取前 {min(args.count, len(todo))} 集")
        bvids = [e["bvid"] for e in todo[:args.count]]
        if not bvids:
            print("[batch] 没有待处理的集，全部已完成")
            return 0
    params = {"url": args.url, "style": args.style,
              "intensity": args.intensity, "notes": args.notes,
              "bvids": bvids, "limit": args.limit}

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
