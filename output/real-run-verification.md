# 真实账号只读实跑验证

- 日期：2026-12-18
- 方式：只读调用本机玻尔客户端登录态，运行 `scripts/photon_status.py --json` 与 `scripts/photon_audit.py --out-dir <临时目录>`，仅校验字段与结构；不记录真实余额、日期、备注或账号信息，验证后临时输出已删除。
- 结果：**实跑成功、字段齐全**。

| 检查项 | 结果 |
|---|---|
| `photon_status.py --json` 退出码 0 | 通过 |
| 字段齐全：`total_remaining` / `plan_remaining` / `plan_total` / `extra_remaining` / `membership_expire_date` / `membership_level` / `gifts` / `gifts_expiring_within_30d` / `fetched_at` | 通过 |
| 逐笔礼包非空，且每笔含 `amount` / `expires_on` / `granted_at` / `remark` | 通过 |
| 到期日仅日期（10 字符或空），未补 `23:59` | 通过 |
| `photon_audit.py` 退出码 0，生成 `photon_audit.md` 与 `photon_audit.csv` | 通过 |
| Markdown 含「汇总」「逐笔流水」「官方当前剩余」与「推算式数字不能替代官方余额」 | 通过 |
| CSV 表头为「时间,类型,数量,到期日,备注」且至少有 1 条流水 | 通过 |

离线夹具测试（`tests/test_photon_guard.py`）10 项全部通过，见测试输出。
