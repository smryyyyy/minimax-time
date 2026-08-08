<h1 align="center">MiniMax Time v1.0.0</h1>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.13+-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/PySide6-6.11-41CD52?style=flat-square&logo=qt&logoColor=white" alt="PySide6">
  <img src="https://img.shields.io/badge/Windows-0078D8?style=flat-square&logo=windows&logoColor=white" alt="Windows">
  <img src="https://img.shields.io/badge/License-MIT-green?style=flat-square" alt="MIT License">
</p>

<p align="center">
  Windows 桌面悬浮窗 — 实时显示 MiniMax 用量（5 小时限额 / 本周限额）。<br>
</p>

---

## 更新日志

### v1.0.0 修复与小优化

- **修复**：倒计时超过 24 小时正确进位到天（之前是 48h 才进位，导致 31h 显示成 "31h 9m" 而不是 "1D 7h 9m"）
- **修正**：天数单位改为大写 `D`（`6d 2h 37m` → `6D 2h 37m`），更醒目
- **变更**：默认状态改为钉死位置 + 不置顶（置底）；鼠标默认穿透到下方窗口，避免游戏/视频被浮窗拦截点击
- **新增**：游戏加加深蓝紫玻璃感面板（垂直渐变 + 顶部高光 + 内描边）
- **新增**：所有文字加黑色阴影（`QGraphicsDropShadowEffect`），深背景上更锐利清晰
- **新增**：设置对话框防首次点击延迟（用主窗口作 parent + `open()` 异步弹窗）
- **新增**：未配置时浮窗显示占位符（`--` / `待配置`），不调 API
- **新增**：钉死位置 / 置顶切换在托盘菜单中带勾选状态，可视化当前模式
- **优化**：字体抗锯齿（`QFont.PreferAntialias`）+ 文字阴影 + 加大字号（+2px）
- **优化**：进度条加粗到 18px + 渐变填充 + 顶部高光，更精致
- **重构**：Card 取消独立卡片框，融入主面板（参考游戏加加新版玻璃面板风格）
- **安全**：敏感信息脱敏（config.toml 占位符 `PASTE_...`，manage.ps1 用 PATH 查找 pythonw，不再硬编码 `D:\py\pythonw.exe`）

---

## 功能特点

- **悬浮窗**：游戏加加深蓝紫玻璃感面板，圆角 14px，半透明能看到桌面
- **5 小时限额**：实时百分比 + 渐变进度条 + 重置时间 + 倒计时
- **本周限额**：实时百分比 + 渐变进度条 + 周重置时间 + 周剩余倒计时（>=24h 自动进位到天，显示 `XD Yh Zm` 格式）
- **多显示支持**：跨屏位置记忆（虚拟桌面，>50px 容忍度），重启程序恢复
- **置顶/置底切换**：
  - 置底（默认）：仅高于桌面，被其他应用覆盖
  - 置顶：最高层，盖住游戏/视频画面
- **钉死位置**：锁定时鼠标穿透（点击穿透到下方窗口），浮窗不会被打断
- **托盘菜单**：右键托盘 → 立即刷新 / 钉死位置 / 置顶切换 / 设置 / 退出
- **设置对话框**：GUI 填三个 token（_token / HERTZ-SESSION / minimax_group_id_v2），自动写回 config.toml
- **未配置占位符**：config.toml 用 `PASTE_...` 占位符时显示 `--` 和 `待配置`，不调 API
- **开机自启**：`add_startup.bat` 一键添加到 Windows 启动文件夹（HKCU 注册表扫描）
- **菜单管理**：`manage.ps1` PowerShell 菜单（启动/停止/重启/日志/编辑配置）
- **刷新策略**：默认 60 秒，最少 30 秒（防止风控）
- **PID 文件管理**：浮窗启动写 `monitor.pid`，菜单可按 PID 停止
- **错误处理**：HTTP 401/403 → 显示 `×` 红色错误占位符

---

## 快速开始

### 1、克隆仓库

```bash
git clone https://github.com/your/minimax-time.git
cd minimax-time
```

### 2、安装依赖

