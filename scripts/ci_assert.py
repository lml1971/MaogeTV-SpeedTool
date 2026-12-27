#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ci_assert.py —— tv.txt / tv.m3u 断言（供 GitHub Actions 调用）。

用法：
    python scripts/ci_assert.py [tv.txt]

退出码：
    0 = 通过（或仅有警告）
    1 = 存在阻断级违规

本版断言（严格归组模式 —— 无效兜底组和无法识别条目不得进入产物）：
    1. 名称唯一形态（阻断）：所有组内都不允许残留 canonical 别名写法。
    2. 分组有效（阻断）：组名不能为空，也不能把「未分组」等占位名写进产物。
    3. URL 唯一（阻断）：tv.txt 全文件不允许重复地址。
    4. 严格测速与顺序（阻断）：所有网络源都必须有合格的首包与速率实测。
    5. 双格式一致性（阻断）：tv.m3u 与 tv.txt 的组名 / 条目 / 顺序完全一致。
    6. 环境警告（非阻断）：产物为空时提示上游可能全挂；CI_STRICT=1 可升级为阻断。
"""
import os
import re
import sys

from collections import OrderedDict

import settings
from canonical import canonical_name
from grouping_common import is_genre_line, clean_group_name
from output import GROUP_ORDER, channel_sort_key
from speed_test_lite import cached_results
from probe_resolution import cached_heights
from rank_lite import rank_key

DEFAULT = "tv.txt"
STRICT = os.environ.get("CI_STRICT", "0").lower() in ("1", "true", "yes")


def warn(msg: str):
    _WARN_MSGS.append(msg)


_WARN_MSGS = []


def _load_txt(path: str):
    """返回 (OrderedDict[group] -> [name...], [(group, name, url)...] 顺序条目)。"""
    if not os.path.exists(path):
        print(f"[FATAL] 未找到 {path}", file=sys.stderr)
        sys.exit(2)
    groups = OrderedDict()
    entries = []
    cur = None
    with open(path, encoding="utf-8", errors="ignore") as f:
        lines = f.read().splitlines()
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if is_genre_line(line):
            cur = clean_group_name(line)
            groups.setdefault(cur, [])
            continue
        if "," not in line:
            continue
        nm, url = (x.strip() for x in line.split(",", 1))
        if cur:
            groups[cur].append(nm)
            entries.append((cur, nm, url))
    return groups, entries


def _load_m3u(path: str):
    """解析 m3u 为 [(group, name, url)...]（与 write_m3u 的写出格式对应）。"""
    entries = []
    cur_group, pending = "", None
    with open(path, encoding="utf-8", errors="ignore") as f:
        lines = f.read().splitlines()
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#EXTINF"):
            m = re.search(r"""group-title\s*=\s*["']([^"']*)["']""", line, re.I)
            cur_group = m.group(1) if m else ""
            pending = line.partition(",")[2].strip()
        elif line.startswith("#"):
            continue
        elif pending is not None:
            entries.append((cur_group, pending, line))
            pending = None
    return entries


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT
    groups, entries = _load_txt(path)
    failures = []

    # 1. 名称唯一形态（阻断级）：产物里不允许残留任何别名写法
    alias_left = []
    for g, names in groups.items():
        for nm in names:
            if canonical_name(nm, g) != nm:
                alias_left.append(f"{g}: {nm} -> {canonical_name(nm, g)}")
    if alias_left:
        shown = alias_left[:20]
        failures.append("[名称规范] 仍存在未归一的别名写法"
                        f"（共 {len(alias_left)} 处，示例：{'；'.join(shown)}）")

    # 1a. 组内频道顺序（阻断级）：CCTV 按编号，其余按名称。
    bad_channel_order = []
    for g, names in groups.items():
        keys = [channel_sort_key(nm) for nm in names]
        if keys != sorted(keys):
            bad_channel_order.append(g)
    if bad_channel_order:
        failures.append(f"[排序] 组内频道未按名称规则排序："
                        f"{'、'.join(bad_channel_order[:10])}")

    # 1b. 组间顺序（阻断级）：标准组按 GROUP_ORDER，自定义组排在最后。
    actual_order = list(groups)
    expected_order = [g for g in GROUP_ORDER if g in groups]
    expected_order += [g for g in actual_order if g not in expected_order]
    if actual_order != expected_order:
        i = next((i for i, (a, b) in enumerate(zip(actual_order, expected_order))
                  if a != b), 0)
        failures.append(f"[排序] 分组顺序错误：第 {i + 1} 组为「{actual_order[i]}」，"
                        f"应为「{expected_order[i]}」")

    # 2. 分组有效（阻断级）：上游自定义组合法，但空组名、「未分组」等
    #    占位名必须已在归类时被剔除或归入标准组。
    placeholder = {"", "未分组", "未分类", "其他", "其它", "其他频道", "其它频道"}
    invalid_groups = [g for g in groups if not g.strip() or g in placeholder]
    if invalid_groups:
        failures.append(f"[分组] 存在空组名或占位分组：{'、'.join(invalid_groups[:20])}")

    # 3. URL 唯一（阻断级）：一个地址只能出现一次
    seen_urls = set()
    duplicate_urls = []
    for _, _, url in entries:
        if url in seen_urls and url not in duplicate_urls:
            duplicate_urls.append(url)
        seen_urls.add(url)
    if duplicate_urls:
        failures.append(f"[去重] 重复 URL {len(duplicate_urls)} 个，示例：{duplicate_urls[:5]}")

    # 4. 严格测速 + 同频道顺序（阻断级）：所有源必须真实成功且达到速率下限
    speed_results = cached_results([(nm, url) for _, nm, url in entries])
    heights = cached_heights([url for _, _, url in entries])
    try:
        lag_max = float(settings.get("LAG_MAX_SEC", "0") or 0)
    except (ValueError, TypeError):
        lag_max = 0.0
    try:
        min_kbps = float(settings.get("SPEED_MIN_KBPS", "0") or 0)
    except (ValueError, TypeError):
        min_kbps = 0.0
    if lag_max > 0:
        not_passed = []
        for g, nm, url in entries:
            result = speed_results.get(url)
            try:
                rt = float(result["response_time"]) if result else None
            except (KeyError, TypeError, ValueError):
                rt = None
            kbps = result.get("kbps") if result else None
            slow_rate = False
            if min_kbps > 0 and kbps is not None:
                try:
                    slow_rate = float(kbps) < min_kbps
                except (TypeError, ValueError):
                    slow_rate = False
            if (not result or not result.get("ok") or rt is None
                    or rt > lag_max or slow_rate):
                not_passed.append(f"{g}/{nm}")
        if not_passed:
            failures.append(f"[严格测速] 存在失败、过慢、速率不足或无有效实测的网络源 "
                            f"{len(not_passed)} 条："
                            f"{'、'.join(not_passed[:10])}")

    by_channel = OrderedDict()
    for g, nm, url in entries:
        by_channel.setdefault((g, nm), []).append(url)
    bad_speed_order = []
    for (g, nm), urls in by_channel.items():
        keys = [rank_key(url, speed_results, heights) for url in urls]
        if keys != sorted(keys):
            bad_speed_order.append(f"{g}/{nm}")
    if bad_speed_order:
        failures.append(f"[排序] 同频道线路未按「清晰度→速度」排序："
                        f"{'、'.join(bad_speed_order[:10])}")

    # 5. 双格式一致性（阻断级）：tv.m3u 必须与 tv.txt 完全对应
    m3u_path = path[:-len(".txt")] + ".m3u" if path.endswith(".txt") else path + ".m3u"
    if not os.path.exists(m3u_path):
        failures.append(f"[双格式] 缺少 {m3u_path}（normalize_tv.py 应同步产出）")
    else:
        m3u_entries = _load_m3u(m3u_path)
        if m3u_entries != entries:
            diff_at = next((i for i, (a, b) in enumerate(zip(entries, m3u_entries)) if a != b), None)
            failures.append(
                f"[双格式] {m3u_path} 与 {path} 不一致"
                f"（txt {len(entries)} 条 / m3u {len(m3u_entries)} 条"
                f"{f'，首个差异在第 {diff_at + 1} 条' if diff_at is not None else ''}）")

    # 6. 环境警告（非阻断级）
    total = sum(len(v) for v in groups.values())
    if total == 0:
        msg = "[环境] 产物没有任何频道（上游源可能全部不可用）"
        (failures if STRICT else _WARN_MSGS).append(msg)

    print("=" * 60)
    if failures:
        print(f"CI ASSERT FAILED ({len(failures)} 项阻断)")
        print("=" * 60)
        for f in failures:
            print("  - " + f)
        for w in _WARN_MSGS:
            print(f"  ! {w} (warn)")
        sys.exit(1)

    print("CI ASSERT PASSED")
    print("=" * 60)
    print(f"  分组数        : {len(groups)}")
    print(f"  总条目        : {total}")
    print("  双格式        : tv.txt 与 tv.m3u 完全一致")
    print("  名称规范      : 无别名残留（CCTV / CGTN / CETV / CHC 均为唯一形态）")
    for w in _WARN_MSGS:
        print(f"  ! {w} (warn, 非阻断；CI_STRICT=1 可升级为阻断)")
    print("=" * 60)
    sys.exit(0)


if __name__ == "__main__":
    main()
