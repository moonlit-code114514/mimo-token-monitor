# MiMo Token Monitor

仿照 [TouchToken](https://github.com/zeze1010/touchtoken-releases) 模式开发的小米 MiMo 大模型 Token 用量监控桌面悬浮小组件。

## 功能

- **桌面悬浮窗** — 320×200px 置顶半透明小组件，实时展示今日 Token 消耗、剩余配额、模型分布
- **系统托盘常驻** — 后台运行，右键菜单快速操作：显示/隐藏、立即同步、用量摘要、退出
- **自动同步** — 默认每 5 分钟从 MiMo 控制台自动抓取最新数据（基于 Playwright 无头浏览器）
- **详细统计窗口** — 7 日趋势图、模型饼图、用量表格、CSV 导出
- **智能告警** — 剩余配额低（<20% 警告 / <10% 严重）、日用量突增（>50%）、即将过期
- **多渠道通知** — 钉钉机器人、企业微信机器人、邮件 SMTP、通用 Webhook

## 界面预览

```
+----------------------------------------+
|  MiMo Token Monitor         [pin] [×]  |
|                                        |
|  ┌──────────────┐  ┌────────────────┐  |
│  │ 今日消耗      │  │ 剩余配额       │  │
│  │ 125.4K tok   │  │ 650K / 1M     │  │
│  └──────────────┘  └────────────────┘  │
|  [████████████░░░░] 65.0%             |
|  V2.5: 80K  V2.5-Pro: 45K             |
|  上次同步: 14:25          [同步]       |
+----------------------------------------+
```

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 安装 Playwright 浏览器（首次）

```bash
playwright install chromium
```

### 3. 启动

```bash
python main.py
```

启动后会显示：
- **桌面右上角悬浮窗** — 实时数据展示
- **系统托盘图标** — 右键操作菜单

### 4. 首次配置

1. 右键托盘图标 → **详细统计** → 左侧点击 **设置**
2. 在 **Credit Plan 配置** 中填入你的总配额和到期日期
3. 在 **MiMo 账号登录** 中输入小米手机号和密码，保存 Cookie
4. 后续自动使用 Cookie 登录，无需重复输入

## 技术栈

| 组件 | 技术 |
|------|------|
| GUI 框架 | CustomTkinter |
| 网页抓取 | Playwright (headless Chromium) |
| 数据存储 | SQLite |
| 系统托盘 | pystray |
| 图表 | matplotlib |
| 数据加密 | cryptography (Fernet) |

## 项目结构

```
├── main.py                         # 入口
├── requirements.txt                # 依赖清单
├── config.yaml                     # 配置（模型倍率/告警/同步间隔）
├── playwright_selectors.yaml       # CSS 选择器配置（网页改版时更新此文件即可）
│
├── core/
│   ├── engine.py                   # 主引擎：调度器 + 组件协调
│   ├── scraper.py                  # Playwright 抓取器
│   ├── alert_engine.py             # 告警引擎
│   ├── credit_calculator.py        # Token → Credit 换算
│   └── models.py                   # 数据模型
│
├── db/
│   ├── database.py                 # SQLite CRUD
│   └── schema.sql                  # 建表语句
│
├── gui/
│   ├── widget.py                   # 桌面悬浮小组件
│   ├── tray.py                     # 系统托盘
│   ├── main_window.py              # 详细统计主窗口
│   ├── dashboard_tab.py            # Dashboard（趋势图 + 饼图）
│   ├── statistics_tab.py           # 统计详情（表格 + CSV 导出）
│   ├── alerts_tab.py               # 告警管理
│   ├── settings_tab.py             # 设置面板
│   └── components/                 # 可复用组件
│
├── notifications/
│   ├── dispatcher.py               # 告警分发器
│   ├── dingtalk.py                 # 钉钉机器人
│   ├── wecom.py                    # 企业微信机器人
│   └── email_sender.py            # SMTP 邮件
│
└── data/                           # 运行时数据（自动创建）
    ├── mimo_usage.db               # SQLite 数据库
    ├── cookies.json                # 保存的登录 Cookie
    └── screenshots/                # 抓取失败时的截图
```

## 配置说明

### config.yaml

```yaml
# 同步间隔（分钟）
scraper:
  interval_minutes: 5
  headless: true

# 模型 Credit 倍率
model_multipliers:
  "mimo-v2.5-pro": 2.0     # Pro 模型消耗 2x
  "mimo-v2.5": 1.0          # 标准模型消耗 1x
  "mimo-v2-flash": 1.0
  "mimo-v2.5-tts": 0.0      # TTS 免费

# 闲时折扣（北京时间 0:00-8:00）
off_peak:
  enabled: true
  start_hour: 0
  end_hour: 8
  multiplier: 0.8            # 8 折
```

### playwright_selectors.yaml

如果 MiMo 控制台网页改版导致抓取失败，只需更新此文件中的 CSS 选择器，无需修改 Python 代码。

## 告警规则

| 规则 | 阈值 | 严重级别 | 冷却时间 |
|------|------|----------|----------|
| 剩余配额低 - 警告 | < 20% | warning | 60 分钟 |
| 剩余配额低 - 严重 | < 10% | critical | 30 分钟 |
| 日用量突增 | > 50%（对比 7 日均值） | warning | 120 分钟 |
| 即将过期 | < 7 天 | warning | 1440 分钟 |

## 通知渠道配置

### 钉钉机器人

在设置 → 通知渠道中添加：
- 类型：钉钉
- Webhook URL：`https://oapi.dingtalk.com/robot/send?access_token=你的TOKEN`
- Secret：（可选，启用加签时填写）

### 企业微信机器人

- 类型：企业微信
- Webhook URL：`https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=你的KEY`

### 邮件

- 类型：邮件
- SMTP 主机：`smtp.qq.com` / `smtp.163.com` 等
- 端口：465（SSL）
- 用户名 / 密码 / 收件人

## 常见问题

**Q: 悬浮窗不显示数据？**
A: 首次使用需先在设置中配置 Credit Plan（总配额），然后点击"同步"按钮手动触发一次数据抓取。

**Q: 抓取失败？**
A: 检查 `data/screenshots/` 目录下的截图，可能是 Cookie 过期或网页改版。Cookie 过期需重新登录，网页改版需更新 `playwright_selectors.yaml`。

**Q: 悬浮窗被其他窗口遮挡？**
A: 点击钉住按钮（标题栏 `*`）切换置顶状态，金色为置顶。

**Q: 如何减小体积？**
A: 如果不需要自动抓取，可以手动在设置中录入配额数据，无需安装 Playwright 和 Chromium（约 150MB）。
