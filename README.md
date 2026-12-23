<h1 align="center">MiniMax Time v2.0.0</h1>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.13+-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/PySide6-6.11-41CD52?style=flat-square&logo=qt&logoColor=white" alt="PySide6">
  <img src="https://img.shields.io/badge/Windows-0078D8?style=flat-square&logo=windows&logoColor=white" alt="Windows">
  <img src="https://img.shields.io/badge/License-MIT-green?style=flat-square" alt="MIT License">
</p>

<p align="center">
  Windows 桌面悬浮窗 — 实时显示 MiniMax 用量（5 小时限额 / 本周限额）与 DeepSeek / MiniMax 峰谷时段。<br>
  使用 M Plan 订阅 Key 调官方用量接口，无需浏览器 cookie。
</p>

---

## 更新日志

### v2.0.0 官方 API 订阅 Key + 峰谷时段

- **变更**：用量查询改用官方 API —— `GET https://api.minimax.cn/backend/account/token_plan/remains_percent`，认证为 `Authorization: Bearer <M Plan 订阅 Key>`（订阅 Key 在 platform.minimax.cn → 套餐详情 → 复制）
- **移除**：cookie 认证（`_token` / `group_id` / `x-group-id`）、`minimax_renew.py` 自动续期模块、托盘「立即续期」、右上角「cookie到期时间」
- **移除**：所有 token 自动续期 / 到期时间解析逻辑，代码量与状态机大幅简化
- **新增**：右上角改为「状态」两行 —— 已连接 / 未连接 / 刷新中…（蓝 / 红 / 橙），错误原因放在 tooltip
- **新增**：浮窗底部显示 DeepSeek 与 MiniMax 的峰谷时段状态 + 下次切换倒计时（如 `DeepSeek 峰 1h28`、`MiniMax 谷 9h30`），完全离线计算，不依赖订阅 Key
  - DeepSeek：工作日 09:00–12:00、14:00–18:00 为峰，其余时段 + 周末 + 中国法定节假日全天为谷；调休上班日按工作日算（内置 2024–2027 节假日 / 调休表）
  - MiniMax：每日 23:00–次日 09:00 为谷，其余为峰
- **新增**：`peak_hours.py` 模块与离线验收脚本 `test_peak_hours.py`、`test_minimax_api.py`
- **变更**：设置对话框只剩「订阅 Key」一个输入框（密码样式），保存只改写 `config.toml` 的 `[api] api_key` 一行
- **变更**：订阅 Key 无效（HTTP 401/403 或 `base_resp.status_code` 1016/1003）时直接提示「订阅 Key 无效」，不再自动重试
- **变高**：浮窗尺寸 360×260 → 360×300，容纳峰谷行
- **新增**：峰谷行字体颜色 —— 谷显示绿色、峰显示红色；文案使用全称 `DeepSeek` / `MiniMax`
- **新增**：托盘右键菜单「开机启动」勾选开关 —— 勾选写入当前用户启动文件夹的 `minimax-monitor.bat`（指向本目录 `monitor.py` + 当前解释器），取消勾选即删除；勾选状态与启动文件是否指向本目录保持一致
- **变更**：`manage.ps1` 启动时自动挑选装了 PySide6 的 pythonw（PATH 上的 python 可能来自其它 venv 缺依赖；依次试 `MINIMAX_TIME_PYTHON` 环境变量、PATH 的 python、`py -0p` 列出的各解释器）；都没找到时给出提示

### v1.1.0 token 自动续期与界面重构

