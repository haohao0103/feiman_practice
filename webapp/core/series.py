#!/usr/bin/env python3
"""B 站合集展开：任一集 URL/BVID → 整个系列的分集清单（webapp 正式实现）。

★ 为什么不用 yt-dlp：
  - `https://space.bilibili.com/<mid>/video`（空间列表）→ **被风控挡**（352/412）
  - `https://www.bilibili.com/medialist/detail/ml<id>`（合集页）→ **静默失败**（无输出）
  - 但 `x/web-interface/view?bvid=xxx` 返回的 `ugc_season` 里就带着
    **整个合集的分集清单 + 每集时长**（pages[0].duration）→ 一次请求全拿到。

用法：python3 scripts/list_series.py <URL或BVID>
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120 Safari/537.36")
VIEW_API = "https://api.bilibili.com/x/web-interface/view?bvid={}"


def parse_bvid(text):
    """从各种输入里抽出 BVID。"""
    if not text:
        return None
    t = str(text).strip()
    m = re.search(r"(BV[0-9A-Za-z]{10})", t)
    if m:
        return m.group(1)
    m = re.search(r"av(\d+)", t)
    if m:
        return "av" + m.group(1)
    return None


def fetch_view(bvid, timeout=20, retries=3):
    """拉单个视频的 view JSON。★ 会**重试** —— B 站接口偶发返回残缺数据
    （实测某次 ugc_season 的 episodes 里 bvid 全空 → 选集过滤后为空 → 整批秒退）。
    """
    last = None
    for i in range(retries):
        req = urllib.request.Request(
            VIEW_API.format(bvid),
            headers={"User-Agent": UA, "Referer": "https://www.bilibili.com/"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = json.loads(r.read().decode("utf-8"))
            if data.get("code") != 0:
                raise RuntimeError(f"view API 返回 code={data.get('code')}: "
                                   f"{data.get('message')}")
            return data.get("data") or {}
        except Exception as e:
            last = e
            if i < retries - 1:
                time.sleep(2)
    raise RuntimeError(f"view API 连续 {retries} 次失败：{last}")


def expand_series(text, log=None):
    """展开合集。返回 {series_id, title, intro, owner, total, episodes:[...]}。

    episodes 每项：{bvid, title, duration, section, index}
    """
    bvid = parse_bvid(text)
    if not bvid:
        raise ValueError(f"认不出 BV 号：{text!r}")
    data = fetch_view(bvid)
    season = data.get("ugc_season")
    if not season:
        # 不属于任何合集 → 把这一个视频当成"单集系列"
        dur = 0
        pages = data.get("pages") or []
        if pages:
            dur = pages[0].get("duration") or 0
        owner = data.get("owner") or {}
        return {"series_id": None, "title": data.get("title", ""),
                "intro": "", "owner": owner.get("name", ""),
                "total": 1,
                "episodes": [{"bvid": bvid, "title": data.get("title", ""),
                              "duration": dur, "section": "", "index": 1}]}
    episodes = []
    idx = 0
    no_bvid = 0
    for sec in (season.get("sections") or []):
        sec_title = sec.get("title") or ""
        for ep in (sec.get("episodes") or []):
            idx += 1
            dur = 0
            pages = ep.get("pages") or []
            if pages:
                dur = pages[0].get("duration") or 0
            bv = ep.get("bvid") or ""
            if not bv:
                # 兜底：用 arc/aid 构造（接口偶发缺 bvid → 选集过滤会全空）
                no_bvid += 1
                aid = ep.get("aid") or ep.get("arc")
                bv = f"av{aid}" if aid else ""
            episodes.append({
                "bvid": bv,
                "title": ep.get("title") or "",
                "duration": dur,
                "section": sec_title,
                "index": idx,
            })
    if no_bvid and log:
        log(f"  ⚠ 有 {no_bvid} 集没返回 BV 号（已用 aid 兜底）")
    owner = data.get("owner") or {}
    out = {"series_id": season.get("id"),
           "title": season.get("title") or "",
           "intro": season.get("intro") or "",
           "owner": owner.get("name", ""),
           "total": len(episodes),
           "episodes": episodes}
    if log:
        log(f"  合集《{out['title']}》共 {out['total']} 集（{owner.get('name')}）")
    return out


