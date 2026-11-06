"""MiniMax 用量监控悬浮窗 - v2 简化版
- 字体稳（系统默认 sans，不依赖衬线）
- 进度条粗（12px）
- 错误状态大字明显
- 窗口高度够（220）
"""
from __future__ import annotations

import os
import re
import shutil
import sys
import time
import tomllib
from pathlib import Path

from PySide6.QtCore import (Qt, QTimer, QPoint, QDateTime,
                            QObject, Signal, Slot, QRunnable, QThreadPool)
from PySide6.QtGui import QColor, QFont, QPainter, QLinearGradient, QBrush, QPen
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QSystemTrayIcon, QMenu, QSizePolicy, QFrame
)

from minimax_api import (fetch_usage, parse_usage, format_remaining,
                         FetchError, AuthError)
from minimax_renew import renew_token, token_expire_str


HERE = Path(__file__).parent
CONFIG_PATH = HERE / "config.toml"
PID_FILE = HERE / "monitor.pid"
ICON_PATH = HERE / "assets" / "tray_icon.png"
# 窗口位置记忆（写到用户 home 目录，避免放在程序目录被修改）
STATE_DIR = Path.home() / ".minimax-monitor"
STATE_FILE = STATE_DIR / "window.json"


def _add_text_shadow(widget):
    """给 QLabel 加文字阴影，提高在深背景上的清晰度"""
    from PySide6.QtWidgets import QLabel, QGraphicsDropShadowEffect
    if not isinstance(widget, QLabel):
        return
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(2)
    effect.setOffset(0, 1)
    effect.setColor(QColor(0, 0, 0, 180))  # 黑色阴影，70% 不透明
    widget.setGraphicsEffect(effect)


# ===== 配色（游戏加加新版玻璃面板风格）=====
# 玻璃面板深蓝紫渐变
BG_TOP = "#E61B2540"
BG_BOTTOM = "#CC0F1530"
BG = "#CC101830"

# 数据行（半透明深蓝紫）
PAPER = "#7A1E2C42"          # 半透明卡片层
DIVIDER = "#60334158"        # 分隔线（弱）
BAR_BG = "#801E2C42"         # 进度条空态（深蓝紫）

# 强调色（蓝）
BRAND = "#1E90FF"
BRAND_BRIGHT = "#4FB3FF"
BRAND_DEEP = "#0E5BA8"

# 警示色
WARN = "#FFA94D"
DANGER = "#FF6B6B"
GOOD = "#51CF66"

# 文字（全白色系，清晰锐利）
TEXT_MAIN = "#FFFFFF"
TEXT_DIM = "#E0E8F0"
TEXT_FAINT = "#9CA8BC"
TEXT_LABEL = "#C0CCD8"


def _gradient(percent: float):
    """进度条渐变（更鲜亮，蓝→亮蓝→橙→红）"""
    g = QLinearGradient(0, 0, 1, 0)
    if percent >= 80:
        g.setColorAt(0.0, QColor(BRAND_BRIGHT))
        g.setColorAt(0.5, QColor(WARN))
        g.setColorAt(1.0, QColor(DANGER))
    elif percent >= 50:
        g.setColorAt(0.0, QColor(BRAND))
        g.setColorAt(0.7, QColor(BRAND_BRIGHT))
        g.setColorAt(1.0, QColor(WARN))
    else:
        g.setColorAt(0.0, QColor(BRAND))
        g.setColorAt(1.0, QColor(BRAND_BRIGHT))
    return g


def _percent_color(percent: float) -> str:
    if percent >= 80:
        return DANGER
    if percent >= 50:
        return WARN
    return BRAND_BRIGHT


# ===== 连接测试（后台线程跑真实请求，UI 不卡） =====
class _TestBridge(QObject):
    """测试结果的回传通道。
    必须在 UI 线程创建：信号在工作线程 emit，槽在主线程执行，Qt 自动走队列连接。"""

    result = Signal(bool, str)   # (成功?, 提示文字)

    def __init__(self, callback):
        super().__init__()
        self._callback = callback

    @Slot(bool, str)
    def _deliver(self, ok: bool, msg: str):
        self._callback(ok, msg)


class _TestWorker(QRunnable):
    """在后台线程里打一次 API，判断配置是否真的能用。"""

    def __init__(self, token: str, group_id: str, bridge: _TestBridge):
        super().__init__()
        self._token = token
        self._group_id = group_id
        self._bridge = bridge

    def run(self):
        ok = False
        try:
            raw = fetch_usage(self._token, self._group_id)
            p = parse_usage(raw)
            ok = True
            if not raw.get("model_remains"):
                msg = "连接成功（凭据有效，但接口没返回用量数据）"
            else:
                msg = (f"连接成功（5 小时已用 {p['5h']['used_percent']:.0f}%"
                       f"，本周已用 {p['week']['used_percent']:.0f}%）")
        except FetchError as e:
            msg = str(e)
        except Exception as e:      # 兜底，别让 worker 静默死掉
            msg = f"未知错误：{e}"
        self._bridge.result.emit(ok, msg)

# ===== token 续期 + 用量刷新（都在后台线程跑，UI 线程不卡） =====
class _RenewBridge(QObject):
    """续期结果的回传通道。
    必须在 UI 线程创建：信号在工作线程 emit，槽在主线程执行，Qt 自动走队列连接。"""

    result = Signal(int, bool, str, str, bool)   # (generation, 成功?, 新 token, 说明, 手动触发?)

    def __init__(self, callback):
        super().__init__()
        self._callback = callback

    @Slot(int, bool, str, str, bool)
    def _deliver(self, generation: int, ok: bool, new_token: str, message: str,
                 manual: bool):
        self._callback(generation, ok, new_token, message, manual)