- **新增**：`_token` cookie 自动续期 —— 程序启动时自动续一次（后台线程，不影响启动速度）；用量接口返回 token 失效时自动续一次并用新 token 重试；托盘右键「立即续期」可随时手动触发。续期走 `POST https://agent.minimaxi.com/v1/api/user/renewal`（国内站 `agent.minimax.cn` 同样可用），新 token 有效期重置为「续期时刻 + 40 天」，**旧 token 不失效**（新旧双有效，可平滑过渡，不会打断浏览器里的登录）
- **新增**：右上角常驻显示 cookie 到期时间（两行：上行「cookie到期时间」标签、下行 `MM-DD` 日期），颜色表示状态（蓝色 = 正常、橙色 = 刷新/续期中、红色 = 异常），完整信息与失败原因放在 tooltip 里
- **新增**：用量拉取与续期都移到后台线程，界面不再卡住（此前是同步跑在 UI 线程上）
- **新增**：设置对话框内「连接测试」按钮，填完可以立刻验证配置是否真的可用
- **新增**：托盘图标资源 `assets/tray_icon.png`（缺失时自动回退为默认色块）
- **修复**：设置保存不再整体重写 `config.toml`，改为**保留式写入** —— 只改 `[api]` 段里的对应键，注释、其它段落原样保留；写回前自动备份 `config.toml.bak-YYYYMMDD-HHMMSS`，且只保留最近 5 份备份
- **修复**：出错时卡片不再残留上一次的倒计时（以前「×」和「剩 xx」会同时出现，自相矛盾）
- **变更**：配置**只需 `_token`**。实测 `session` 与 `group_id` 都不是必需的；`group_id` 留空时服务端会从 `_token` 自动推断团队，填错则自动退回不带 `x-group-id` 重试
- **修复**：脱敏遗漏 —— `minimax_api.py` 顶部注释里残留的一处本机绝对路径已移除
- **优化**：手动续期失败不再顺带压制自动续期；自动续期失败后有 5 分钟退避，避免每轮刷新都空打接口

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
- **安全**：敏感信息脱敏（config.toml 占位符 `PASTE_...`，manage.ps1 改为用 PATH 查找 pythonw，不再硬编码 pythonw 的绝对路径）

---

## 功能特点

- **悬浮窗**：游戏加加深蓝紫玻璃感面板，圆角 14px，半透明能看到桌面
- **5 小时限额**：实时百分比 + 渐变进度条 + 重置时间 + 倒计时
- **本周限额**：实时百分比 + 渐变进度条 + 周重置时间 + 周剩余倒计时（>=24h 自动进位到天，显示 `XD Yh Zm` 格式）
- **M Plan 订阅 Key 认证**：`Authorization: Bearer <订阅 Key>` 调官方用量接口，无需浏览器 cookie
- **峰谷时段**：浮窗底部一行两列显示 DeepSeek / MiniMax 当前「谷 / 峰」+ 下次切换倒计时（`DeepSeek 峰 1h28` / `MiniMax 谷 9h30`），谷=绿色、峰=红色，每秒重算，到整点边界自动翻状态；完全离线，与订阅 Key 无关
  - DeepSeek：工作日 09:00–12:00、14:00–18:00 为峰；其余时段、周末、法定节假日全天为谷；调休上班日按工作日算
  - MiniMax：每日 23:00–次日 09:00 为谷，其余为峰
- **后台线程**：用量拉取跑在后台线程，界面不卡
- **状态显示**：右上角「状态」两行，显示已连接（蓝）/ 刷新中…（橙）/ 未配置（橙）/ 未连接（红）；错误原因放 tooltip
- **多显示支持**：跨屏位置记忆（虚拟桌面，>50px 容忍度），重启程序恢复
- **置顶/置底切换**：
  - 置底（默认）：仅高于桌面，被其他应用覆盖
  - 置顶：最高层，盖住游戏/视频画面
