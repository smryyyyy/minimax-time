"""MiniMax 用量监控悬浮窗 - v2 简化版
- 字体稳（系统默认 sans，不依赖衬线）
- 进度条粗（12px）
- 错误状态大字明显
- 窗口高度够（220）
"""
from __future__ import annotations

import sys
import tomllib
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QPoint
from PySide6.QtGui import QColor, QFont, QPainter, QLinearGradient, QBrush, QPen
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QSystemTrayIcon, QMenu, QSizePolicy, QFrame
)

from minimax_api import fetch_usage, parse_usage, format_remaining, FetchError


HERE = Path(__file__).parent
CONFIG_PATH = HERE / "config.toml"
PID_FILE = HERE / "monitor.pid"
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


def _load_config() -> dict:
    if not CONFIG_PATH.exists():
        return {}
    with CONFIG_PATH.open("rb") as f:
        return tomllib.load(f)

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
        # 主人要求：默认可拖（不穿透），锁定后钉死不可拖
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
        top.addWidget(brand)
        top.addStretch(1)

        self.status_lbl = QLabel("● 加载中")
        self.status_lbl.setFont(_font(13))  # 12→13 +1
        self.status_lbl.setStyleSheet(f"color: {TEXT_DIM}; background: transparent;")
        self.status_lbl.setAlignment(Qt.AlignRight)
        _add_text_shadow(self.status_lbl)
        top.addWidget(self.status_lbl)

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

        self._apply_pos(cfg.get("ui", {}).get("position", "top-right"))
        QTimer.singleShot(200, self._do_refresh)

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
        api = self._cfg.get("api", {})
        # 检查是否未配置（PASTE_ 占位符或空值）
        token = api.get("token", "")
        if not token or token.startswith("PASTE_") or not api.get("session") or api.get("session", "").startswith("PASTE_"):
            # 未配置：显示占位符，不调 API
            self.card_5h.show_placeholder()
            self.card_week.show_placeholder()
            self.status_lbl.setText("● 待配置")
            self.status_lbl.setStyleSheet(f"color: {WARN}; background: transparent;")
            return

        try:
            raw = fetch_usage(api.get("token", ""), api.get("session", ""), api.get("group_id", ""))
            p = parse_usage(raw)
            self._countdown["5h"] = p["5h"]["remaining_seconds"]
            self._countdown["week"] = p["week"]["remaining_seconds"]
            self.card_5h.update_data(p["5h"]["used_percent"], p["5h"]["remaining_seconds"], p["5h"]["reset_at_str"])
            self.card_week.update_data(p["week"]["used_percent"], p["week"]["remaining_seconds"], p["week"]["reset_at_str"])
            self.status_lbl.setText("● 已连接")
            self.status_lbl.setStyleSheet(f"color: {BRAND_BRIGHT}; background: transparent;")
        except FetchError as e:
            msg = str(e)
            self.card_5h.update_data(0, 0, "", error=msg)
            self.card_week.update_data(0, 0, "", error=msg)
            self.status_lbl.setText("● 未连接")
            self.status_lbl.setStyleSheet(f"color: {DANGER}; background: transparent;")

    def _show_settings(self):
        """打开设置对话框：让用户填三个 token，写回 config.toml"""
        from PySide6.QtWidgets import QDialog, QVBoxLayout as QVL, QFormLayout, QLineEdit, QDialogButtonBox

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
        ed_token.setPlaceholderText("待填写")
        form.addRow("_token:", ed_token)

        ed_session = QLineEdit(api.get("session", ""))
        ed_session.setEchoMode(QLineEdit.Password)
        ed_session.setPlaceholderText("待填写")
        form.addRow("HERTZ-SESSION:", ed_session)

        ed_group = QLineEdit(api.get("group_id", ""))
        ed_group.setPlaceholderText("待填写")
        form.addRow("minimax_group_id_v2:", ed_group)
        layout.addLayout(form)

        btn = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btn.accepted.connect(dlg.accept)
        btn.rejected.connect(dlg.reject)
        layout.addWidget(btn)

        # 用 self 作 parent + open() 异步弹窗，避免首次模态延迟
        def on_finished(result_code):
            if result_code != QDialog.Accepted:
                return
            # 写回 config.toml（手写 TOML 避免依赖）
            new_cfg = dict(self._cfg)
            new_cfg["api"] = {
                "token": ed_token.text().strip(),
                "session": ed_session.text().strip(),
                "group_id": ed_group.text().strip(),
            }
            content = (
                "[api]\n"
                f"token = \"{new_cfg['api']['token']}\"\n"
                f"session = \"{new_cfg['api']['session']}\"\n"
                f"group_id = \"{new_cfg['api']['group_id']}\"\n"
                "\n[ui]\n"
                f"refresh_seconds = {new_cfg.get('ui', {}).get('refresh_seconds', 60)}\n"
            )
            try:
                CONFIG_PATH.write_text(content, encoding='utf-8')
                self._cfg = new_cfg
                self.status_lbl.setText("● 配置已更新")
                self.status_lbl.setStyleSheet(f"color: {BRAND_BRIGHT}; background: transparent;")
                self._do_refresh()
            except OSError as e:
                from PySide6.QtWidgets import QMessageBox
                QMessageBox.critical(self, "保存失败", f"无法写入 config.toml：{e}")

        dlg.finished.connect(on_finished)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()


    def _tick(self):
        for k, card in (("5h", self.card_5h), ("week", self.card_week)):
            if self._countdown[k] > 0:
                self._countdown[k] -= 1
                card.count_lbl.setText(f"剩 {format_remaining(self._countdown[k])}")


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
    win.show()

    tray = QSystemTrayIcon(app)
    from PySide6.QtGui import QIcon, QPixmap
    pix = QPixmap(16, 16)
    pix.fill(QColor(BRAND_BRIGHT))
    tray.setIcon(QIcon(pix))
    menu = QMenu()
    a1 = menu.addAction("立即刷新")
    a1.triggered.connect(win._do_refresh)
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