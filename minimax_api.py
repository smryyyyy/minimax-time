"""MiniMax 用量查询 API 客户端

接口：https://api.minimax.cn/backend/account/token_plan/remains_percent
认证：Authorization: Bearer <M Plan 订阅 Key>（platform.minimax.cn → 套餐详情 → 复制订阅 Key）
业务错误：HTTP 200 + body.base_resp.status_code，见 _base_error
"""
import time
import requests

API_URL = "https://api.minimax.cn/backend/account/token_plan/remains_percent"

HEADERS_TEMPLATE = {
    "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/150.0.0.0 Safari/537.36"),
    "Accept": "application/json, text/plain, */*",
}

AUTH_BASE_CODES = (1016, 1003)


class FetchError(Exception):
    pass


class AuthError(FetchError):
    """订阅 Key 无效 / 无权限（HTTP 401/403 或 base_resp 1016/1003）。"""


def _base_error(data: dict):
    """MiniMax 用 HTTP 200 + base_resp.status_code 表达业务错误。
    返回 (code, msg)；没有错误返回 None。"""
    base = data.get("base_resp")
    if not isinstance(base, dict):
        return None
    code = base.get("status_code")
    if code in (None, 0):
        return None
    return code, base.get("status_msg") or ""


def _request(headers: dict) -> dict:
    """发一次请求并解析 JSON。HTTP/网络/非 JSON 错误统一抛 FetchError。"""
    try:
        r = requests.get(API_URL, headers=headers, timeout=10)
    except requests.RequestException as e:
        raise FetchError(f"网络错误：{e}") from e
    if r.status_code in (401, 403):
        raise AuthError("订阅 Key 无效，请重新复制并更新")
    if r.status_code != 200:
        raise FetchError(f"HTTP {r.status_code}：{r.text[:200]}")
    try:
        return r.json()
    except ValueError as e:
        raise FetchError(f"返回非 JSON：{r.text[:200]}") from e


def fetch_usage(api_key: str) -> dict:
    """拉一次用量数据。返回原始 JSON dict。失败抛 FetchError。"""
    if not api_key:
        raise FetchError("配置未填写：请在设置里填入 M Plan 订阅 Key")
    if api_key.startswith("PASTE_"):
        raise FetchError("配置未填写：请在设置里填入 M Plan 订阅 Key")
    headers = {**HEADERS_TEMPLATE, "Authorization": f"Bearer {api_key}"}
    data = _request(headers)
    err = _base_error(data)
    if err:
        code, msg = err
        if code in AUTH_BASE_CODES:
            detail = f"（code：{code}）" if not msg else f"（code：{code}，{msg}）"
            raise AuthError(f"订阅 Key 无效{detail}")
        raise FetchError(f"接口拒绝（{code}）：{msg}" if msg else f"接口拒绝（{code}）")
    return data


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
