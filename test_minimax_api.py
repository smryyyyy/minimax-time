"""test_minimax_api.py —— 改造后 minimax_api.py 的离线验证脚本（不发真实请求）。

用法：把本文件放到项目根目录（与 minimax_api.py 同级），运行：
    python test_minimax_api.py
全部通过时打印 ALL API TESTS PASS；有失败会抛 AssertionError。
"""
import sys
from unittest import mock

import requests

import minimax_api as api


class FakeResponse:
    def __init__(self, status_code=200, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload
        self.text = text if text else (str(payload) if payload is not None else "")

    def json(self):
        if self._payload is None:
            raise ValueError("not json")
        return self._payload


GOOD_BODY = {
    "model_remains": [
        {
            "model_name": "general",
            "current_interval_used_percent": "13%",
            "current_weekly_used_percent": "40%",
            "remains_time": 600000,
            "weekly_remains_time": 86400000,
            "end_time": 1797908800000,
            "weekly_end_time": 1798500000000,
        }
    ],
    "base_resp": {"status_code": 0, "status_msg": ""},
}


def _call_fetch(fake_response=None, raise_exc=None, api_key="sk-test-key"):
    """用 mock 替换 requests.get，记录调用参数并跑 fetch_usage。"""
    calls = []

    def fake_get(url, **kwargs):
        calls.append({"url": url, "kwargs": kwargs})
        if raise_exc is not None:
            raise raise_exc
        return fake_response

    with mock.patch("requests.get", side_effect=fake_get):
        try:
            result = api.fetch_usage(api_key)
            error = None
        except Exception as e:
            result = None
            error = e
    return result, error, calls


def expect_raises(exc_type, fn):
    try:
        fn()
    except exc_type as e:
        return e
    except Exception as e:
        raise AssertionError(f"期望 {exc_type.__name__}，实际抛出 {type(e).__name__}: {e}")
    raise AssertionError(f"期望 {exc_type.__name__}，但没有抛出异常")


def test_正常请求的URL请求头与参数():
    res, err, calls = _call_fetch(FakeResponse(200, GOOD_BODY))
    assert err is None, err
    assert res == GOOD_BODY
    assert len(calls) == 1
    call = calls[0]
    assert call["url"] == "https://api.minimax.cn/backend/account/token_plan/remains_percent"
    kwargs = call["kwargs"]
    headers = kwargs["headers"]
    assert headers.get("Authorization") == "Bearer sk-test-key"
    assert kwargs.get("timeout") == 10
    # 请求头只有 UA / Accept / Authorization 三者，其它一律不发
    assert set(headers.keys()) == {"User-Agent", "Accept", "Authorization"}
    lower_keys = {k.lower() for k in headers}
    assert "origin" not in lower_keys
    assert "referer" not in lower_keys
    # 请求参数只有 headers / timeout 两个，不再带其它参数
    assert set(kwargs.keys()) == {"headers", "timeout"}
    assert kwargs.get("method", "GET") == "GET"


def test_401与403报订阅Key无效():
    for code in (401, 403):
        res, err, calls = _call_fetch(FakeResponse(code, None, text="denied"))
        assert isinstance(err, api.AuthError), (code, err)
        assert "订阅 Key" in str(err), str(err)
        assert len(calls) == 1


def test_业务码1016与1003报订阅Key无效():
    for code in (1016, 1003):
        body = {"model_remains": [], "base_resp": {"status_code": code, "status_msg": "invalid api key"}}
        res, err, calls = _call_fetch(FakeResponse(200, body))
        assert isinstance(err, api.AuthError), (code, err)
        assert "订阅 Key" in str(err), str(err)
        assert str(code) in str(err)
        assert len(calls) == 1


def test_其它业务码1004是FetchError不是AuthError():
    body = {"model_remains": [], "base_resp": {"status_code": 1004, "status_msg": "rate limited"}}
    res, err, calls = _call_fetch(FakeResponse(200, body))
    assert isinstance(err, api.FetchError), err
    assert not isinstance(err, api.AuthError), "1004 不是鉴权错误"
    assert "1004" in str(err)
    assert len(calls) == 1


def test_其它非200与网络异常和非JSON():
    res, err, _ = _call_fetch(FakeResponse(500, None, text="oops"))
    assert isinstance(err, api.FetchError) and not isinstance(err, api.AuthError)
    assert "500" in str(err)

    res, err, _ = _call_fetch(raise_exc=requests.ConnectionError("boom"))
    assert isinstance(err, api.FetchError) and not isinstance(err, api.AuthError)
    assert "网络错误" in str(err)

    res, err, _ = _call_fetch(FakeResponse(200, None, text="<html>not json</html>"))
    assert isinstance(err, api.FetchError) and not isinstance(err, api.AuthError)
    assert "非 JSON" in str(err)


def test_未配置不发任何请求():
    calls = []
    with mock.patch("requests.get", side_effect=lambda *a, **k: calls.append((a, k))):
        for bad_key in ("", "PASTE_YOUR_M_PLAN_SUBSCRIPTION_KEY_HERE"):
            e = expect_raises(api.FetchError, lambda: api.fetch_usage(bad_key))
            assert "M Plan 订阅 Key" in str(e), str(e)
    assert calls == [], "未配置时不应该发请求"


def test_parse_usage输出不变():
    out = api.parse_usage(GOOD_BODY)
    assert out["5h"]["used_percent"] == 13.0
    assert out["5h"]["remaining_seconds"] == 600
    assert out["week"]["used_percent"] == 40.0
    assert out["week"]["remaining_seconds"] == 86400
    assert isinstance(out["5h"]["reset_at_str"], str) and len(out["5h"]["reset_at_str"]) == 11
    assert isinstance(out["week"]["reset_at_str"], str) and len(out["week"]["reset_at_str"]) == 11
    assert isinstance(out["fetched_at"], int)


def test_format_remaining不变():
    assert api.format_remaining(0) == "0s"
    assert api.format_remaining(-5) == "0s"
    assert api.format_remaining(59) == "59s"
    assert api.format_remaining(60) == "1m"
    assert api.format_remaining(3600) == "1h 0m"
    assert api.format_remaining(86400 + 7200 + 300) == "1D 2h 5m"


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"PASS {t.__name__}")
    assert len(tests) >= 8, len(tests)
    print("ALL API TESTS PASS")


if __name__ == "__main__":
    main()

