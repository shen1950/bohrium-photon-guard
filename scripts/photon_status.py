#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""查看玻尔·科学空间（Bohrium / SciX）光子余额、套餐、会员到期日与逐笔礼包。

只读本机登录态，不改任何玻尔数据，不打印 token。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _bohrium_common as bh  # noqa: E402


def build_status(base_url: str, jar: dict[str, str], now: datetime | None = None) -> dict:
    quota = bh.get_quota_info(base_url, jar)
    if not quota:
        raise bh.BohriumError("玻尔额度接口没有返回数据，请稍后再试。", bh.EXIT_NETWORK)
    member = bh.get_membership_info(base_url, jar)
    warnings: list[str] = []
    try:
        bh.get_account_info(base_url, jar)
    except bh.BohriumError as e:
        warnings.append(f"账号信息读取失败：{e}")

    plan_left = bh.to_number(quota.get("quotaAvailable")) or 0.0
    plan_total = bh.to_number(quota.get("quotaTotal")) or 0.0
    extra_left = bh.to_number(quota.get("extraTotal")) or 0.0
    total = bh.to_number(quota.get("total"))
    if total is None:
        total = plan_left + extra_left

    items, _pages = bh.fetch_integral_items(base_url, jar)
    gifts = []
    for it in items:
        if bh.classify_item(it) != "grant":
            continue
        amount = bh.item_amount(it)
        if amount is None or amount <= 0:
            continue
        gifts.append({
            "amount": amount,
            "expires_on": bh.item_expire(it),
            "granted_at": bh.item_time(it),
            "remark": bh.item_remark(it),
        })
    gifts.sort(key=lambda g: (g["expires_on"] or "9999-99-99", g["granted_at"] or "9999"))

    ref = now or datetime.now(timezone.utc)
    cutoff = (ref + timedelta(days=30)).strftime("%Y-%m-%d")
    today = ref.strftime("%Y-%m-%d")
    expiring = [
        g for g in gifts
        if g["expires_on"] and today <= g["expires_on"] <= cutoff
    ]

    return {
        "total_remaining": total,
        "plan_remaining": plan_left,
        "plan_total": plan_total,
        "extra_remaining": extra_left,
        "membership_expire_date": bh.expire_day(member.get("expireDate")),
        "membership_level": str(member.get("level") or ""),
        "gifts": gifts,
        "gifts_expiring_within_30d": expiring,
        "fetched_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "warnings": warnings,
    }


def render_text(st: dict) -> str:
    lines = ["玻尔·科学空间 光子状态", ""]
    lines.append(f"- 总剩余光子：{bh.fmt_num(st['total_remaining'])}")
    lines.append(
        f"- 本月套餐：剩 {bh.fmt_num(st['plan_remaining'])} / 总量 {bh.fmt_num(st['plan_total'])}"
    )
    lines.append(f"- 额外光子（剩余）：{bh.fmt_num(st['extra_remaining'])}")
    exp = st["membership_expire_date"] or "未知"
    level = f"（{st['membership_level']}）" if st["membership_level"] else ""
    lines.append(f"- 会员到期日：{exp}{level}")
    if st["gifts_expiring_within_30d"]:
        lines.append("")
        lines.append("30 天内到期的礼包：")
        for g in st["gifts_expiring_within_30d"]:
            lines.append(
                f"- {g['expires_on']} 到期：{bh.fmt_num(g['amount'])} 光子（{g['remark']}）"
            )
    lines.append("")
    if st["gifts"]:
        lines.append("逐笔礼包（按到期日排序，到期日厂商只给到日）：")
        lines.append("")
        lines.append("| 到期日 | 数量（光子） | 到账时间 | 备注 |")
        lines.append("|---|---:|---|---|")
        for g in st["gifts"]:
            lines.append(
                f"| {g['expires_on'] or '未给'} | {bh.fmt_num(g['amount'])} | "
                f"{g['granted_at'] or '未知'} | {g['remark']} |"
            )
    else:
        lines.append("没有读到逐笔礼包发放记录。")
    for w in st.get("warnings") or []:
        lines.append("")
        lines.append(f"提示：{w}")
    lines.append("")
    lines.append(f"查询时间：{st['fetched_at']}（只读查询，未改动任何数据）")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="查看玻尔·科学空间光子余额与到期日（只读）")
    parser.add_argument("--cookies", help="登录态 .cookies 文件路径（默认读本机玻尔客户端）")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出")
    parser.add_argument("--base-url", default=bh.DEFAULT_BASE_URL, help="接口根地址（测试用）")
    args = parser.parse_args(argv)
    bh.ensure_utf8_stdio()
    try:
        path = bh.resolve_cookie_path(args.cookies)
        jar = bh.read_cookie_jar(path)
        status = build_status(args.base_url, jar)
    except bh.BohriumError as e:
        bh.die(e)
    if args.json:
        print(json.dumps(status, ensure_ascii=False, indent=2))
    else:
        print(render_text(status))
    return bh.EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
