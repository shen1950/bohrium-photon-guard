#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""拉取玻尔·科学空间全量光子流水，按事件语义分类并输出 Markdown + CSV。

只读本机登录态，不改任何玻尔数据，不打印 token。
推算式数字不能替代官方余额。
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _bohrium_common as bh  # noqa: E402

TYPE_LABELS = {
    "grant": "发放",
    "charge": "扣费",
    "refund": "退还冲销",
    "other": "其他",
}
CSV_HEADER = ["时间", "类型", "数量", "到期日", "备注"]
NOTE = "推算式数字不能替代官方余额"


def build_audit(base_url: str, jar: dict[str, str]) -> dict:
    items, pages = bh.fetch_integral_items(base_url, jar)
    rows = []
    for it in items:
        kind = bh.classify_item(it)
        rows.append({
            "kind": kind,
            "type": TYPE_LABELS[kind],
            "time": bh.item_time(it),
            "amount": bh.item_amount(it) if bh.item_amount(it) is not None else 0.0,
            "expires_on": bh.item_expire(it),
            "remark": bh.item_remark(it),
        })
    # 逐笔按时间倒序展示（厂商接口通常已是倒序，这里显式排一次）
    rows.sort(key=lambda r: r["time"], reverse=True)

    grant_sum = sum(r["amount"] for r in rows if r["kind"] == "grant")
    charge_sum = sum(r["amount"] for r in rows if r["kind"] == "charge")
    refund_sum = sum(r["amount"] for r in rows if r["kind"] == "refund")
    other_sum = sum(r["amount"] for r in rows if r["kind"] == "other")
    counts = {k: sum(1 for r in rows if r["kind"] == k) for k in TYPE_LABELS}

    official_remaining = None
    quota_error = ""
    try:
        quota = bh.get_quota_info(base_url, jar)
        official_remaining = bh.to_number(quota.get("total"))
    except bh.BohriumError as e:
        quota_error = str(e)

    return {
        "rows": rows,
        "pages": pages,
        "counts": counts,
        "grant_sum": grant_sum,
        "charge_sum": charge_sum,
        "refund_sum": refund_sum,
        "other_sum": other_sum,
        "estimated_remaining": grant_sum - charge_sum + refund_sum,
        "official_remaining": official_remaining,
        "quota_error": quota_error,
        "note": NOTE,
    }


def _md_cell(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def render_markdown(audit: dict) -> str:
    c = audit["counts"]
    lines = ["# 玻尔·科学空间 光子流水对账", ""]
    lines.append("## 汇总")
    lines.append("")
    lines.append("| 项目 | 数值 | 笔数 |")
    lines.append("|---|---:|---:|")
    lines.append(f"| 真实发放合计（不含退还冲销） | {bh.fmt_num(audit['grant_sum'])} | {c['grant']} |")
    lines.append(f"| 消耗合计（扣费） | {bh.fmt_num(audit['charge_sum'])} | {c['charge']} |")
    lines.append(f"| 退还冲销合计（任务中止退回，不计入发放） | {bh.fmt_num(audit['refund_sum'])} | {c['refund']} |")
    if c["other"]:
        lines.append(f"| 其他事件合计 | {bh.fmt_num(audit['other_sum'])} | {c['other']} |")
    lines.append(
        f"| 推算余额（发放 − 消耗 + 退还冲销） | {bh.fmt_num(audit['estimated_remaining'])} | — |"
    )
    official = (
        bh.fmt_num(audit["official_remaining"])
        if audit["official_remaining"] is not None
        else f"未读到（{audit['quota_error'] or '接口未返回'}）"
    )
    lines.append(f"| 官方当前剩余（quota/info total） | {official} | — |")
    lines.append("")
    lines.append(f"> 口径说明：{audit['note']}。事件类型以 eventType 为准（2=扣费，金额也是正数）；"
                 "备注含「退还/退回/返还/refund/return/revert」的记为退还冲销，不计入发放。")
    lines.append("")
    lines.append("## 逐笔流水")
    lines.append("")
    lines.append("| 时间 | 类型 | 数量 | 到期日 | 备注 |")
    lines.append("|---|---|---:|---|---|")
    for r in audit["rows"]:
        lines.append(
            f"| {_md_cell(r['time'] or '未知')} | {r['type']} | {bh.fmt_num(r['amount'])} | "
            f"{_md_cell(r['expires_on'] or '—')} | {_md_cell(r['remark'])} |"
        )
    if not audit["rows"]:
        lines.append("| — | — | — | — | 没有读到流水 |")
    lines.append("")
    return "\n".join(lines)


def write_csv(audit: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(CSV_HEADER)
        for r in audit["rows"]:
            writer.writerow([
                r["time"], r["type"], bh.fmt_num(r["amount"]), r["expires_on"], r["remark"],
            ])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="玻尔·科学空间光子流水对账（只读）")
    parser.add_argument("--cookies", help="登录态 .cookies 文件路径（默认读本机玻尔客户端）")
    parser.add_argument("--out-dir", default=".", help="Markdown 与 CSV 输出目录（默认当前目录）")
    parser.add_argument("--base-url", default=bh.DEFAULT_BASE_URL, help="接口根地址（测试用）")
    args = parser.parse_args(argv)
    bh.ensure_utf8_stdio()
    try:
        path = bh.resolve_cookie_path(args.cookies)
        jar = bh.read_cookie_jar(path)
        audit = build_audit(args.base_url, jar)
    except bh.BohriumError as e:
        bh.die(e)
    md = render_markdown(audit)
    out_dir = Path(args.out_dir)
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "photon_audit.md").write_text(md + "\n", encoding="utf-8")
        write_csv(audit, out_dir / "photon_audit.csv")
    except OSError as e:
        print(f"错误：写入输出文件失败：{e}", file=sys.stderr)
        return bh.EXIT_USAGE
    print(md)
    print(f"已写入：{out_dir / 'photon_audit.md'} 与 {out_dir / 'photon_audit.csv'}")
    return bh.EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
