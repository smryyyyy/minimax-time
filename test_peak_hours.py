"""peak_hours.py 的验收测试（不需要 pytest；也可以直接 pytest 运行）。

运行：python test_peak_hours.py
"""
from datetime import datetime, timezone

from peak_hours import CST, status


def bj(y, mo, d, h=0, mi=0, s=0):
    return datetime(y, mo, d, h, mi, s, tzinfo=CST)


def expect(track, when, off, text):
    st = status(track, when)
    assert st.is_off_peak == off, (track, when, st)
    assert st.state_text == text, (track, when, st)
    return st


def test_deepseek_boundaries():
    for (h, mi), off, text in [
        ((8, 59), True, "谷"), ((9, 0), False, "峰"), ((11, 59), False, "峰"),
        ((12, 0), True, "谷"), ((13, 59), True, "谷"), ((14, 0), False, "峰"),
        ((17, 59), False, "峰"), ((18, 0), True, "谷"),
    ]:
        expect("deepseek", bj(2026, 12, 23, h, mi), off, text)


def test_deepseek_weekend_and_holiday():
    for d in (26, 27):
        for h in (0, 9, 10, 12, 15, 18, 23):
            expect("deepseek", bj(2026, 12, d, h, 30), True, "谷")
    expect("deepseek", bj(2026, 10, 1, 10, 0), True, "谷")
    expect("deepseek", bj(2026, 9, 20, 10, 0), False, "峰")


def test_next_switch_and_countdown():
    st = expect("deepseek", bj(2026, 12, 25, 18, 30), True, "谷")
    assert st.next_switch == bj(2026, 12, 28, 9, 0) and st.countdown_text == "2d14"
    st = expect("deepseek", bj(2026, 12, 23, 10, 0), False, "峰")
    assert st.next_switch == bj(2026, 12, 23, 12, 0) and st.countdown_text == "2h00"
    st = expect("deepseek", bj(2026, 9, 30, 18, 30), True, "谷")
    assert st.next_switch == bj(2026, 10, 8, 9, 0) and st.countdown_text == "7d14"
    st = expect("deepseek", bj(2026, 12, 31, 19, 0), True, "谷")
    assert st.next_switch == bj(2027, 1, 4, 9, 0) and st.countdown_text == "3d14"
    st = expect("deepseek", bj(2026, 9, 19, 20, 0), True, "谷")
    assert st.next_switch == bj(2026, 9, 20, 9, 0) and st.countdown_text == "13h00"
    st = expect("deepseek", bj(2026, 9, 20, 18, 30), True, "谷")
    assert st.next_switch == bj(2026, 9, 21, 9, 0) and st.countdown_text == "14h30"
    st = expect("deepseek", bj(2028, 1, 7, 19, 0), True, "谷")
    assert st.next_switch == bj(2028, 1, 10, 9, 0) and st.countdown_text == "2d14"


def test_minimax_boundaries():
    expect("minimax", bj(2026, 12, 23, 22, 59), False, "峰")
    expect("minimax", bj(2026, 12, 23, 23, 0), True, "谷")
    expect("minimax", bj(2026, 12, 24, 8, 59), True, "谷")
    expect("minimax", bj(2026, 12, 24, 9, 0), False, "峰")
    st = expect("minimax", bj(2026, 12, 23, 23, 30), True, "谷")
    assert st.next_switch == bj(2026, 12, 24, 9, 0) and st.countdown_text == "9h30"
    st = expect("minimax", bj(2027, 12, 31, 23, 30), True, "谷")
    assert st.next_switch == bj(2028, 1, 1, 9, 0) and st.countdown_text == "9h30"


def test_second_boundaries():
    st = expect("deepseek", bj(2026, 12, 23, 11, 59, 30), False, "峰")
    assert st.countdown_text == "--"
    st = expect("deepseek", bj(2026, 12, 23, 12, 0, 0), True, "谷")
    assert st.next_switch == bj(2026, 12, 23, 14, 0)


def test_expired_calendar_fallback():
    expect("deepseek", bj(2028, 1, 5, 10, 0), False, "峰")
    expect("deepseek", bj(2028, 1, 8, 10, 0), True, "谷")


def test_timezone_independent():
    a = status("deepseek", bj(2026, 12, 23, 10, 0))
    b = status("deepseek", datetime(2026, 12, 23, 2, 0, tzinfo=timezone.utc))
    assert (a.state_text, a.next_switch, a.countdown_text) == (b.state_text, b.next_switch, b.countdown_text)


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("PASS", name)
    print("ALL PEAK TESTS PASS")

