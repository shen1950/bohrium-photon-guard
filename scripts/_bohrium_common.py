# -*- coding: utf-8 -*-
"""Shared read-only Bohrium helpers for bohrium-photon-guard.

只读：只发查询请求，不写任何产品数据，不打印/不落盘 token。
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_BASE_URL = "https://www.bohrium.com"
PLATFORM_HEADER = "bohrium-account"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
REFUND_KEYWORDS = ("退还", "退回", "返还", "refund", "return", "revert")
MAX_PAGES = 100

EXIT_OK = 0
EXIT_USAGE = 1
EXIT_NO_LOGIN = 2
EXIT_AUTH = 3
EXIT_NETWORK = 4


class BohriumError(RuntimeError):
    def __init__(self, message: str, exit_code: int = EXIT_NETWORK):
        super().__init__(message)
        self.exit_code = exit_code


def default_cookie_paths() -> list[Path]:
    paths: list[Path] = []
    local = os.environ.get("LOCALAPPDATA")
    if local:
        paths.append(Path(local) / "com.bohrium.scix" / ".cookies")
    appdata = os.environ.get("APPDATA")
    if appdata:
        paths.append(Path(appdata) / "com.bohrium.scix" / ".cookies")
    home = Path.home()
    for cand in (home / "com.bohrium.scix" / ".cookies",
                 home / "AppData" / "Local" / "com.bohrium.scix" / ".cookies"):
        if cand not in paths:
            paths.append(cand)
    return paths


def resolve_cookie_path(explicit: str | None = None, env_var: str = "BOHRIUM_COOKIES") -> Path:
    """显式参数 > 环境变量 > 默认登录态位置。找不到时抛 EXIT_NO_LOGIN。"""
    candidates: list[Path] = []
    raw = explicit or os.environ.get(env_var)
    if raw:
        candidates.append(Path(raw).expanduser())
    else:
        candidates.extend(default_cookie_paths())
    for p in candidates:
        if p.is_file():
            return p
    tried = " / ".join(str(p) for p in candidates)
    raise BohriumError(
        "没有找到玻尔·科学空间的登录态文件（已查找："
        + tried
        + "）。请先打开玻尔客户端并登录，再重试；也可以用 --cookies 指定文件路径，"
        "或设置环境变量 BOHRIUM_COOKIES。",
        EXIT_NO_LOGIN,
    )


def read_cookie_jar(path: Path) -> dict[str, str]:
    """把客户端明文 cookie 罐（JSON 数组）读成 {name: value}。"""
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise BohriumError(f"玻尔登录态文件读取失败（{path}）：{type(e).__name__}", EXIT_NO_LOGIN)
    jar: dict[str, str] = {}
    if isinstance(rows, list):
        for item in rows:
            raw = str((item or {}).get("raw_cookie") or "") if isinstance(item, dict) else ""
            if "=" not in raw:
                continue
            name, value = raw.split(";", 1)[0].split("=", 1)
            if name.strip():
                jar[name.strip()] = value.strip()
    if not jar:
        raise BohriumError(
            f"玻尔登录态文件里没有可用的 cookie（{path}）。请在玻尔客户端里重新登录一次。",
            EXIT_NO_LOGIN,
        )
    if not (jar.get("sso-brmToken") or jar.get("brmToken")):
        raise BohriumError(
            f"玻尔登录态文件里没有 sso-brmToken/brmToken（{path}）。请在玻尔客户端里重新登录一次。",
            EXIT_NO_LOGIN,
        )
    return jar


def _request(base_url: str, method: str, path: str, jar: dict[str, str],
             body: dict | None = None, timeout: float = 15.0) -> dict:
    """只读查询。返回服务端 data 字段（dict）。任何失败抛 BohriumError。"""
    url = base_url.rstrip("/") + path
    cookie = "; ".join(f"{k}={v}" for k, v in jar.items())
    headers = {
        "Accept": "application/json, text/plain, */*",
        "Cookie": cookie,
        "User-Agent": USER_AGENT,
        "X-Bohrium-Platform": PLATFORM_HEADER,
        "Origin": "https://agent.bohrium.com",
        "Referer": base_url.rstrip("/") + "/",
    }
    data_bytes = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data_bytes = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise BohriumError(
                f"HTTP {e.code}：玻尔登录态被拒绝，请在玻尔客户端里重新登录后再试。",
                EXIT_AUTH,
            )
        raise BohriumError(f"请求失败：HTTP {e.code}（{path}）", EXIT_NETWORK)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise BohriumError(f"连接玻尔服务失败（{path}）：{type(e).__name__}", EXIT_NETWORK)
    try:
        payload = json.loads(raw)
    except ValueError:
        raise BohriumError(f"玻尔服务返回了无法解析的内容（{path}）", EXIT_NETWORK)
    if not isinstance(payload, dict):
        raise BohriumError(f"玻尔服务返回格式异常（{path}）", EXIT_NETWORK)
    code = payload.get("code")
    if code not in (0, None):
        raise BohriumError(f"玻尔服务返回异常（{path}）：code={code}", EXIT_NETWORK)
    data = payload.get("data")
    if not isinstance(data, dict):
        return {}
    return data


def get_json(base_url: str, path: str, jar: dict[str, str], timeout: float = 15.0) -> dict:
    return _request(base_url, "GET", path, jar, timeout=timeout)


def post_json(base_url: str, path: str, jar: dict[str, str], body: dict,
              timeout: float = 20.0) -> dict:
    return _request(base_url, "POST", path, jar, body=body, timeout=timeout)


def fetch_integral_items(base_url: str, jar: dict[str, str], page_size: int = 200) -> tuple[list[dict], int]:
    """拉全量光子流水（分页）。返回 (items, 页数)。"""
    items: list[dict] = []
    page = 1
    while page <= MAX_PAGES:
        data = post_json(
            base_url,
            "/bohrapi/v1/account/user/integral_page",
            jar,
            {"page": page, "pageSize": page_size, "productLine": "Bohrium"},
        )
        batch = data.get("items") or []
        if not isinstance(batch, list):
            raise BohriumError("光子流水返回格式异常（items 不是数组）", EXIT_NETWORK)
        items.extend(x for x in batch if isinstance(x, dict))
        total_page = data.get("totalPage", data.get("total_page"))
        try:
            total_page_n = int(total_page)
        except (TypeError, ValueError):
            total_page_n = None
        if not batch or total_page_n is None or page >= total_page_n:
            break
        page += 1
    return items, page


def get_quota_info(base_url: str, jar: dict[str, str]) -> dict:
    return get_json(base_url, "/platform-gateway/v1/benefits/quota/info", jar)


def get_membership_info(base_url: str, jar: dict[str, str]) -> dict:
    return get_json(base_url, "/platform-gateway/v1/membership/info", jar)


def get_account_info(base_url: str, jar: dict[str, str]) -> dict:
    return get_json(base_url, "/bohrapi/v1/account/info", jar)


def _pick(d: dict, *names):
    for n in names:
        if n in d and d[n] is not None:
            return d[n]
    return None


def to_number(value) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def fmt_num(value: float | None) -> str:
    if value is None:
        return "未知"
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return f"{value:.2f}".rstrip("0").rstrip(".")


def expire_day(raw) -> str:
    """到期日只到日：原样保留厂商给的日期，不补时分秒。"""
    s = str(raw or "").strip()
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        return s[:10]
    return s


def item_event_type(item: dict) -> int:
    val = _pick(item, "eventType", "event_type")
    try:
        return int(val)
    except (TypeError, ValueError):
        return 0


def item_amount(item: dict) -> float | None:
    return to_number(_pick(item, "changeNum", "change_num"))


def item_time(item: dict) -> str:
    return str(_pick(item, "createTime", "create_time") or "")


def item_expire(item: dict) -> str:
    return expire_day(_pick(item, "expireAt", "expire_at"))


def item_remark(item: dict) -> str:
    remark = _pick(item, "remark", "remarkEn", "remark_en")
    return str(remark) if remark else "（无备注）"


def is_refund_label(label: str) -> bool:
    text = str(label or "").lower()
    return any(k in text for k in REFUND_KEYWORDS)


def classify_item(item: dict) -> str:
    """事件语义分类：charge 扣费 / refund 退还冲销 / grant 发放 / other 其他。

    eventType=2 是扣费，changeNum 也是正数，不能看符号。
    """
    et = item_event_type(item)
    if et == 2:
        return "charge"
    if et == 1:
        if is_refund_label(item_remark(item)):
            return "refund"
        return "grant"
    return "other"


def ensure_utf8_stdio() -> None:
    """Windows 管道重定向时默认可能走本地代码页，统一成 UTF-8 避免中文乱码。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass


def die(err: BohriumError) -> None:
    ensure_utf8_stdio()
    print(f"错误：{err}", file=sys.stderr)
    sys.exit(err.exit_code)