需要 [Python 3.13+](https://www.python.org/downloads/)。

```bash
pip install PySide6 requests
```

### 3、配置 Cookie

复制 `config.toml.example` 为 `config.toml`：

```bash
cp config.toml.example config.toml
```

打开 [https://www.minimaxi.com/](https://www.minimaxi.com/) 登录后 F12 → Application → Cookies，复制这三个 cookie 的 value：

| 字段 | 浏览器 cookie 名 |
|------|------------------|
| `token` | `_token` |
| `session` | `HERTZ-SESSION` |
| `group_id` | `minimax_group_id_v2` |

填入 `config.toml`：

```toml
[api]
token = "<你的 _token 值>"
session = "<你的 HERTZ-SESSION 值>"
group_id = "<你的 minimax_group_id_v2 值>"

[ui]
refresh_seconds = 60
```

**或者**：右键托盘 → 设置 → 弹窗填三个值（自动写回 config.toml）。

### 4、启动

```bash
python monitor.py
```

双击 `run.bat` 也可以启动并打开管理菜单。

### 5、开机自启（可选）

```bash
双击 add_startup.bat
```

会读取注册表找到用户的启动文件夹，生成 `minimax-monitor.bat` 到那里。重启后浮窗自动出现。

---

## 使用说明

| 操作 | 说明 |
|------|------|
| 拖动浮窗 | 默认可拖，位置自动记忆 |
| 钉死位置 | 托盘 → 钉死位置 ✓ |
| 置顶切换 | 托盘 → 置顶 ✓ |
| 立即刷新 | 托盘 → 立即刷新 |
| 设置 | 托盘 → 设置（改 token） |
| 退出 | 托盘 → 退出 |

### 浮窗展示

```
┌──────────────────────────────────┐
│  MiniMax 用量        ● 已连接     │  ← 顶栏
│ ──────────────────────────────── │
│  5 小时                       42% │  ← 5h 限额
│  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━  │  ← 进度条
│  重置 08-04 00:00      剩 1h 44m  │  ← 数据行
│ ──────────────────────────────── │
│  本周                         12% │  ← 本周限额
│  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━  │
│  重置 08-10 00:00      剩 6d 2h   │
└──────────────────────────────────┘
```

未配置时：

```
┌──────────────────────────────────┐
│  MiniMax 用量        ● 待配置    │
│ ──────────────────────────────── │
│  5 小时                       -- │
│  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━  │
│  待配置                      --  │
│ ──────────────────────────────── │
│  本周                         -- │
│  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━  │
│  待配置                      --  │
└──────────────────────────────────┘
```

### 钉死位置原理

- 钉死勾选 → `WindowTransparentForInput` flag 启用 → 鼠标点击穿透到下方窗口
- 浮窗仍可见 + 置顶，但**点击不会激活它**，游戏/视频不会被浮窗拦截点击
- 不钉死 → 鼠标可点浮窗内部 + 拖动

### 托盘菜单

右键系统托盘（屏幕右下角）：

```
立即刷新
─────────
钉死位置        ☐  /  ☑  (勾选=当前钉死状态)
置顶           ☐  /  ☑  (勾选=当前置顶状态)
─────────
设置
─────────
退出
```

---

## 项目结构

```bash
.
├── monitor.py          # 主程序：Monitor 类（PySide6 浮窗 + 卡片 + 进度条）
├── minimax_api.py      # MiniMax API 客户端（fetch_usage / parse_usage / format_remaining）
├── manage.ps1          # PowerShell 管理菜单（启动/停止/重启/日志/编辑）
├── run.bat             # 启动入口（调用 PowerShell 菜单）
├── add_startup.bat      # 一键添加开机自启
├── config.toml         # 实际配置（含 token，需自行填写）
├── config.toml.example # 配置模板（占位符）
└── README.md
```

### 关键模块

| 文件 | 关键类/方法 | 作用 |
|------|-------------|------|
| `monitor.py` | `Monitor.__init__` | 初始化浮窗、托盘、状态机 |
| `monitor.py` | `Monitor._do_refresh` | 调用 API + 更新卡片 |
| `monitor.py` | `Monitor._toggle_lock` | 切换钉死（穿透 flag） |
| `monitor.py` | `Monitor._toggle_top` | 切换置顶/置底 |
| `monitor.py` | `Monitor._show_settings` | 弹设置对话框填 token |
| `monitor.py` | `Card` | 单卡片（标题/百分比/进度条/数据行） |
| `monitor.py` | `Bar` | 渐变进度条（蓝/橙/红三段配色） |
| `minimax_api.py` | `fetch_usage` | 调 `remains_percent` 接口 |
| `minimax_api.py` | `format_remaining` | `Xs` / `Xh Ym` / `Xd Yh Zm` 格式化 |

---

## 技术栈

| 组件 | 用途 |
|------|------|
| Python 3.13 | 主语言 |
| PySide6 6.11 | GUI（悬浮窗、卡片、托盘、对话框） |
| requests | MiniMax API 调用 |
| tomllib | 读取 config.toml（标准库，无需依赖） |
| Qt::WA_TranslucentBackground | 浮窗半透明背景 |
| Qt::WindowTransparentForInput | 钉死模式鼠标穿透 |
| Qt::WindowStaysOnBottomHint | 仅高于桌面（被覆盖） |
| Qt::WindowStaysOnTopHint | 最高层（覆盖其他） |
| QGraphicsDropShadowEffect | 文字阴影（深背景清晰度） |
| Qt::QSystemTrayIcon | 系统托盘图标 + 右键菜单 |
| PowerShell | 菜单管理（GBK 兼容中文） |
| Windows 注册表 HKCU | 读取启动文件夹路径 |

---

## 常见问题

### 浮窗启动后看不到

浮窗默认**置底**（仅高于桌面），如果其他全屏应用（游戏、视频）打开时会**被覆盖**。从托盘 → 置顶 ✓ 切到最高层。

### 显示"未连接"红色

token 过期（`_token` JWT `exp` ≈ 38 天，`HERTZ-SESSION` ≈ 28 天）。重新登录 MiniMax 拿新 cookie，从托盘 → 设置 → 填入。

### 进度条不动 / 显示 `--`

config.toml 用的是 `PASTE_...` 占位符。右键托盘 → 设置 → 填真实值。

### 钉死后鼠标点不到浮窗

这是**预期行为**——钉死模式鼠标穿透，避免游戏点击被浮窗拦截。从托盘取消"钉死位置"勾选即可恢复。

### 位置记忆失效

- 检查 `~/.minimax-monitor/window.json` 是否存在
- 多显示器切换时如果位置超出虚拟桌面范围，会回退到默认右上角

### 浮窗挡住游戏

右键托盘 → 置顶 ✓ 取消勾选 → 浮窗沉到底层，被游戏覆盖。**或者**钉死位置 ✓ → 鼠标穿透，游戏不会被浮窗拦截点击。

---

## 隐私

- **token 存储在本地 `config.toml`**，不会被上传到任何第三方
- 浮窗运行时**不发送除 MiniMax API 之外的任何网络请求**
- `~/.minimax-monitor/window.json` 只存窗口位置，不含任何凭据
- 关闭应用 = 清空内存中的 token 引用（但 config.toml 文件仍在磁盘）

---

## 许可证

MIT License

---

*本软件由 AI 辅助编写。*
