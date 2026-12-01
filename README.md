# 美股标普500 & 纳指100 云端择时安卓推送（GitHub Actions 免费版）

本项目无需本地电脑开机，依托 **GitHub Actions** 免费云端容器，在**每周一至周五北京时间 22:30** 自动拉取 `SPY`、`QQQ` 与 `VIX` 最新行情，计算 `MA200` 与 `RSI(14)`，并按**三档保留底仓版（30% / 70% / 100%）**将当日/月末买卖指令推送到你的安卓手机。

---

## 3 分钟上线步骤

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
   - 选 **Public**（公开仓库 GitHub Actions 完全不限免费额度；因为密钥放在加密 Secrets 里，代码里没有任何隐私信息，公开也完全安全；私有仓库每月也有 2,000 分钟免费额度，同样绰绰有余，每次运行仅耗 5 秒）。
2. 在终端执行以下命令把本项目推上去（将 `<你的GitHub用户名>` 换成你自己的）：

```bash
cd /Users/wangxiang/.gemini/antigravity/scratch/us-market-timing
git remote add origin https://github.com/<你的GitHub用户名>/us-market-timing.git
git push -u origin main
```

---

### 第 3 步：填入推送密钥并一键测试手机弹窗

1. 进入该 GitHub 仓库页面 $\rightarrow$ 点击顶部 **`Settings`** $\rightarrow$ 左侧 **`Secrets and variables`** $\rightarrow$ **`Actions`** $\rightarrow$ 点击绿色按钮 **`New repository secret`**：
   - `Name` 填上表对应的名称（例如 `PUSHPLUS_TOKEN` 或 `FEISHU_WEBHOOK`）
   - `Secret` 粘贴你拿到的 Token 或 Webhook 链接，点击 **Add secret**。
2. **立即测试手机弹窗**：
   - 点击仓库顶部的 **`Actions`** 标签页 $\rightarrow$ 点击左侧 **`US Market Timing Daily Alert`** $\rightarrow$ 点击右侧 **`Run workflow`** 按钮。
   - 等待约 10 秒，你的安卓手机就会立即收到第一条实时美股信号推送！

> **提示**：GitHub Actions 免费定时任务在整点/半点高峰期偶尔会有 3~10 分钟排队延迟（通常在 22:30~22:40 之间送达），完全不影响看盘与操作。