- **钉死位置**：锁定时鼠标穿透（点击穿透到下方窗口），浮窗不会被打断
- **托盘菜单**：右键托盘 → 立即刷新 / 钉死位置 / 置顶切换 / 开机启动 / 设置 / 退出
- **设置对话框**：GUI 填 M Plan 订阅 Key（密码样式），带「连接测试」按钮，保存时只改写 `[api]` 段的 `api_key` 一行
- **配置备份**：每次写回 `config.toml` 前自动备份为 `config.toml.bak-YYYYMMDD-HHMMSS`，只保留最近 5 份
- **未配置占位符**：config.toml 用 `PASTE_...` 占位符（或旧配置只有 `token` 没有 `api_key`）时显示 `--` 和「待配置」，不调 API
- **开机启动**：托盘右键「开机启动」勾选切换 —— 勾选时在当前用户启动文件夹写入 `minimax-monitor.bat`（指向本目录 `monitor.py` + 当前解释器），取消勾选即删除；勾选状态与启动文件是否指向本目录保持一致
- **菜单管理**：`manage.ps1` PowerShell 菜单（启动/停止/重启/日志/编辑配置）
- **刷新策略**：默认 60 秒，最少 30 秒（防止风控）
- **PID 文件管理**：浮窗启动写 `monitor.pid`，菜单可按 PID 停止
- **错误处理**：HTTP 401/403 → 订阅 Key 无效；HTTP 200 + `base_resp.status_code` 1016/1003 → 订阅 Key 无效；其它非 0 → 接口拒绝（带 code 与 status_msg）；失败时显示 `×` 红色占位符，不自动重试

---

## 快速开始

### 1、克隆仓库

```bash
git clone https://github.com/smryyyyy/minimax-time.git
cd minimax-time
```

### 2、安装依赖

