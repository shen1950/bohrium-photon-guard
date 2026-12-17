# -*- coding: utf-8 -*-
"""离线夹具测试：本地假 HTTP 服务提供固定返回值，验证分类、汇总与日期格式。"""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
sys.path.insert(0, str(SCRIPTS))

import _bohrium_common as bh  # noqa: E402

FAKE_SSO = "fake-sso-token-value"
FAKE_BRM = "fake-brm-token-value"


class FakeBohriumServer:
    def __init__(self) -> None:
        self.records: list[dict] = []
        self.deny = False
        self.account_ok = True
        self.pages = json.loads((FIXTURES / "integral_pages.json").read_text(encoding="utf-8"))
        self.quota = json.loads((FIXTURES / "quota_info.json").read_text(encoding="utf-8"))
        self.membership = json.loads((FIXTURES / "membership_info.json").read_text(encoding="utf-8"))
        self.account = json.loads((FIXTURES / "account_info.json").read_text(encoding="utf-8"))
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):  # noqa: D401
                return

            def _json(self, obj, status=200):
                raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def _guard(self):
                if outer.deny:
                    self._json({"code": 401, "message": "unauthorized"}, 401)
                    return False
                if self.headers.get("X-Bohrium-Platform") != "bohrium-account":
                    self._json({"code": 400, "message": "missing platform header"}, 400)
                    return False
                cookie = self.headers.get("Cookie") or ""
                if f"sso-brmToken={FAKE_SSO}" not in cookie:
                    self._json({"code": 401, "message": "missing sso token"}, 401)
                    return False
                return True

            def do_GET(self):
                outer.records.append({"method": "GET", "path": self.path,
                                      "platform": self.headers.get("X-Bohrium-Platform")})
                if not self._guard():
                    return
                if self.path == "/platform-gateway/v1/benefits/quota/info":
                    self._json(outer.quota)
                elif self.path == "/platform-gateway/v1/membership/info":
                    self._json(outer.membership)
                elif self.path == "/bohrapi/v1/account/info":
                    if outer.account_ok:
                        self._json(outer.account)
                    else:
                        self._json({"code": 500, "message": "fail"}, 500)
                else:
                    self._json({"code": 404, "message": "not found"}, 404)

            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(length) if length else b""
                if not self._guard():
                    return
                if self.path == "/bohrapi/v1/account/user/integral_page":
                    req = json.loads(body.decode("utf-8"))
                    outer.records.append({"method": "POST", "path": self.path, "body": req})
                    page = str(req.get("page") or 1)
                    payload = outer.pages.get(page) or {
                        "code": 0, "data": {"totalPage": 2, "items": []},
                    }
                    self._json(payload)
                else:
                    self._json({"code": 404, "message": "not found"}, 404)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.base_url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.httpd.shutdown()
        self.httpd.server_close()


def run_script(name: str, args: list[str], env_extra: dict | None = None,
               cwd: Path | None = None) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env.pop("BOHRIUM_COOKIES", None)
    env["PYTHONIOENCODING"] = "utf-8"
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, str(SCRIPTS / name)] + args,
        capture_output=True, text=True, encoding="utf-8", env=env, cwd=str(cwd or ROOT),
    )


class UnitRulesTest(unittest.TestCase):
    def test_classify_semantics(self):
        self.assertEqual(bh.classify_item({"eventType": 2, "changeNum": 12, "remark": "按量结算"}), "charge")
        self.assertEqual(bh.classify_item({"eventType": 1, "changeNum": 200, "remark": "学术搜索-退还"}), "refund")
        self.assertEqual(bh.classify_item({"eventType": 1, "changeNum": 7, "remark": "Refund task"}), "refund")
        self.assertEqual(bh.classify_item({"eventType": 1, "changeNum": 5, "remark": "Returned"}), "refund")
        self.assertEqual(bh.classify_item({"eventType": 1, "changeNum": 5, "remark": "revert"}), "refund")
        self.assertEqual(bh.classify_item({"eventType": 1, "changeNum": 100, "remark": "邀请送光子"}), "grant")
        self.assertEqual(bh.classify_item({"eventType": 0, "changeNum": 1, "remark": "x"}), "other")

    def test_expire_day_keeps_raw_date_only(self):
        self.assertEqual(bh.expire_day("2027-01-14"), "2027-01-14")
        self.assertEqual(bh.expire_day("2027-01-14T23:59:59+08:00"), "2027-01-14")
        self.assertEqual(bh.expire_day(""), "")
        self.assertEqual(bh.expire_day(None), "")
        self.assertNotIn("23:59", bh.expire_day("2027-01-14"))

    def test_fmt_num(self):
        self.assertEqual(bh.fmt_num(4000.0), "4000")
        self.assertEqual(bh.fmt_num(12.5), "12.5")
        self.assertEqual(bh.fmt_num(None), "未知")


class StatusScriptTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = FakeBohriumServer().__enter__()
        cls.cookies = FIXTURES / "cookies.json"

    @classmethod
    def tearDownClass(cls):
        cls.server.__exit__(None, None, None)

    def test_status_json_fields_and_gift_order(self):
        with tempfile.TemporaryDirectory() as td:
            proc = run_script(
                "photon_status.py",
                ["--json", "--cookies", str(self.cookies), "--base-url", self.server.base_url],
                cwd=Path(td),
            )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["total_remaining"], 12345)
        self.assertEqual(data["plan_remaining"], 3826)
        self.assertEqual(data["plan_total"], 4000)
        self.assertEqual(data["extra_remaining"], 8519)
        self.assertEqual(data["membership_expire_date"], "2027-01-15")
        self.assertEqual(data["membership_level"], "Plus")
        # 逐笔礼包：只含发放，退还冲销与扣费不进入
        remarks = [g["remark"] for g in data["gifts"]]
        self.assertNotIn("学术搜索-AI小导师-退还", remarks)
        self.assertNotIn("Refund for aborted task", remarks)
        self.assertNotIn("模型网关按量结算", remarks)
        self.assertEqual(len(data["gifts"]), 5)
        # 按到期日排序：空到期排最后
        self.assertEqual(
            [g["expires_on"] for g in data["gifts"]],
            ["2026-12-25", "2027-01-05", "2027-01-14", "2027-03-15", ""],
        )
        # 到期日只到日，不补时刻
        self.assertTrue(all("23:59" not in (g["expires_on"] or "") for g in data["gifts"]))
        self.assertEqual(data["gifts"][2]["expires_on"], "2027-01-14")
        self.assertNotIn("23:59", proc.stdout)

    def test_status_expiring_within_30d(self):
        import photon_status  # noqa: E402
        jar = bh.read_cookie_jar(self.cookies)
        # 固定“今天”为 2026-12-18 验证 30 天窗口
        from datetime import datetime, timezone
        st = photon_status.build_status(self.server.base_url, jar,
                                        now=datetime(2026, 12, 18, tzinfo=timezone.utc))
        exp = [g["remark"] for g in st["gifts_expiring_within_30d"]]
        self.assertEqual(exp, ["学术写作升级赠送", "社区任务奖励", "Plus会员权益"])

    def test_status_human_output_and_no_token_leak(self):
        proc = run_script(
            "photon_status.py",
            ["--cookies", str(self.cookies), "--base-url", self.server.base_url],
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = proc.stdout + proc.stderr
        self.assertIn("总剩余光子：12345", out)
        self.assertIn("本月套餐：剩 3826 / 总量 4000", out)
        self.assertIn("额外光子（剩余）：8519", out)
        self.assertIn("会员到期日：2027-01-15（Plus）", out)
        self.assertIn("逐笔礼包", out)
        self.assertNotIn(FAKE_SSO, out)
        self.assertNotIn(FAKE_BRM, out)

    def test_missing_login_returns_nonzero_chinese(self):
        proc = run_script(
            "photon_status.py",
            ["--cookies", str(FIXTURES / "no-such-cookies.json"), "--base-url", self.server.base_url],
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("没有找到玻尔", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_auth_rejected_returns_nonzero_and_no_token(self):
        self.server.deny = True
        try:
            proc = run_script(
                "photon_status.py",
                ["--json", "--cookies", str(self.cookies), "--base-url", self.server.base_url],
            )
        finally:
            self.server.deny = False
        self.assertEqual(proc.returncode, 3)
        self.assertIn("登录态被拒绝", proc.stderr)
        self.assertNotIn(FAKE_SSO, proc.stdout + proc.stderr)


class AuditScriptTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = FakeBohriumServer().__enter__()
        cls.cookies = FIXTURES / "cookies.json"

    @classmethod
    def tearDownClass(cls):
        cls.server.__exit__(None, None, None)

    def test_audit_pagination_classification_and_outputs(self):
        self.server.records.clear()
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td) / "out"
            proc = run_script(
                "photon_audit.py",
                ["--cookies", str(self.cookies), "--base-url", self.server.base_url,
                 "--out-dir", str(out_dir)],
                cwd=Path(td),
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            md_path = out_dir / "photon_audit.md"
            csv_path = out_dir / "photon_audit.csv"
            self.assertTrue(md_path.is_file())
            self.assertTrue(csv_path.is_file())
            md = md_path.read_text(encoding="utf-8")
            with csv_path.open(encoding="utf-8-sig", newline="") as f:
                rows = list(csv.reader(f))

        # 分页：两页都请求了，body 带 productLine
        post_bodies = [r for r in self.server.records if r.get("method") == "POST"]
        self.assertEqual([b["body"]["page"] for b in post_bodies], [1, 2])
        self.assertTrue(all(b["body"]["productLine"] == "Bohrium" for b in post_bodies))

        # 汇总：发放不含退还冲销
        self.assertIn("| 真实发放合计（不含退还冲销） | 8650 | 5 |", md)
        self.assertIn("| 消耗合计（扣费） | 12 | 1 |", md)
        self.assertIn("| 退还冲销合计（任务中止退回，不计入发放） | 207 | 2 |", md)
        self.assertIn("| 推算余额（发放 − 消耗 + 退还冲销） | 8845 | — |", md)
        self.assertIn("| 官方当前剩余（quota/info total） | 12345 | — |", md)
        self.assertIn("推算式数字不能替代官方余额", md)
        self.assertNotIn("23:59", md)

        # CSV：表头 + 9 条流水
        self.assertEqual(rows[0], ["时间", "类型", "数量", "到期日", "备注"])
        self.assertEqual(len(rows), 10)
        type_by_remark = {r[4]: r[1] for r in rows[1:]}
        self.assertEqual(type_by_remark["模型网关按量结算"], "扣费")
        self.assertEqual(type_by_remark["学术搜索-AI小导师-退还"], "退还冲销")
        self.assertEqual(type_by_remark["Refund for aborted task"], "退还冲销")
        self.assertEqual(type_by_remark["Plus会员权益"], "发放")
        for r in rows[1:]:
            self.assertFalse(r[3].startswith("2027-01-14 ") or "23:59" in r[3])

        combined = proc.stdout + proc.stderr
        self.assertNotIn(FAKE_SSO, combined)
        self.assertNotIn(FAKE_BRM, combined)

    def test_audit_missing_login_exit_nonzero(self):
        proc = run_script(
            "photon_audit.py",
            ["--cookies", str(FIXTURES / "no-such.json"), "--base-url", self.server.base_url],
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("没有找到玻尔", proc.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
