from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

CST = timezone(timedelta(hours=8))

HOLIDAY_TABLE = {
    "2024-01-01": "holiday",
    "2024-02-04": "makeup",
    "2024-02-10": "holiday",
    "2024-02-11": "holiday",
    "2024-02-12": "holiday",
    "2024-02-13": "holiday",
    "2024-02-14": "holiday",
    "2024-02-15": "holiday",
    "2024-02-16": "holiday",
    "2024-02-17": "holiday",
    "2024-02-18": "makeup",
    "2024-04-04": "holiday",
    "2024-04-05": "holiday",
    "2024-04-06": "holiday",
    "2024-04-07": "makeup",
    "2024-04-28": "makeup",
    "2024-05-01": "holiday",
    "2024-05-02": "holiday",
    "2024-05-03": "holiday",
    "2024-05-04": "holiday",
    "2024-05-05": "holiday",
    "2024-05-11": "makeup",
    "2024-06-10": "holiday",
    "2024-09-14": "makeup",
    "2024-09-15": "holiday",
    "2024-09-16": "holiday",
    "2024-09-17": "holiday",
    "2024-09-29": "makeup",
    "2024-10-01": "holiday",
    "2024-10-02": "holiday",
    "2024-10-03": "holiday",
    "2024-10-04": "holiday",
    "2024-10-05": "holiday",
    "2024-10-06": "holiday",
    "2024-10-07": "holiday",
    "2024-10-12": "makeup",
    "2025-01-01": "holiday",
    "2025-01-26": "makeup",
    "2025-01-28": "holiday",
    "2025-01-29": "holiday",
    "2025-01-30": "holiday",
    "2025-01-31": "holiday",
    "2025-02-01": "holiday",
    "2025-02-02": "holiday",
    "2025-02-03": "holiday",
    "2025-02-04": "holiday",
    "2025-02-08": "makeup",
    "2025-04-04": "holiday",
    "2025-04-05": "holiday",
    "2025-04-06": "holiday",
    "2025-04-27": "makeup",
    "2025-05-01": "holiday",
    "2025-05-02": "holiday",
    "2025-05-03": "holiday",
    "2025-05-04": "holiday",
    "2025-05-05": "holiday",
    "2025-05-31": "holiday",
    "2025-06-01": "holiday",
    "2025-06-02": "holiday",
    "2025-09-28": "makeup",
    "2025-10-01": "holiday",
    "2025-10-02": "holiday",
    "2025-10-03": "holiday",
    "2025-10-04": "holiday",
    "2025-10-05": "holiday",
    "2025-10-06": "holiday",
    "2025-10-07": "holiday",
    "2025-10-08": "holiday",
    "2025-10-11": "makeup",
    "2026-01-01": "holiday",
    "2026-01-02": "holiday",
    "2026-01-03": "holiday",
    "2026-01-04": "makeup",
    "2026-02-14": "makeup",
    "2026-02-15": "holiday",
    "2026-02-16": "holiday",
    "2026-02-17": "holiday",
    "2026-02-18": "holiday",
    "2026-02-19": "holiday",
    "2026-02-20": "holiday",
    "2026-02-21": "holiday",
    "2026-02-22": "holiday",
    "2026-02-23": "holiday",
    "2026-02-28": "makeup",
    "2026-04-04": "holiday",
    "2026-04-05": "holiday",
    "2026-04-06": "holiday",
    "2026-05-01": "holiday",
    "2026-05-02": "holiday",
    "2026-05-03": "holiday",
    "2026-05-04": "holiday",
    "2026-05-05": "holiday",
    "2026-05-09": "makeup",
    "2026-06-19": "holiday",
    "2026-06-20": "holiday",
    "2026-06-21": "holiday",
    "2026-09-20": "makeup",
    "2026-09-25": "holiday",
    "2026-09-26": "holiday",
    "2026-09-27": "holiday",
    "2026-10-01": "holiday",
    "2026-10-02": "holiday",
    "2026-10-03": "holiday",
    "2026-10-04": "holiday",
    "2026-10-05": "holiday",
    "2026-10-06": "holiday",
    "2026-10-07": "holiday",
    "2026-10-10": "makeup",
    "2027-01-01": "holiday",
    "2027-01-02": "holiday",
    "2027-01-03": "holiday",
    "2027-01-31": "makeup",
    "2027-02-05": "holiday",
    "2027-02-06": "holiday",
    "2027-02-07": "holiday",
    "2027-02-08": "holiday",
    "2027-02-09": "holiday",
    "2027-02-10": "holiday",
    "2027-02-11": "holiday",
    "2027-02-12": "holiday",
    "2027-02-13": "holiday",
    "2027-02-14": "makeup",
    "2027-04-03": "holiday",
    "2027-04-04": "holiday",
    "2027-04-05": "holiday",
    "2027-05-01": "holiday",
    "2027-05-02": "holiday",
    "2027-05-03": "holiday",
    "2027-05-04": "holiday",
    "2027-05-05": "holiday",
    "2027-05-08": "makeup",
    "2027-06-09": "holiday",
    "2027-09-15": "holiday",
    "2027-09-26": "makeup",
    "2027-10-01": "holiday",
    "2027-10-02": "holiday",
    "2027-10-03": "holiday",
    "2027-10-04": "holiday",
    "2027-10-05": "holiday",
    "2027-10-06": "holiday",
    "2027-10-07": "holiday",
    "2027-10-09": "makeup",
}

