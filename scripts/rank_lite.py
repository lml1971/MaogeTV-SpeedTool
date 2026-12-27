#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""rank_lite.py —— 同频道多线路的统一排序键。

★ 为什么改：
    工作流只让通过严格筛选的结果进入产物。排序使用两个稳定维度：

        (1) 清晰度      SORT_HEIGHT=1 时，实测帧高高的在前（没测到的按 0 处理）
        (2) 首包耗时    SORT_SPEED=1 时参与；测速成功的按耗时升序，未测居中，判死沉底

    两个维度都关闭时，键完全相同 → 稳定排序 → 原样保留上游文件里的顺序，
    不再因为一次测速把好源挤走。

★ 一致性：normalize_tv.py 与 ci_assert.py 用同一个函数、读同一份缓存复算，
    所以 CI 的比较断言不会因为排序规则变化而误报。
"""
import settings  # noqa: F401  确保 settings.txt 已写进 os.environ

SORT_HEIGHT = settings.flag("SORT_HEIGHT", False)
SORT_SPEED = settings.flag("SORT_SPEED", False)


def rank_key(url: str, speed_results=None, heights=None) -> tuple:
    """同频道排序键：清晰度 → 首包耗时（越小越靠前）。"""
    height_rank = 0
    if SORT_HEIGHT:
        height_rank = -int((heights or {}).get(url) or 0)

    if SORT_SPEED:
        info = (speed_results or {}).get(url)
        if info is None:
            speed_tier, rt = 1, 0.0          # 未测：居中
        elif info.get("ok") and info.get("response_time") is not None:
            speed_tier, rt = 0, float(info["response_time"])
        else:
            speed_tier, rt = 2, 0.0          # 判死：沉底
    else:
        speed_tier, rt = 0, 0.0              # 关闭测速：不参与排序

    return (height_rank, speed_tier, rt)
