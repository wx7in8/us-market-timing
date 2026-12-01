# 美股（标普/纳指）+ A股宽基（沪深300）云端双市场择时安卓推送

本项目无需本地电脑开机，依托 **GitHub Actions** 免费云端容器，共享**同一个推送密钥**，每天分两个时段精准推送到你的安卓手机（中美法定节假日休市均自动静默免打扰，且内置每月自动保活防 60 天休眠）：

1. **下午 `14:25~14:35`（北京时间，A股收盘/招行场外基金 15:00 截止前）**：
   运行 `check_ashare.py`，播报 **沪深300** 点位、近10年 PE 估值分位红绿灯、MA200、日/周线 RSI 及中证红利股息率；平时监控突发疯牛止盈/恐慌坑，**每月底最后一个交易日（若遇春节等长假则节后首日自动补发）给出明确的招行基金买卖操作指南**。
2. **晚上 `22:30~22:40`（北京时间，美股开盘时段）**：
   运行 `check_signals.py`，监控 **标普500 (`SPY`)**、**纳指100 (`QQQ`)** 与 **`VIX` 恐慌指数**，按三档保留底仓版（`30% / 70% / 100%`）给出当日及月末调仓指令。

---

## 3 分钟上线步骤（只需配置一次，双市场同时生效）

### 第 1 步：选一种你最顺手的安卓推送渠道（任选其一即可）

| 渠道（任选1个） | 适合场景 | 需要获取的参数 | GitHub Secret 名称 |
| :--- | :--- | :--- | :--- |
| **微信 PushPlus** *(推荐·免装App)* | 直接在微信服务号弹窗收 Markdown 报告 | 微信打开 `https://www.pushplus.plus` 扫码复制一串 **Token** | `PUSHPLUS_TOKEN` |
| **飞书群机器人** *(推荐·原生秒推)* | 安卓系统级通知保活极稳，彩色卡片展示 | 飞书建单人群 $\rightarrow$ 设置 $\rightarrow$ 群机器人 $\rightarrow$ 自定义机器人复制 **Webhook 地址** | `FEISHU_WEBHOOK` |
| **企业微信机器人** | 常用企业微信 | 企微单人群添加自定义机器人，复制 **Webhook 地址** | `WECOM_WEBHOOK` |
| **钉钉群机器人** | 常用钉钉 | 钉钉单人群添加机器人，安全设置勾选“自定义关键词”填 **`美股择时`**，复制 **Webhook** | `DINGTALK_WEBHOOK` |
| **Server酱** | 微信服务号推送 | 登录 `https://sct.ftqq.com` 扫码获取 **SendKey** | `SERVERCHAN_SENDKEY` |
| **ntfy App** | 喜欢极简开源通知栏弹窗 | 安卓装 `ntfy` App，订阅一个自定义冷门频道名（如 `wx-sp500-9821`） | `NTFY_TOPIC` |

---

### 第 2 步：上传到你的 GitHub 仓库

1. 打开 GitHub 右上角 **`+` $\rightarrow$ `New repository`**：
   - Repository name 填：`us-market-timing`
   - 选 **Public**（公开仓库免费额度不限，密钥存在加密 Secrets 中，代码公开完全安全），不勾选创建 README。
2. 在终端执行以下命令推上去（将 `<你的GitHub用户名>` 换成你自己的）：

```bash
cd /Users/wangxiang/.gemini/antigravity/scratch/us-market-timing
git remote add origin https://github.com/<你的GitHub用户名>/us-market-timing.git
git push -u origin main
```

---

### 第 3 步：填入推送密钥并一键测试手机弹窗

1. 进入该 GitHub 仓库页面 $\rightarrow$ 点击顶部 **`Settings`** $\rightarrow$ 左侧 **`Secrets and variables`** $\rightarrow$ **`Actions`** $\rightarrow$ 点击 **`New repository secret`**，填入第 1 步选定的名称和密钥。
2. 点击顶部 **`Actions`** 标签页，左侧会看到两个工作流：
   - **`A-Share CSI300 Timing Daily Alert`**（下午 A 股提醒）
   - **`US Market Timing Daily Alert`**（晚上美股提醒）
   分别点进去点击右侧 **`Run workflow`**，10 秒内你的安卓手机就会同时收到 A 股和美股两条实时推送卡片！
