<h1 align="center">MiniMax Time v1.1.0</h1>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.13+-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/PySide6-6.11-41CD52?style=flat-square&logo=qt&logoColor=white" alt="PySide6">
  <img src="https://img.shields.io/badge/Windows-0078D8?style=flat-square&logo=windows&logoColor=white" alt="Windows">
  <img src="https://img.shields.io/badge/License-MIT-green?style=flat-square" alt="MIT License">
</p>

<p align="center">
  Windows 桌面悬浮窗 — 实时显示 MiniMax 用量（5 小时限额 / 本周限额）。<br>
  内置 `_token` 自动续期，快过期时自己续上，不用手动换 cookie。
</p>

---

## 更新日志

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
- **token 自动续期**：三条触发路径 —— 启动时自动续一次 / 用量接口报 token 失效时自动续一次并用新 token 重试 / 托盘右键「立即续期」随时手动触发；新 token 有效期为「续期时刻 + 40 天」，旧 token 不失效
- **后台线程**：用量拉取与 token 续期都跑在后台线程，界面不再卡住
- **cookie 到期时间提示**：右上角常驻显示 cookie 到期日期（`MM-DD`），刷新中显示橙色、刷新完成显示蓝色，鼠标悬停看完整时间与失败原因
- **多显示支持**：跨屏位置记忆（虚拟桌面，>50px 容忍度），重启程序恢复
- **置顶/置底切换**：
  - 置底（默认）：仅高于桌面，被其他应用覆盖
  - 置顶：最高层，盖住游戏/视频画面
- **钉死位置**：锁定时鼠标穿透（点击穿透到下方窗口），浮窗不会被打断
- **托盘菜单**：右键托盘 → 立即刷新 / 立即续期 / 钉死位置 / 置顶切换 / 设置 / 退出
- **设置对话框**：GUI 填 `_token`（`group_id` 可选），带「连接测试」按钮，保存时只改写 `[api]` 段里的对应键
- **配置备份**：每次写回 `config.toml` 前自动备份为 `config.toml.bak-YYYYMMDD-HHMMSS`，只保留最近 5 份
- **未配置占位符**：config.toml 用 `PASTE_...` 占位符时显示 `--` 和「待配置」，不调 API
- **开机自启**：`add_startup.bat` 一键添加到 Windows 启动文件夹（HKCU 注册表扫描）
- **菜单管理**：`manage.ps1` PowerShell 菜单（启动/停止/重启/日志/编辑配置）
- **刷新策略**：默认 60 秒，最少 30 秒（防止风控）
- **PID 文件管理**：浮窗启动写 `monitor.pid`，菜单可按 PID 停止
- **错误处理**：接口用 HTTP 200 + `base_resp.status_code` 表达业务错误 —— `1016` 表示 token 失效（触发自动续期并重试），`1003` 表示 `group_id` 不对（自动退回不带 `x-group-id` 重试）；失败时显示 `×` 红色占位符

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

### 3、配置 Cookie

复制 `config.toml.example` 为 `config.toml`：

```bash
cp config.toml.example config.toml
```