class _RenewWorker(QRunnable):
    """在后台线程里做一次 token 续期（网络请求，绝不阻塞 UI）。"""

    def __init__(self, token: str, generation: int, bridge: _RenewBridge,
                 manual: bool = False):
        super().__init__()
        self._token = token
        self._generation = generation
        self._bridge = bridge
        self._manual = manual   # 手动触发不该写自动续期的退避

    def run(self):
        ok = False
        new_token = ""
        message = ""
        try:
            res = renew_token(self._token)
            ok = bool(res.get("ok"))
            new_token = str(res.get("new_token") or "")
            message = str(res.get("message") or "")
        except Exception as e:      # 兜底，renew_token 本身已不抛异常
            message = "未知错误：%s" % e
        self._bridge.result.emit(self._generation, ok, new_token, message, self._manual)


class _RefreshBridge(QObject):
    """用量拉取结果的回传通道（后台线程 emit，UI 线程执行槽）。"""

    result = Signal(int, bool, object)   # (generation, 成功?, 载荷 dict)

    def __init__(self, callback):
        super().__init__()
        self._callback = callback

    @Slot(int, bool, object)
    def _deliver(self, generation: int, ok: bool, payload):
        self._callback(generation, ok, payload)


class _RefreshWorker(QRunnable):
    """在后台线程里拉一次用量，UI 线程只负责更新控件。"""

    def __init__(self, token: str, group_id: str, generation: int,
                 bridge: _RefreshBridge):
        super().__init__()
        self._token = token
        self._group_id = group_id
        self._generation = generation
        self._bridge = bridge

    def run(self):
        try:
            raw = fetch_usage(self._token, self._group_id)
            self._bridge.result.emit(self._generation, True, {"raw": raw})
        except AuthError as e:
            # token 失效，交给 UI 侧触发自动续期 + 重试
            self._bridge.result.emit(self._generation, False,
                                     {"auth_error": True, "error": str(e)})
        except FetchError as e:
            self._bridge.result.emit(self._generation, False, {"error": str(e)})
        except Exception as e:      # 兜底，别让 worker 静默死掉
            self._bridge.result.emit(self._generation, False,
                                     {"error": "未知错误：%s" % e})


def _load_config() -> dict:
    if not CONFIG_PATH.exists():
        return {}
    with CONFIG_PATH.open("rb") as f:
        return tomllib.load(f)

# 自动续期失败后的冷却时间（秒）：避免每 60 秒空打一次续期接口
RENEW_BACKOFF_SECONDS = 300

# 状态栏里「已续期」提示的保留时长（秒），到期后才被「已连接」覆盖
RENEW_STATUS_HOLD_SECONDS = 60


def _toml_escape(value: str) -> str:
    """把值转义成 TOML 基本字符串的内容（不含外层引号）。"""
    return str(value).replace("\\", "\\\\").replace('"', '\"')


def _split_line_ending(line: str) -> tuple:
    """拆出「正文 + 行尾符」，改行时保留原来的换行风格。"""
    if line.endswith("\r\n"):
        return line[:-2], "\r\n"
    if line.endswith("\n"):
        return line[:-1], "\n"
    return line, ""


def _replace_toml_key(text: str, section: str, key: str, value: str) -> str:
    """在 TOML 文本的指定段里替换 key = "value" 这一行。

    - 只动目标段里那一行，其余内容（注释、其它段、空行）原样保留
    - 目标段里没有这个键时，插到该段末尾
    - 整个文件都没有这个段时，追加一个新段
    """
    lines = text.splitlines(keepends=True)
    want = '%s = "%s"' % (key, _toml_escape(value))

    cur = None
    sec_head = -1        # 段头所在行号
    sec_last = -1        # 段内最后一个非空行号
    key_at = -1          # 待替换的键所在行号
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            cur = s[1:-1].strip()
            if cur == section and sec_head < 0:
                sec_head = i
            continue
        if cur != section:
            continue
        body, _ending = _split_line_ending(line)
        if body.strip():
            sec_last = i
        if key_at < 0 and re.match(r"^\s*" + re.escape(key) + r"\s*=", body):
            key_at = i

    if key_at >= 0:
        body, ending = _split_line_ending(lines[key_at])
        # 保留原来的缩进（TOML 语义无影响，但改完不至于突兀）
        indent = body[:len(body) - len(body.lstrip())]
        lines[key_at] = indent + want + ending
        return "".join(lines)

    if sec_head >= 0:
        at = (sec_last if sec_last >= 0 else sec_head) + 1
        # 沿用原文件的行尾符，别把 CRLF 文件写成混合行尾
        ending = "\r\n" if "\r\n" in text else "\n"
        lines.insert(at, want + ending)
        return "".join(lines)

    # 文件里压根没有这个段 → 追加一个新段
    tail = "" if (not text or text.endswith("\n")) else "\n"
    return text + tail + "\n[%s]\n%s\n" % (section, want)


# 配置备份最多保留几个（每次启动续期都会落一个备份，不清理会越堆越多）
CONFIG_BACKUP_KEEP = 5


def _prune_config_backups(path: Path, keep: int = CONFIG_BACKUP_KEEP) -> None:
    """只保留最近 keep 个配置备份，多余的删掉。

    每次启动都会续期并写回 config.toml，不清理的话一年能堆几百个 .bak 文件。
    """
    try:
        backups = sorted(path.parent.glob("%s.bak-*" % path.name),
                         key=lambda p: p.stat().st_mtime,
                         reverse=True)
    except OSError:
        return
    for old in backups[keep:]:
        try:
            old.unlink()
        except OSError:
            pass


