"""MiniMax 用量查询 API 客户端
按 D:/Users/16195/.hermes-web-ui/upload/default/6c10efb709d66abf.md 规范实现。
"""
import time
import requests
from typing import Optional

API_URL = "https://www.minimaxi.com/backend/account/token_plan/remains_percent"

HEADERS_TEMPLATE = {
    "Origin": "https://platform.minimaxi.com",
    "Referer": "https://platform.minimaxi.com/",
    "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/150.0.0.0 Safari/537.36"),
}


class FetchError(Exception):
    pass


def fetch_usage(token: str, session: str, group_id: str) -> dict:
    """拉一次用量数据。返回原始 JSON dict。失败抛 FetchError。"""
    if not (token and session and group_id):
        raise FetchError("配置缺失：token / session / group_id 任一为空")
    if token.startswith("PASTE_") or session.startswith("PASTE_") or group_id.startswith("PASTE_"):
        raise FetchError("配置未填写：请编辑 config.toml 填入真实 cookie 值")

    try:
        r = requests.get(
            API_URL,
            cookies={
                "_token": token,
                "HERTZ-SESSION": session,
                "minimax_group_id_v2": group_id,
            },
            headers={**HEADERS_TEMPLATE, "x-group-id": group_id},
            timeout=10,
        )
    except requests.RequestException as e:
        raise FetchError(f"网络错误：{e}") from e

    if r.status_code != 200:
        raise FetchError(f"HTTP {r.status_code}：{r.text[:200]}")

    try:
        return r.json()
    except ValueError as e:
        raise FetchError(f"返回非 JSON：{r.text[:200]}") from e


def parse_usage(raw: dict) -> dict:
    """把原始 JSON 拆成界面要展示的两个字段。
    返回：{
      '5h': {'used_percent': float, 'remaining_seconds': int, 'reset_at_str': str},
      'week': {'used_percent': float, 'remaining_seconds': int, 'reset_at_str': str},
      'fetched_at': epoch_seconds,
    }
    """
    by_name = {}
    for m in raw.get("model_remains", []):
        by_name[m.get("model_name")] = m
    g = by_name.get("general", {})

    def _pct(v):
        if v is None:
            return 0.0
        if isinstance(v, str) and v.endswith("%"):
            try:
                return float(v.rstrip("%"))
            except ValueError:
                return 0.0
        try:
            return float(v)
        except (TypeError, ValueError):
            return 0.0

    def _ts(ms):
        if not ms:
            return "—"
        return time.strftime("%m-%d %H:%M", time.localtime(int(ms) / 1000))

    return {
        "5h": {
            "used_percent": _pct(g.get("current_interval_used_percent")),
            "remaining_seconds": int(g.get("remains_time") or 0) // 1000,
            "reset_at_str": _ts(g.get("end_time")),
        },
        "week": {
            "used_percent": _pct(g.get("current_weekly_used_percent")),
            "remaining_seconds": int(g.get("weekly_remains_time") or 0) // 1000,
            "reset_at_str": _ts(g.get("weekly_end_time")),
        },
        "fetched_at": int(time.time()),
    }


def format_remaining(seconds: int) -> str:
    """倒计时转人类可读（用空格分隔好看）
    < 1m   → 'Xs' / 'Xm'
    < 24h  → 'Xh Ym'
    >= 24h → 'Xd Yh Zm'（超过 24 小时就进位到天）
    """
    if seconds <= 0:
        return "0s"
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h >= 24:
        d = h // 24
        rh = h % 24
        parts = [f"{d}D"]
        if rh > 0:
            parts.append(f"{rh}h")
        if m > 0:
            parts.append(f"{m}m")
        return " ".join(parts)
    if h > 0:
        return f"{h}h {m}m"
    if m > 0:
        return f"{m}m"
    return f"{s}s"