DEEPSEEK_BOUNDARIES = [(9, 0), (12, 0), (14, 0), (18, 0)]
MINIMAX_BOUNDARIES = [(9, 0), (23, 0)]
SEARCH_DAYS = 40


def is_workday(dt: datetime) -> bool:
    local = dt.astimezone(CST)
    kind = HOLIDAY_TABLE.get(local.strftime("%Y-%m-%d"))
    if kind == "makeup":
        return True
    if kind == "holiday":
        return False
    return local.weekday() < 5


def is_off_peak(track: str, dt: datetime) -> bool:
    local = dt.astimezone(CST)
    if track == "deepseek":
        if not is_workday(local):
            return True
        minutes = local.hour * 60 + local.minute
        morning = 9 * 60 <= minutes < 12 * 60
        afternoon = 14 * 60 <= minutes < 18 * 60
        return not (morning or afternoon)
    if track == "minimax":
        return local.hour >= 23 or local.hour < 9
    raise ValueError("unknown track: %r" % track)


def next_switch(track: str, now: datetime, currently_off_peak: bool) -> datetime:
    local_now = now.astimezone(CST)
    boundaries = DEEPSEEK_BOUNDARIES if track == "deepseek" else MINIMAX_BOUNDARIES
    today = local_now.date()
    for day_offset in range(SEARCH_DAYS + 1):
        day = today + timedelta(days=day_offset)
        for hour, minute in boundaries:
            candidate = datetime(day.year, day.month, day.day, hour, minute, 0, tzinfo=CST)
            if candidate > local_now and is_off_peak(track, candidate) != currently_off_peak:
                return candidate
    return local_now


@dataclass(frozen=True)
class PeakStatus:
    track: str
    is_off_peak: bool
    state_text: str
    next_switch: datetime
    countdown_text: str


def compact_countdown(seconds: float) -> str:
    if seconds <= 0:
        return "--"
    total = int(seconds)
    if total < 60:
        return "--"
    minutes = (total % 3600) // 60
    hours = (total % 86400) // 3600
    days = total // 86400
    if days > 0:
        return f"{days}d{hours:02d}"
    if hours > 0:
        return f"{hours}h{minutes:02d}"
    return f"{minutes}m"


def status(track: str, now: datetime | None = None) -> PeakStatus:
    now = (now or datetime.now(CST)).astimezone(CST)
    off = is_off_peak(track, now)
    nxt = next_switch(track, now, off)
    return PeakStatus(
        track=track,
        is_off_peak=off,
        state_text="谷" if off else "峰",
        next_switch=nxt,
        countdown_text=compact_countdown(nxt.timestamp() - now.timestamp()),
    )