def _write_config_preserving(path: Path, updates: dict, section: str = "api") -> None:
    """保留式写回 TOML 配置：只改指定段里的这几个键，其余内容原样保留。

    写之前先备份成 <文件名>.bak-YYYYMMDD-HHMMSS，
    再写临时文件 + os.replace 原子替换，中途失败不会留下半截文件。
    """
    with open(path, "r", encoding="utf-8", newline="") as f:
        original = f.read()

    new_text = original
    for key, value in updates.items():
        new_text = _replace_toml_key(new_text, section, key, value)
    if new_text == original:
        return

    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup = path.with_name("%s.bak-%s" % (path.name, stamp))
    shutil.copy2(path, backup)

    tmp = path.with_name("%s.tmp-%s" % (path.name, stamp))
    try:
        with open(tmp, "w", encoding="utf-8", newline="") as f:
            f.write(new_text)
        os.replace(tmp, path)
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise
    # 写成功了才清理旧备份：只留最近几个，别让目录被 .bak 淹没
    _prune_config_backups(path)


def _short_reason(message: str, limit: int = 40) -> str:
    """把一句失败原因压短，给状态栏用。"""
    msg = " ".join(str(message or "").split())
    if len(msg) > limit:
        msg = msg[:limit] + "…"
    return msg or "未知原因"


def _font(size: int, weight: QFont.Weight = QFont.Normal) -> QFont:
    """构造无衬线字体（中文 + 英文 fallback）"""
    f = QFont()
    f.setStyleHint(QFont.SansSerif)
    f.setFamilies(["Microsoft YaHei", "Segoe UI", "Arial"])
    f.setPixelSize(size)
    f.setWeight(weight)
    # 开启 ClearType 风格的字体抗锯齿提示
    f.setStyleStrategy(QFont.PreferAntialias)
    return f