打开 [https://www.minimaxi.com/](https://www.minimaxi.com/) 登录后 F12 → Application → Cookies，复制 `_token` 的 value：

| 字段 | 浏览器 cookie 名 | 是否必填 |
|------|------------------|----------|
| `token` | `_token` | **必填** |
| `group_id` | `minimax_group_id_v2` | 可选（留空则服务端自动推断团队） |

填入 `config.toml`：

```toml
[api]
token = "<你的 _token 值>"
group_id = ""    # 可留空

[ui]
refresh_seconds = 60
```

**或者**：右键托盘 → 设置 → 弹窗填入（可先点「连接测试」验证配置是否真的可用）。

> `_token` 过期不用手动换：程序启动时自动续期一次，用量接口报 token 失效时也会自动续期并用新 token 重试，托盘右键「立即续期」还能随时手动触发。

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
| 拖动浮窗 | 默认钉死（鼠标穿透、不可拖）；托盘取消「钉死位置」勾选后可拖，位置自动记忆 |
| 钉死位置 | 托盘 → 钉死位置 ✓ |
| 置顶切换 | 托盘 → 置顶 ✓ |
| 立即刷新 | 托盘 → 立即刷新 |
| 立即续期 | 托盘 → 立即续期（手动触发 token 续期） |
| 设置 | 托盘 → 设置（改 token） |
| 退出 | 托盘 → 退出 |

### 浮窗展示

```
┌────────────────────────────────────────────┐
│  MiniMax 用量      21:52 cookie到期时间    │  ← 顶栏：品牌 / 时钟 / cookie 到期时间
│                                       12-31 │  ← token 到期日（MM-DD）
│ ──────────────────────────────────────────  │
│  5 小时                                42% │  ← 5h 限额
│  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━   │
│  重置 08-04 00:00                剩 1h 44m │  ← 数据行
│ ──────────────────────────────────────────  │
│  本周                                  12% │  ← 本周限额
│  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━   │
│  重置 08-10 00:00                 剩 6d 2h │
└────────────────────────────────────────────┘
```

未配置时：

```
┌────────────────────────────────────────────┐
│  MiniMax 用量      21:52 cookie到期时间    │
│                                          -- │
│ ──────────────────────────────────────────  │
│  5 小时                                 -- │
│  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━   │
│  待配置                                 -- │
│ ──────────────────────────────────────────  │
│  本周                                   -- │
│  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━   │
│  待配置                                 -- │
└────────────────────────────────────────────┘
```

### 钉死位置原理

- 钉死勾选 → `WindowTransparentForInput` flag 启用 → 鼠标点击穿透到下方窗口
- 浮窗仍可见 + 置顶，但**点击不会激活它**，游戏/视频不会被浮窗拦截点击
- 不钉死 → 鼠标可点浮窗内部 + 拖动

### 托盘菜单

右键系统托盘（屏幕右下角）：

```
立即刷新
立即续期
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
├── monitor.py          # 主程序：Monitor 类（PySide6 浮窗 + 卡片 + 进度条 + 托盘）
├── minimax_api.py      # MiniMax API 客户端（fetch_usage / parse_usage / format_remaining）
├── minimax_renew.py    # token 自动续期客户端（renew_token / token_expire_str）
├── manage.ps1          # PowerShell 管理菜单（启动/停止/重启/日志/编辑）
├── run.bat             # 启动入口（调用 PowerShell 菜单）
├── add_startup.bat      # 一键添加开机自启
├── config.toml         # 实际配置（含 token，需自行填写）
├── config.toml.example # 配置模板（占位符）
├── assets/
│   └── tray_icon.png   # 托盘/窗口图标（缺失时自动回退为默认色块）
├── LICENSE             # MIT 许可证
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
| `monitor.py` | `Monitor._renew_manual` | 托盘「立即续期」手动触发续期 |
| `monitor.py` | `Card` | 单卡片（标题/百分比/进度条/数据行） |
| `monitor.py` | `Bar` | 渐变进度条（蓝/橙/红三段配色） |
| `minimax_api.py` | `fetch_usage` | 调 `remains_percent` 接口 |
| `minimax_api.py` | `format_remaining` | `Xs` / `Xh Ym` / `Xd Yh Zm` 格式化 |
| `minimax_renew.py` | `renew_token` | 调 `POST /v1/api/user/renewal` 续期 token |
| `minimax_renew.py` | `token_expire_str` | 解析 JWT `exp` → cookie 到期时间 |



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
| QThreadPool / QRunnable | 用量拉取与 token 续期的后台线程（界面不卡） |
| PowerShell | 菜单管理（GBK 兼容中文） |
| Windows 注册表 HKCU | 读取启动文件夹路径 |

---

## 常见问题

### 浮窗启动后看不到

浮窗默认**置底**（仅高于桌面），如果其他全屏应用（游戏、视频）打开时会**被覆盖**。从托盘 → 置顶 ✓ 切到最高层。

### 显示"未连接"红色

token 失效（接口返回 `base_resp.status_code = 1016`）。程序会**自动续期一次**并用新 token 重试；仍失败时再从托盘 → 立即续期 手动触发一次，或重新登录 MiniMax 拿新 `_token`，从托盘 → 设置 → 填入。

### 进度条不动 / 显示 `--`

config.toml 用的是 `PASTE_...` 占位符。右键托盘 → 设置 → 填真实值。

### 钉死后鼠标点不到浮窗

这是**预期行为**——钉死模式鼠标穿透，避免游戏点击被浮窗拦截。从托盘取消"钉死位置"勾选即可恢复。

### 位置记忆失效

- 检查 `~/.minimax-monitor/window.json` 是否存在
- 多显示器切换时如果位置超出虚拟桌面范围，会回退到默认右上角

### token 过期还要手动换吗

不用。`_token` 支持自动续期：

- 程序启动时自动续一次（后台线程，不影响启动速度）
- 用量接口报 token 失效时自动续一次，并用新 token 重试
- 托盘右键「立即续期」可随时手动触发

续期走 `POST https://agent.minimaxi.com/v1/api/user/renewal`（国内站 `agent.minimax.cn` 同样可用），新 token 有效期重置为「续期时刻 + 40 天」，**旧 token 不失效**（新旧双有效，不会打断浏览器里的登录）。

### 浮窗挡住游戏

右键托盘 → 置顶 ✓ 取消勾选 → 浮窗沉到底层，被游戏覆盖。**或者**钉死位置 ✓ → 鼠标穿透，游戏不会被浮窗拦截点击。

---

## 隐私

- **token 存储在本地 `config.toml`**，不会被上传到任何第三方；自动续期写回新 token 前会先备份成 `config.toml.bak-YYYYMMDD-HHMMSS`（只保留最近 5 份）
- 浮窗运行时**只访问 MiniMax 官方接口**（用量查询 + token 续期），不发送任何第三方请求
- `~/.minimax-monitor/window.json` 只存窗口位置，不含任何凭据
- 关闭应用 = 清空内存中的 token 引用（但 config.toml 文件仍在磁盘）

---

## 许可证

MIT License

---

*本软件由 AI 辅助编写。*
