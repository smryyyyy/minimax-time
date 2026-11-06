"""MiniMax token 自动续期客户端

用途
    把浏览器 www.minimaxi.com 的 _token cookie（一个 JWT）续期成新的 JWT，
    让用量监控浮窗在 token 过期（约 40 天）之后还能继续拉用量。

协议（2026-11-06 实测，签名与请求结构照抄 minimaxday/signin.py）
    - 端点：POST https://agent.minimaxi.com/v1/api/user/renewal
      国内站 agent.minimax.cn 同样可用，默认走国际站。
    - body 必须是空字符串：发 "{}" 会导致签名不匹配 → 401，所以用 data="" 发。
    - token 必须放在 HTTP 头 "token:" 上，放 query 里无效。
    - 签名头：
        x-timestamp = 秒级时间戳字符串
        x-signature = md5(f"{ts}" + SIGN_SALT + body).hexdigest()（body 为空串）
    - query 参数 = 网页端固定设备参数 + unix(毫秒时间戳) + uuid + device_id
      + user_id + token。uuid / device_id / user_id 服务端不校验，留空即可。
    - 成功返回 {"data": {"token": "<新JWT>"}}，新 token 有效期 = 续期时刻 + 40 天。
    - 续期不会顶掉旧 token：新旧两个 token 同时有效。

实测补充（2026-11-06 独立复核，6 组负向测试）：
    服务端当前**并不校验** x-signature / x-timestamp —— 错签名、缺签名、
    过期时间戳全都照样返回 200；真正生效的硬约束只有「token 必须在 HTTP 头」。
    本模块仍按协议严格签名、空 body 发送，是为了服务端哪天启用校验时不至于炸；
    别因为「校验没用」就随手改 body 或删签名头。

对外只暴露 token_exp / token_expire_str / renew_token 三个函数。
renew_token 内部消化所有异常，只用返回值汇报结果，不向外抛异常。
"""
from __future__ import annotations

import base64
import hashlib
import json
import time
from typing import Optional

import requests

# 签名盐值（与服务端一致，硬编码）
SIGN_SALT = "I*7Cf%WZ#S&%1RlZJ&C2"

# 续期服务端点（国际站；国内站 agent.minimax.cn 同样实测可用）
DEFAULT_HOST = "agent.minimaxi.com"
RENEW_PATH = "/v1/api/user/renewal"

# 网页端固定设备参数（抓包原样照抄，服务端会校验）
FIXED_PARAMS = {
    "device_platform": "web",
    "biz_id": "3",
    "app_id": "3001",
    "version_code": "22201",
    "timezone_offset": "28800",
    "sys_language": "zh",
    "lang": "zh",
    "os_name": "Windows",
    "browser_name": "Chrome",
    "device_memory": "16",
    "cpu_core_num": "8",
    "browser_language": "zh-CN",
    "browser_platform": "Win32",
    "screen_width": "1920",
    "screen_height": "1080",
    "client": "web",
}

# 基础请求头（body 为空的 renewal 不带 Content-Type，服务端只认 content-length: 0）
BASE_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/130.0.0.0 Safari/537.36"),
    "Accept": "application/json, text/plain, */*",
}


def _sign(ts: str, body: str = "") -> str:
    """算 x-signature：md5(f"{ts}" + 盐值 + 实际发出的 body)。

    body 必须与真正发出去的字节一致（renewal 为空串）。
    """
    raw = f"{ts}{SIGN_SALT}{body or ''}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def token_exp(token: str) -> Optional[int]:
    """解 JWT payload 里的 exp（只解码，不验签）。解不出返回 None。"""
    try:
        parts = (token or "").split(".")
        if len(parts) != 3:
            return None
        payload = parts[1]
        # base64url 去掉 padding，需要补齐
        payload += "=" * (-len(payload) % 4)
        data = json.loads(base64.urlsafe_b64decode(payload.encode("ascii")))
        exp = data.get("exp")
        if exp is None:
            return None
        return int(exp)
    except Exception:
        return None


def token_expire_str(token: str) -> str:
    """token 的本地过期时间（%Y-%m-%d %H:%M）。解析不出返回 "未知"。"""
    exp = token_exp(token)
    if exp is None:
        return "未知"
    try:
        return time.strftime("%Y-%m-%d %H:%M", time.localtime(exp))
    except (ValueError, OSError, OverflowError):
        return "未知"


def renew_token(token: str, host: str = DEFAULT_HOST, timeout: int = 15) -> dict:
    """续期一次 token。

    返回 {"ok": bool, "new_token": str|None, "message": str}：
        - ok=True：new_token 是新 JWT，message 是成功说明
        - ok=False：new_token 为 None，message 是可读的中文失败原因

    网络异常 / 非 JSON / HTTP 401 等都被内部兜住，绝不向外抛异常。
    """
    result = {"ok": False, "new_token": None, "message": ""}

    clean = (token or "").strip()
    if not clean:
        result["message"] = "缺少 token，无法续期"
        return result

    # host 允许写成带 scheme 或带斜杠的形态，这里统一剥干净
    host = (host or DEFAULT_HOST).strip().split("://")[-1].strip("/")
    if not host:
        host = DEFAULT_HOST
    url = f"https://{host}{RENEW_PATH}"

    # query 参数：固定设备参数 + 时间戳 + 设备指纹占位 + token
    params = dict(FIXED_PARAMS)
    params["unix"] = str(int(time.time() * 1000))
    params["uuid"] = ""          # 服务端不校验，留空
    params["device_id"] = ""     # 服务端不校验，留空
    params["user_id"] = ""       # 服务端不校验，留空
    params["token"] = clean

    ts = str(int(time.time()))
    headers = dict(BASE_HEADERS)
    headers["Referer"] = f"https://{host}/"
    headers["Origin"] = f"https://{host}"
    headers["x-timestamp"] = ts
    headers["x-signature"] = _sign(ts, "")
    headers["token"] = clean     # token 必须在 HTTP 头里

    session = requests.Session()
    session.trust_env = False    # 忽略系统代理，避免代理把请求带偏
    try:
        resp = session.post(url, params=params, headers=headers,
                            data="", timeout=timeout, allow_redirects=True)
        status = int(resp.status_code)
        try:
            text = resp.text or ""
        except Exception:
            text = ""
        try:
            data = resp.json() if text.strip() else {}
        except ValueError:
            data = None
    except requests.RequestException as e:
        result["message"] = f"网络异常：{type(e).__name__}: {e}"
        return result
    except Exception as e:
        result["message"] = f"续期请求失败：{type(e).__name__}: {e}"
        return result
    finally:
        try:
            session.close()
        except Exception:
            pass

    if status != 200:
        if status == 401:
            result["message"] = "续期失败：HTTP 401（token 无效或签名不匹配）"
        else:
            result["message"] = f"续期失败：HTTP {status}：{text[:200]}"
        return result

    if data is None:
        result["message"] = f"续期失败：返回非 JSON：{text[:200]}"
        return result

    # 服务端可能用 statusInfo.code 表达业务错误
    status_info = data.get("statusInfo")
    if isinstance(status_info, dict):
        code = status_info.get("code")
        if code not in (None, 0):
            msg = str(status_info.get("message") or "未知原因")
            result["message"] = f"续期失败：{msg}"
            return result

    new_token = (data.get("data") or {}).get("token") if isinstance(data.get("data"), dict) else None
    if not new_token:
        result["message"] = "续期失败：响应里没有新 token"
        return result

    result["ok"] = True
    result["new_token"] = str(new_token)
    result["message"] = "续期成功"
    return result