class Bar(QWidget):
    """进度条：粗、亮、带渐变 + 高光（游戏加加风）"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._pct = 0.0
        self.setFixedHeight(20)  # 18→20
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_pct(self, p: float):
        self._pct = max(0.0, min(100.0, p))
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()

        # 背景（深蓝紫渐变）
        bg_grad = QLinearGradient(0, 0, 0, h)
        bg_grad.setColorAt(0.0, QColor(0x1A, 0x22, 0x36, 0xC0))
        bg_grad.setColorAt(1.0, QColor(0x0A, 0x12, 0x22, 0xC0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(bg_grad))
        p.drawRoundedRect(0, 0, w, h, 9, 9)

        # 填充
        fill = int(w * self._pct / 100.0)
        if fill > 1:
            grad = _gradient(self._pct)
            grad.setFinalStop(fill, 0)
            p.setBrush(QBrush(grad))
            p.drawRoundedRect(0, 0, fill, h, 9, 9)

            # 顶部高光
            hl = QLinearGradient(0, 0, 0, h)
            hl.setColorAt(0.0, QColor(255, 255, 255, 90))
            hl.setColorAt(0.5, QColor(255, 255, 255, 0))
            p.setBrush(QBrush(hl))
            p.drawRoundedRect(0, 0, fill, h, 9, 9)


class Card(QWidget):
    """单段用量横排卡片（游戏加加新版风）：
    ┌──────────────────────────────────────┐
    │  5 小时                       35%     │  ← 标题 + 百分比
    │  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━    │  ← 进度条（独立）
    │  重置 08-04 00:00        剩 1h 48m   │  ← 数据行
    └──────────────────────────────────────┘
    """
    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        # 不设固定高度，让 layout 自然撑开
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 4, 0, 4)  # 上下留 4px 让卡片有呼吸
        outer.setSpacing(8)

        # 顶行：标题（左）+ 百分比（右）
        top = QHBoxLayout()
        top.setSpacing(8)

        self.title_lbl = QLabel(title)
        self.title_lbl.setFont(_font(15, QFont.Bold))  # 14→15 +1
        self.title_lbl.setStyleSheet(f"color: {TEXT_MAIN}; background: transparent; letter-spacing: 1px;")
        _add_text_shadow(self.title_lbl)
        top.addWidget(self.title_lbl)
        top.addStretch(1)

        self.pct_lbl = QLabel("0%")
        self.pct_lbl.setFont(_font(17, QFont.Bold))  # 15→17 +2
        self.pct_lbl.setStyleSheet(f"color: {BRAND_BRIGHT}; background: transparent;")
        self.pct_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        _add_text_shadow(self.pct_lbl)
        top.addWidget(self.pct_lbl)

        outer.addLayout(top)

        # 进度条（独立整行）
        self.bar = Bar()
        outer.addWidget(self.bar)

        # 数据行：左 重置时间  右 倒计时（游戏加加风：字号大 + 等宽对齐）
        data = QHBoxLayout()
        data.setSpacing(8)
        self.reset_lbl = QLabel("重置 --")
        self.reset_lbl.setFont(_font(13))  # 11→13 +2
        self.reset_lbl.setStyleSheet(f"color: {TEXT_LABEL}; background: transparent;")
        _add_text_shadow(self.reset_lbl)
        data.addWidget(self.reset_lbl)
        data.addStretch(1)
        self.count_lbl = QLabel("--")
        self.count_lbl.setFont(_font(13, QFont.Bold))  # 11→13 +2 + Bold
        self.count_lbl.setStyleSheet(f"color: {TEXT_MAIN}; background: transparent;")  # 白色更醒目
        self.count_lbl.setAlignment(Qt.AlignRight)
        _add_text_shadow(self.count_lbl)
        data.addWidget(self.count_lbl)
        outer.addLayout(data)

        # 卡片无独立背景（融入主面板）
        self.setStyleSheet("background-color: transparent; border: none;")

    def update_data(self, percent: float, remaining: int, reset_at: str, error: str | None = None):
        if error:
            self.pct_lbl.setText("×")
            self.pct_lbl.setStyleSheet(f"color: {DANGER}; background: transparent; font-size: 17px; font-weight: bold;")
            self.count_lbl.setText(error[:14])
            self.count_lbl.setStyleSheet(f"color: {DANGER}; background: transparent;")
            self.reset_lbl.setText("请检查配置")
            self.reset_lbl.setStyleSheet(f"color: {TEXT_LABEL}; background: transparent;")
            self.bar.set_pct(0)
            return

        self.pct_lbl.setText(f"{percent:.0f}%")
        color = _percent_color(percent)
        self.pct_lbl.setStyleSheet(f"color: {color}; background: transparent; font-size: 17px; font-weight: bold;")
        self.count_lbl.setText(f"剩 {format_remaining(remaining)}")
        self.count_lbl.setStyleSheet(f"color: {TEXT_MAIN}; background: transparent;")
        self.reset_lbl.setText(f"重置 {reset_at}")
        self.reset_lbl.setStyleSheet(f"color: {TEXT_LABEL}; background: transparent;")
        self.bar.set_pct(percent)

    def show_placeholder(self):
        """未配置时显示占位符"""
        self.pct_lbl.setText("--")
        self.pct_lbl.setStyleSheet(f"color: {TEXT_FAINT}; background: transparent; font-size: 17px; font-weight: bold;")
        self.count_lbl.setText("--")
        self.count_lbl.setStyleSheet(f"color: {TEXT_FAINT}; background: transparent;")
        self.reset_lbl.setText("待配置")
        self.reset_lbl.setStyleSheet(f"color: {TEXT_FAINT}; background: transparent;")
        self.bar.set_pct(0)


class Monitor(QWidget):
    def __init__(self, cfg: dict):
        super().__init__()
        self._cfg = cfg
        self._drag_pos: QPoint | None = None
        self._countdown = {"5h": 0, "week": 0}

        # ---- 续期 / 刷新的防重入与竞态控制 ----
        self._gen = 0                  # 配置或 token 变化后自增，旧 worker 的迟到结果作废
        self._refreshing = False       # 刷新进行中标志
        self._renewing = False         # 续期进行中标志
        self._renew_block_until = 0.0  # 自动续期失败后的冷却截止时间（monotonic）
        self._auth_renew_count = 0     # 本轮因 token 失效触发过几次自动续期（只允许一次）
        self._renew_status_text = ""   # 最近一次续期的提示语
        self._renew_status_hold = 0.0  # 该提示保留到什么时候（monotonic）
        self._status_detail = ""       # 状态补充说明（进 tooltip，不占状态栏文字）

        # 回传通道必须在 UI 线程创建（Qt 靠它把后台线程的结果排队回主线程）
        self._renew_bridge = _RenewBridge(self._on_renew_result)
        self._renew_bridge.result.connect(self._renew_bridge._deliver)
        self._refresh_bridge = _RefreshBridge(self._on_refresh_result)
        self._refresh_bridge.result.connect(self._refresh_bridge._deliver)
        # 默认：钉死位置（鼠标穿透、不响应点击）；托盘取消「钉死位置」勾选后才可拖
        self._on_top = False           # 默认不置顶（置底）
        self._locked = True            # 默认钉死位置（鼠标穿透）

        self.setWindowTitle("MiniMax 用量")
        # 默认：置底（仅高于桌面）+ 可拖（不穿透）
        self._apply_top_flag(False, True)
        # 半透明背景（关键：WA_TranslucentBackground）
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet(f"background-color: transparent;")
        self.setFixedSize(360, 260)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 14, 20, 14)
        outer.setSpacing(8)
        # 顶栏：只保留品牌标 + 连接状态（极简风格）
        top = QHBoxLayout()
        top.setSpacing(8)

        brand = QLabel("MiniMax 用量")
        brand.setFont(_font(15, QFont.Bold))  # 13→15 +2
        brand.setStyleSheet(f"color: {TEXT_MAIN}; background: transparent; letter-spacing: 2px;")
        _add_text_shadow(brand)
        top.addWidget(brand, 0, Qt.AlignVCenter)

        # 时间（24 小时制，居中，HH:mm）
        self.time_lbl = QLabel("--:--")
        self.time_lbl.setFont(_font(22, QFont.Bold))  # 比 brand (15) 大约 47%，主视觉锚点
        self.time_lbl.setStyleSheet(f"color: {BRAND_BRIGHT}; background: transparent; letter-spacing: 1px;")
        self.time_lbl.setAlignment(Qt.AlignCenter)
        self.time_lbl.setMinimumWidth(108)  # 22px 下 HH:mm 实际 ~100px，留点余量防抖
        _add_text_shadow(self.time_lbl)
        top.addWidget(self.time_lbl, 0, Qt.AlignVCenter)
        top.addStretch(1)

        # 右上角：到期时间（上行标签 + 下行日期两行，整块高度与中间时钟一致）
        self.status_box = QWidget()
        sb = QVBoxLayout(self.status_box)
        sb.setContentsMargins(0, 0, 0, 0)
        sb.setSpacing(0)
        self.status_cap_lbl = QLabel("cookie到期时间")
        self.status_cap_lbl.setFont(_font(9))
        self.status_cap_lbl.setStyleSheet(f"color: {TEXT_LABEL}; background: transparent;")
        self.status_cap_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.status_lbl = QLabel("--")
        self.status_lbl.setFont(_font(14, QFont.Bold))
        self.status_lbl.setStyleSheet(f"color: {BRAND_BRIGHT}; background: transparent;")
        self.status_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        _add_text_shadow(self.status_lbl)
        sb.addWidget(self.status_cap_lbl)
        sb.addWidget(self.status_lbl)
        top.addWidget(self.status_box, 0, Qt.AlignVCenter)
        self._update_token_tooltip()

        outer.addLayout(top)

        # 分隔线（顶栏和卡片之间）— 已去掉（参考游戏加加新版无此分隔）

        # 卡片（无独立卡片，融入主面板，靠分隔线分开）
        self.card_5h = Card("5 小时")
        self.card_week = Card("本周")
        outer.addWidget(self.card_5h)

        # 卡片之间细分割线
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet(f"background-color: rgba(255, 255, 255, 15); border: none;")
        sep.setFixedHeight(1)
        outer.addWidget(sep)

        outer.addWidget(self.card_week)

        # 定时器
        self._refresh_timer = QTimer(self)
        self._refresh_timer.timeout.connect(self._do_refresh)
        sec = max(30, int(cfg.get("ui", {}).get("refresh_seconds", 60)))
        self._refresh_timer.start(sec * 1000)

        self._tick_timer = QTimer(self)
        self._tick_timer.timeout.connect(self._tick)
        self._tick_timer.start(1000)
        # 立即刷新一次时钟，避免启动后第 1 秒显示 "--:--"
        self._tick()

        self._apply_pos(cfg.get("ui", {}).get("position", "top-right"))
        QTimer.singleShot(200, self._do_refresh)
        # 启动时无条件续期一次（主人拍板）：请求走后台线程，绝不阻塞启动
        QTimer.singleShot(0, self._renew_startup)

    def _apply_pos(self, pos: str):
        # 用整个虚拟桌面（多屏并集），不是主屏
        screen = QApplication.primaryScreen().virtualGeometry()
        m = 24
        w, h = self.width(), self.height()
        # 优先用记忆的位置
        saved = self._load_pos()
        if saved:
            x, y = saved
            # 校验位置在虚拟桌面范围内（允许超出 50px 容忍度，防止标题栏拖出屏外）
            vw, vh = screen.width(), screen.height()
            if -50 <= x <= vw + 50 - w and -50 <= y <= vh + 50 - h:
                self.move(x, y)
                return
        # fallback: 按 position 配置计算（用主屏）
        pscreen = QApplication.primaryScreen().geometry()
        if pos == "top-left":
            x, y = m, m
        elif pos == "bottom-right":
            x, y = pscreen.width() - w - m, pscreen.height() - h - m
        elif pos == "bottom-left":
            x, y = m, pscreen.height() - h - m
        else:
            x, y = pscreen.width() - w - m, m
        self.move(x, y)

    def _load_pos(self):
        if not STATE_FILE.exists():
            return None
        try:
            import json
            data = json.loads(STATE_FILE.read_text(encoding='utf-8'))
            return int(data.get('x', -1)), int(data.get('y', -1))
        except (OSError, ValueError, KeyError):
            return None

    def _save_pos(self):
        try:
            import json
            STATE_DIR.mkdir(parents=True, exist_ok=True)
            data = {'x': self.x(), 'y': self.y()}
            STATE_FILE.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        except OSError:
            pass

    def paintEvent(self, _):
        """画玻璃感深蓝紫背景"""
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()

        # 垂直渐变（游戏加加深蓝紫）
        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0.0, QColor(BG_TOP))
        grad.setColorAt(1.0, QColor(BG_BOTTOM))
        p.setBrush(QBrush(grad))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(self.rect(), 14, 14)

        # 顶部高光（玻璃感）
        hl = QLinearGradient(0, 0, 0, 40)
        hl.setColorAt(0.0, QColor(255, 255, 255, 25))
        hl.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setBrush(QBrush(hl))
        p.drawRoundedRect(0, 0, w, 40, 14, 14)

        # 内描边（玻璃边）
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 30), 1))
        p.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 14, 14)

    def moveEvent(self, e):
        super().moveEvent(e)
        self._save_pos()

    def mousePressEvent(self, e):
        # _locked=True=钉死不能拖；_locked=False=可拖
        if self._locked:
            return
        if e.button() == Qt.LeftButton:
            self._drag_pos = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._locked:
            return
        if self._drag_pos is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, e):
        self._drag_pos = None

    def _toggle_top(self):
        """切换置顶/置底（保留供托盘菜单调用）"""
        self._on_top = not self._on_top
        transparent = not self._locked
        self._apply_top_flag(self._on_top, transparent)
        # 同步菜单勾选状态
        if hasattr(self, '_top_action'):
            self._top_action.setChecked(self._on_top)
        self.show()

    def _apply_top_flag(self, on_top: bool, transparent: bool = False):
        """应用置顶/置底 + 穿透 flag"""
        base = Qt.FramelessWindowHint | Qt.Tool
        if on_top:
            flags = base | Qt.WindowStaysOnTopHint
        else:
            flags = base | Qt.WindowStaysOnBottomHint
        if transparent:
            flags |= Qt.WindowTransparentForInput
        self.setWindowFlags(flags)

    def _show_unlocked_hint(self):
        """穿透模式下弹提示"""
        from PySide6.QtWidgets import QMessageBox
        QTimer.singleShot(150, lambda: QMessageBox.information(
            self, "已切换",
            "鼠标点击现在会穿透悬浮窗（不能拖、不能点）。\n\n恢复方法：右键托盘 → 锁定/解锁"
        ))

    def _toggle_lock(self):
        """切换可拖/不可拖
        未勾（默认）：可拖（不响应穿透）
        勾：钉死（不能拖，鼠标穿透）
        """
        # _locked 重新定义：True=钉死不可拖
        self._locked = not self._locked
        # _locked=True 时鼠标穿透（钉死）；_locked=False 时响应点击
        transparent = self._locked
        self._apply_top_flag(self._on_top, transparent)
        # 同步菜单勾选状态
        if hasattr(self, '_lock_action'):
            self._lock_action.setChecked(self._locked)
        self.show()

    def _do_refresh(self):
        """拉一次用量。网络请求放后台线程，UI 线程只负责更新控件。"""
        if self._refreshing:
            # 上一次刷新还没回来，不重复发起
            return
        api = self._cfg.get("api", {})
        # 实测：remains_percent 只有 _token 是必需的，group_id 缺省即可
        token = api.get("token", "")
        if not token or token.startswith("PASTE_"):
            # 未配置：显示占位符，不调 API
            self.card_5h.show_placeholder()
            self.card_week.show_placeholder()
            self._set_status("未配置 token", WARN)
            return

        # 刷新进行中：橘色；刷完由 _on_refresh_result 切回蓝色。
        # 但续期提示还在保留期内时不要覆盖它（否则续期成功的蓝色会被刷成橘色）
        if not (self._renew_status_text and time.monotonic() < self._renew_status_hold):
            self._set_status("刷新中…", WARN)
        self._refreshing = True
        worker = _RefreshWorker(token, api.get("group_id", ""),
                                self._gen, self._refresh_bridge)
        self._refresh_worker = worker
        QThreadPool.globalInstance().start(worker)

    def _on_refresh_result(self, generation: int, ok: bool, payload: dict):
        """后台线程拉完用量后回到 UI 线程：只更新控件，不再做网络请求。"""
        if generation != self._gen:
            # 配置 / token 已变，这批结果是旧的，直接丢弃
            return
        self._refreshing = False
        if ok:
            raw = payload.get("raw") or {}
            p = parse_usage(raw)
            self._countdown["5h"] = p["5h"]["remaining_seconds"]
            self._countdown["week"] = p["week"]["remaining_seconds"]
            self.card_5h.update_data(p["5h"]["used_percent"], p["5h"]["remaining_seconds"], p["5h"]["reset_at_str"])
            self.card_week.update_data(p["week"]["used_percent"], p["week"]["remaining_seconds"], p["week"]["reset_at_str"])
            # token 还能用，这一轮的续期额度重置
            self._auth_renew_count = 0
            self._set_status_keep_renew("已连接", BRAND_BRIGHT)
            return

        msg = str(payload.get("error") or "未知错误")
        if payload.get("auth_error"):
            # token 失效：自动续期一次，然后用新 token 重试拉取
            self._handle_auth_error()
            return
        self._show_usage_error(msg)

    def _handle_auth_error(self):
        """拉用量时 token 失效：自动续期一次（只续一次，避免死循环）。"""
        if self._auth_renew_count >= 1:
            # 本轮已经续过一次，不再连打接口
            self._show_usage_error("token 失效，续期后仍拉不到用量")
            return
        if self._renewing:
            # 已经有续期在跑，等它结束（续期成功会自动重拉用量）
            self._set_status("token 失效，等待续期…", WARN)
            return
        if not self._start_renew(manual=False):
            # 冷却期内 / 没有可用 token：不再自动触发
            self._show_usage_error("token 失效，自动续期暂不可用")
            return
        self._auth_renew_count += 1
        self._set_status("token 失效，正在续期…", WARN)

    def _show_usage_error(self, msg: str):
        """拉取失败：卡片显示错误，状态栏显示未连接。"""
        # 倒计时一并清零：否则 _tick 会继续拿旧值覆盖错误文案，
        # 出现「×」和「剩 59m」自相矛盾的画面
        self._countdown["5h"] = 0
        self._countdown["week"] = 0
        self.card_5h.update_data(0, 0, "", error=msg)
        self.card_week.update_data(0, 0, "", error=msg)
        self._set_status("未连接", DANGER)

    # ---------- 状态栏 ----------
    def _expiry_text(self) -> str:
        """token 到期日期（MM-DD），右上角显示这个。"""
        full = token_expire_str(self._cfg.get("api", {}).get("token", ""))
        if not full or full == "未知":
            return "--"
        return full[5:10]

    def _show_expiry(self, color: str = TEXT_DIM):
        """右上角常驻显示 token 到期时间。

        上行「到期时间」是标签，下行是日期；颜色表示状态（蓝=正常 / 红=异常 /
        橙=进行中），补充说明（已连接、续期失败原因等）一律进 tooltip。
        """
        token = self._cfg.get("api", {}).get("token", "")
        if not token or token.startswith("PASTE_"):
            self.status_cap_lbl.setText("cookie到期时间")
            self.status_lbl.setText("--")
            self.status_lbl.setStyleSheet("color: %s; background: transparent;" % TEXT_FAINT)
            self.status_box.setToolTip("还没填 _token，右键托盘 → 设置")
            return
        self.status_cap_lbl.setText("cookie到期时间")
        self.status_lbl.setText(self._expiry_text())
        self.status_lbl.setStyleSheet("color: %s; background: transparent;" % color)
        tip = "token 有效期至 %s" % token_expire_str(token)
        if self._status_detail:
            tip = self._status_detail + "｜" + tip
        self.status_box.setToolTip(tip)

    def _set_status(self, text: str, color: str = TEXT_DIM):
        """更新状态：文字恒为 token 到期时间，text 作为补充说明进 tooltip。"""
        self._status_detail = text
        self._show_expiry(color)

    def _set_renew_status(self, text: str, color: str, permanent: bool = False):
        """更新续期提示：成功保留 60 秒，失败一直保留到下次续期尝试。"""
        self._renew_status_text = text
        self._renew_status_hold = (float("inf") if permanent
                                   else time.monotonic() + RENEW_STATUS_HOLD_SECONDS)
        self._set_status(text, color)

    def _clear_renew_status(self):
        """清掉续期提示（新的续期尝试开始时）。"""
        self._renew_status_text = ""
        self._renew_status_hold = 0.0

    def _set_status_keep_renew(self, text: str, color: str):
        """刷新成功时用这个：续期提示还在保留期内就不覆盖它。"""
        if self._renew_status_text and time.monotonic() < self._renew_status_hold:
            return
        self._renew_status_text = ""
        self._set_status(text, color)

    def _update_token_tooltip(self):
        """token 换了之后刷新状态栏（到期时间跟着变）。"""
        self._show_expiry()

    # ---------- token 续期 ----------
    def _renew_startup(self):
        """启动时无条件续期一次（自动触发，失败会进冷却）。"""
        self._start_renew(manual=False)

    def _renew_manual(self):
        """托盘「立即续期」：手动触发，不受自动续期的冷却限制。"""
        self._start_renew(manual=True)

    def _start_renew(self, manual: bool = False) -> bool:
        """发起一次 token 续期。返回是否真的发起了。"""
        if self._renewing:
            # 续期还没结束，不重复发起
            if manual:
                self._set_status("续期中…", WARN)
            return False
        if not manual and time.monotonic() < self._renew_block_until:
            # 自动续期失败后的冷却期内，不再自动打接口
            return False
        token = self._cfg.get("api", {}).get("token", "")
        if not token or token.startswith("PASTE_"):
            return False

        self._renewing = True
        self._clear_renew_status()
        if manual:
            self._set_status("续期中…", WARN)
        worker = _RenewWorker(token, self._gen, self._renew_bridge, manual=manual)
        self._renew_worker = worker
        QThreadPool.globalInstance().start(worker)
        return True

    def _on_renew_result(self, generation: int, ok: bool, new_token: str, message: str,
                        manual: bool = False):
        """续期结果回到 UI 线程：写回配置、更新状态、必要时重拉用量。"""
        self._renewing = False
        if generation != self._gen:
            # 期间配置已被改掉，这个结果作废
            return
        if not ok:
            # 续期失败：只提示，不动已有数据展示，界面不崩
            msg = _short_reason(message)
            # message 自带"续期失败："前缀，去掉重复的一段
            for prefix in ("续期失败：", "续期失败:", "网络异常：", "网络异常:"):
                if msg.startswith(prefix):
                    msg = msg[len(prefix):].lstrip("：: ")
                    break
            self._set_renew_status("续期失败：%s" % msg, DANGER, permanent=True)
            # 自动续期失败 → 5 分钟内不再自动触发；
            # 手动失败不该顺带压制自动续期（手动是主人显式要求，得能马上自动恢复）
            if not manual:
                self._renew_block_until = time.monotonic() + RENEW_BACKOFF_SECONDS
            # 失败不占用续期额度：冷却期过后允许再自动重试一次
            self._auth_renew_count = 0
            return

        if self._save_new_token(new_token):
            self._set_renew_status("续期成功", BRAND_BRIGHT)
        else:
            self._set_renew_status("续期成功，但配置写回失败", WARN)

        # token 变了：旧 worker 的结果作废，重新拉一次用量
        self._gen += 1
        self._refreshing = False
        QTimer.singleShot(0, self._do_refresh)

    def _save_new_token(self, new_token: str) -> bool:
        """把新 token 写回 config.toml（备份 + 原子替换 + 保留式改写）。

        写回成功后同步更新内存配置。返回是否写回成功。"""
        if not new_token:
            return False
        try:
            _write_config_preserving(CONFIG_PATH, {"token": new_token}, section="api")
        except (OSError, UnicodeError) as e:
            print("[warn] 续期成功但写回 config.toml 失败: %s" % e, file=sys.stderr)
            return False
        self._cfg.setdefault("api", {})["token"] = new_token
        self._update_token_tooltip()
        return True

    def _show_settings(self):
        """打开设置对话框：让用户填三个 token，写回 config.toml"""
        from PySide6.QtWidgets import (QDialog, QVBoxLayout as QVL, QFormLayout,
                                       QLineEdit, QDialogButtonBox, QPushButton)

        # 用 self 作 parent，避免模态对话框的首次延迟问题
        dlg = QDialog(self)
        dlg.setWindowTitle("MiniMax 设置")
        dlg.setWindowModality(Qt.ApplicationModal)
        dlg.setMinimumWidth(520)
        layout = QVL(dlg)

        form = QFormLayout()
        api = self._cfg.get("api", {})
        ed_token = QLineEdit(api.get("token", ""))
        ed_token.setEchoMode(QLineEdit.Password)
        ed_token.setPlaceholderText("必填")
        form.addRow("_token:", ed_token)

        ed_group = QLineEdit(api.get("group_id", ""))
        ed_group.setPlaceholderText("可留空")
        form.addRow("minimax_group_id_v2 (可选):", ed_group)
        layout.addLayout(form)

        # --- 连接测试行：按钮 + 行内结果（不弹模态框，不打断输入） ---
        test_row = QHBoxLayout()
        test_row.setSpacing(8)
        btn_test = QPushButton("连接测试")
        btn_test.setFixedWidth(100)
        lbl_test = QLabel("")
        lbl_test.setFont(_font(12))
        lbl_test.setWordWrap(True)
        lbl_test.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        lbl_test.setStyleSheet("color: #6B7280; background: transparent;")
        test_row.addWidget(btn_test)
        test_row.addWidget(lbl_test, 1)
        layout.addLayout(test_row)

        btn = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btn.accepted.connect(dlg.accept)
        btn.rejected.connect(dlg.reject)
        layout.addWidget(btn)

        # --- 测试逻辑 ---
        alive = {"v": True}
        dlg.finished.connect(lambda: alive.__setitem__("v", False))

        def show_result(ok: bool, msg: str):
            if not alive["v"]:
                return
            btn_test.setEnabled(True)
            btn_test.setText("连接测试")
            lbl_test.setStyleSheet(
                f"color: {'#1E7F37' if ok else '#C5221F'}; background: transparent;")
            short = msg if len(msg) <= 90 else msg[:90] + "…"
            lbl_test.setText(("✓ " if ok else "✗ ") + short)
            lbl_test.setToolTip(msg)

        bridge = _TestBridge(show_result)
        bridge.result.connect(bridge._deliver)
        dlg._test_bridge = bridge     # 挂到对话框上，避免被 GC

        def do_test():
            btn_test.setEnabled(False)
            btn_test.setText("测试中…")
            lbl_test.setStyleSheet("color: #6B7280; background: transparent;")
            lbl_test.setText("正在连接 minimaxi.com …")
            worker = _TestWorker(ed_token.text().strip(),
                                 ed_group.text().strip(),
                                 bridge)
            dlg._test_worker = worker
            QThreadPool.globalInstance().start(worker)

        btn_test.clicked.connect(do_test)

        # 用 self 作 parent + open() 异步弹窗，避免首次模态延迟
        def on_finished(result_code):
            if result_code != QDialog.Accepted:
                return
            new_token = ed_token.text().strip()
            new_group = ed_group.text().strip()
            # 保留式写回 config.toml：只改 [api] 段的 token / group_id 两行，
            # 其它段、注释、空行原样保留（不再整体重写整个文件）
            try:
                _write_config_preserving(CONFIG_PATH,
                                         {"token": new_token, "group_id": new_group},
                                         section="api")
            except (OSError, UnicodeError) as e:
                from PySide6.QtWidgets import QMessageBox
                QMessageBox.critical(self, "保存失败", f"无法写入 config.toml：{e}")
                return
            # 同步内存配置（只改这两个键，其它键保留）
            api_cfg = self._cfg.setdefault("api", {})
            api_cfg["token"] = new_token
            api_cfg["group_id"] = new_group
            self._gen += 1              # 配置变了，旧 worker 的结果作废
            self._refreshing = False
            self._clear_renew_status()
            self._update_token_tooltip()
            self._set_status("配置已更新", BRAND_BRIGHT)
            self._do_refresh()

        dlg.finished.connect(on_finished)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()


    def _tick(self):
        # 顶栏时钟（24h，HH:mm）
        self.time_lbl.setText(QDateTime.currentDateTime().toString("HH:mm"))
        for k, card in (("5h", self.card_5h), ("week", self.card_week)):
            if self._countdown[k] > 0:
                self._countdown[k] -= 1
                card.count_lbl.setText(f"剩 {format_remaining(self._countdown[k])}")


def _make_icon():
    """应用/托盘图标：优先用 assets/tray_icon.png，缺失时退回蓝色方块。
    一次性塞进多档尺寸，让 Windows 在不同缩放比下都取到合适的那张。"""
    from PySide6.QtGui import QIcon, QPixmap

    icon = QIcon()
    if ICON_PATH.exists():
        pm = QPixmap(str(ICON_PATH))
        if not pm.isNull():
            for s in (16, 20, 24, 32, 48, 64, 128, 256):
                icon.addPixmap(
                    pm.scaled(s, s, Qt.KeepAspectRatio, Qt.SmoothTransformation),
                    QIcon.Normal, QIcon.Off)
            return icon

    pix = QPixmap(16, 16)
    pix.fill(QColor(BRAND_BRIGHT))
    return QIcon(pix)


def main():
    import os, atexit
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    cfg = _load_config()
    if not cfg:
        print(f"[!] config.toml not found at {CONFIG_PATH}", file=sys.stderr)
        return 1

    # 写 PID 文件
    try:
        PID_FILE.write_text(str(os.getpid()), encoding='utf-8')
        atexit.register(lambda: PID_FILE.exists() and PID_FILE.unlink())
    except OSError as e:
        print(f"[warn] failed to write PID file: {e}", file=sys.stderr)

    win = Monitor(cfg)
    win.setWindowIcon(_make_icon())
    win.show()

    tray = QSystemTrayIcon(app)
    tray.setIcon(_make_icon())
    menu = QMenu()
    a1 = menu.addAction("立即刷新")
    a1.triggered.connect(win._do_refresh)
    a2 = menu.addAction("立即续期")
    a2.triggered.connect(win._renew_manual)
    menu.addSeparator()

    # 锁定（钉死不可拖，带勾选状态）
    a_lock = menu.addAction("钉死位置")
    a_lock.setCheckable(True)
    a_lock.setChecked(win._locked)  # 默认 True (钉死)
    a_lock.triggered.connect(win._toggle_lock)
    win._lock_action = a_lock  # 状态变化时更新勾选

    # 置顶切换（带勾选状态）
    a_top = menu.addAction("置顶")
    a_top.setCheckable(True)
    a_top.setChecked(win._on_top)
    a_top.triggered.connect(win._toggle_top)
    win._top_action = a_top

    menu.addSeparator()
    a4 = menu.addAction("设置")
    a4.triggered.connect(win._show_settings)
    menu.addSeparator()
    a5 = menu.addAction("退出")
    a5.triggered.connect(app.quit)
    tray.setContextMenu(menu)
    tray.activated.connect(lambda r: win.show() if r == QSystemTrayIcon.Trigger else None)
    tray.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())