需要 [Python 3.13+](https://www.python.org/downloads/)。

```bash
pip install PySide6 requests
```

> `manage.ps1` 启动时会自动挑一个装了 PySide6 的 Python（`MINIMAX_TIME_PYTHON` 环境变量 → PATH 上的 `python.exe` → `py -0p` 列出的各版本解释器）；如果都没找到，可设置环境变量 `MINIMAX_TIME_PYTHON` 指向 pythonw.exe 的完整路径。

### 3、配置 M Plan 订阅 Key

复制 `config.toml.example` 为 `config.toml`：

```bash
cp config.toml.example config.toml
```

打开 [https://platform.minimax.cn/](https://platform.minimax.cn/) → 套餐详情 → 复制 **M Plan 订阅 Key**，填入 `config.toml`：

```toml
[api]
api_key = "PASTE_YOUR_M_PLAN_SUBSCRIPTION_KEY_HERE"

[ui]
refresh_seconds = 60
```

**或者**：右键托盘 → 设置 → 弹窗填入（可先点「连接测试」验证配置是否真的可用）。

> 订阅 Key 不是 JWT，没有「到期时间」显示；无效时程序会直接提示「订阅 Key 无效」，重新从 platform.minimax.cn 复制即可。

### 4、启动

```bash
python monitor.py
```

双击 `run.bat` 也可以启动并打开管理菜单。

### 5、开机启动（可选）

右键托盘 → 勾选「开机启动」。勾选后会在当前用户的启动文件夹写入 `minimax-monitor.bat`（指向本目录 `monitor.py` + 当前解释器），下次登录自动出现；取消勾选即删除。

---

## 使用说明

| 操作 | 说明 |
|------|------|
| 拖动浮窗 | 默认钉死（鼠标穿透、不可拖）；托盘取消「钉死位置」勾选后可拖，位置自动记忆 |
| 钉死位置 | 托盘 → 钉死位置 ✓ |
| 置顶切换 | 托盘 → 置顶 ✓ |
| 立即刷新 | 托盘 → 立即刷新 |
| 开机启动 | 托盘 → 开机启动 ✓（勾选=已启用，取消=删除启动项） |
| 设置 | 托盘 → 设置（改订阅 Key） |
| 退出 | 托盘 → 退出 |

### 浮窗展示

```
┌──────────────────────────────────────────┐
│ MiniMax 用量     14:32           状态     │
│                                 已连接    │
│                                           │
│ 5 小时                              13%   │
│ ▓▓▓▓▓░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░  │
│ 重置 12-23 18:00               剩 2h 15m  │
│ ───────────────────────────────────────── │
│ 本周                                40%   │
│ ▓▓▓▓▓▓▓▓▓▓▓▓░░░░░░░░░░░░░░░░░░░░░░░░░░░░  │
│ 重置 12-28 00:00               剩 1D 12h  │
│                                           │
│ DeepSeek 峰 1h28      MiniMax 峰 8h28      │
└──────────────────────────────────────────┘
```

未配置时：

```
┌──────────────────────────────────────────┐
│ MiniMax 用量     14:32           状态     │
│                                  未配置   │
│                                           │
│ 5 小时                               --   │
│ ───────────────────────────────────────── │
│ 待配置                               --   │
│ ───────────────────────────────────────── │
│ 本周                                 --   │
│ ───────────────────────────────────────── │
│ 待配置                               --   │
│                                           │
│ DeepSeek 峰 1h28      MiniMax 峰 8h28      │
└──────────────────────────────────────────┘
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
开机启动        ☐  /  ☑  (勾选=已启用开机启动)
─────────
设置
─────────
退出
```

---

## 项目结构

```bash
.
├── monitor.py          # 主程序：Monitor 类（PySide6 浮窗 + 卡片 + 进度条 + 峰谷行 + 托盘）
├── minimax_api.py      # MiniMax 用量 API 客户端（订阅 Key Bearer 认证）
├── peak_hours.py       # DeepSeek / MiniMax 峰谷时段计算（含 2024–2027 节假日 / 调休表）
├── test_peak_hours.py  # 峰谷模块离线验收脚本
├── test_minimax_api.py # API 客户端离线验收脚本（mock requests）
├── manage.ps1          # PowerShell 管理菜单（启动/停止/重启/日志/编辑）
├── run.bat             # 启动入口（调用 PowerShell 菜单）
├── config.toml         # 实际配置（含订阅 Key，需自行填写）
├── config.toml.example # 配置模板（占位符）
├── assets/
│   └── tray_icon.png   # 托盘/窗口图标（缺失时自动回退为默认色块）
├── LICENSE             # MIT 许可证
└── README.md
```

### 关键模块

| 文件 | 关键类/方法 | 作用 |
|------|-------------|------|
| `monitor.py` | `Monitor.__init__` | 初始化浮窗、托盘、峰谷行、状态机 |
| `monitor.py` | `Monitor._do_refresh` | 调用 API + 更新卡片 |
| `monitor.py` | `Monitor._on_refresh_result` | 后台结果回 UI，更新卡片 / 状态 |
| `monitor.py` | `Monitor._set_status` | 右上角状态文字 + 配色 + tooltip |
| `monitor.py` | `Monitor._toggle_lock` | 切换钉死（穿透 flag） |
| `monitor.py` | `Monitor._toggle_top` | 切换置顶/置底 |
| `monitor.py` | `Monitor._show_settings` | 弹设置对话框填订阅 Key |
| `monitor.py` | `_set_startup` / `_startup_enabled` | 托盘「开机启动」：写 / 删启动文件夹里的 `minimax-monitor.bat` |
| `monitor.py` | `Monitor._tick` | 每秒刷新时钟、卡片倒计时、峰谷状态 |
| `monitor.py` | `Card` | 单卡片（标题/百分比/进度条/数据行） |
| `monitor.py` | `Bar` | 渐变进度条（蓝/橙/红三段配色） |
| `minimax_api.py` | `fetch_usage` | 带 Bearer 订阅 Key 调 `remains_percent` 接口 |
| `minimax_api.py` | `parse_usage` | 解析 `general` 的 5 小时 / 本周用量 |
| `minimax_api.py` | `format_remaining` | `Xs` / `Xh Ym` / `Xd Yh Zm` 格式化 |
| `peak_hours.py` | `status` | 返回当前谷/峰、下次切换时刻与倒计时文案 |
| `peak_hours.py` | `next_switch` | 逐日扫描下一个状态翻转的边界时刻 |
| `peak_hours.py` | `compact_countdown` | `--` / `Xm` / `XhYY` / `XdHH` 紧凑倒计时 |

---

## 技术栈

| 组件 | 用途 |
|------|------|
| Python 3.13 | 主语言 |
| PySide6 6.11 | GUI（悬浮窗、卡片、托盘、对话框） |
| requests | MiniMax API 调用 |
| tomllib | 读取 config.toml（标准库，无需依赖） |
| `timezone(timedelta(hours=8))` | 峰谷计算固定北京时间偏移（不依赖 tzdata） |
| Qt::WA_TranslucentBackground | 浮窗半透明背景 |
| Qt::WindowTransparentForInput | 钉死模式鼠标穿透 |
| Qt::WindowStaysOnBottomHint | 仅高于桌面（被覆盖） |
| Qt::WindowStaysOnTopHint | 最高层（覆盖其他） |
| QGraphicsDropShadowEffect | 文字阴影（深背景清晰度） |
| Qt::QSystemTrayIcon | 系统托盘图标 + 右键菜单 |
| QThreadPool / QRunnable | 用量拉取的后台线程（界面不卡） |
| PowerShell | 菜单管理（GBK 兼容中文） |
| Windows 注册表 HKCU | 读取启动文件夹路径 |

---

## 常见问题

### 浮窗启动后看不到

浮窗默认**置底**（仅高于桌面），如果其他全屏应用（游戏、视频）打开时会**被覆盖**。从托盘 → 置顶 ✓ 切到最高层。

### 显示"未连接"红色

通常是**订阅 Key 无效**（HTTP 401/403，或接口返回 `base_resp.status_code` 为 1016/1003）。鼠标悬停右上角状态看具体原因，然后从 platform.minimax.cn → 套餐详情 → 复制 M Plan 订阅 Key，托盘 → 设置 → 填入。

### 进度条不动 / 显示 `--`

config.toml 用的是 `PASTE_...` 占位符，或旧配置里只有 `token` 而没有 `api_key`。右键托盘 → 设置 → 填真实的 M Plan 订阅 Key。

### 启动失败 / `No module named 'PySide6'`

`manage.ps1` 会自动挑一个装了 PySide6 的 Python；如果提示「没有找到装了 PySide6 的 Python」，设置环境变量 `MINIMAX_TIME_PYTHON` 为带 PySide6 的 pythonw.exe 完整路径，或在目标 Python 里 `pip install PySide6 requests` 后重新启动。

### 钉死后鼠标点不到浮窗

这是**预期行为**——钉死模式鼠标穿透，避免游戏点击被浮窗拦截。从托盘取消"钉死位置"勾选即可恢复。

### 位置记忆失效

- 检查 `~/.minimax-monitor/window.json` 是否存在
- 多显示器切换时如果位置超出虚拟桌面范围，会回退到默认右上角

### 峰谷时段怎么算

时间基准一律北京时间（UTC+8 固定偏移），不随本机时区变：

- **DeepSeek**：工作日（周一~周五且不在节假日表）09:00–12:00、14:00–18:00 为「峰」；其余时段 + 周末 + 中国法定节假日全天为「谷」；调休上班日按工作日算。节假日表覆盖 2024–2027，2028 年及以后退化为「周一~周五 = 工作日」
- **MiniMax**：每日 23:00–次日 09:00 为「谷」，其余为「峰」

### 订阅 Key 是 JWT 吗？会显示到期时间吗

不是 JWT，程序也不会解析或显示「到期时间」。右上角只显示连接状态。

### 浮窗挡住游戏

右键托盘 → 置顶 ✓ 取消勾选 → 浮窗沉到底层，被游戏覆盖。**或者**钉死位置 ✓ → 鼠标穿透，游戏不会被浮窗拦截点击。

---

## 隐私

- **订阅 Key 存储在本地 `config.toml`**，不会被上传到任何第三方；保存时写回前会先备份成 `config.toml.bak-YYYYMMDD-HHMMSS`（只保留最近 5 份）
- 浮窗运行时**只访问 MiniMax 官方接口**（`https://api.minimax.cn/backend/account/token_plan/remains_percent`），不发送任何第三方请求
- `~/.minimax-monitor/window.json` 只存窗口位置，不含任何凭据
- 关闭应用 = 清空内存中的订阅 Key 引用（但 config.toml 文件仍在磁盘）

---

## 许可证

MIT License

---

*本软件由 AI 辅助编写。*
