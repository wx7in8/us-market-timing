import json
import os
import urllib.request
from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo

NY_TZ = ZoneInfo("America/New_York")
SH_TZ = ZoneInfo("Asia/Shanghai")


def easter_sunday(y):
    a = y % 19
    b, c = divmod(y, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return date(y, month, day + 1)


def nth_weekday(y, m, wd, n):
    d = date(y, m, 1)
    return d + timedelta(days=(wd - d.weekday()) % 7 + 7 * (n - 1))


def last_weekday(y, m, wd):
    d = date(y, m + 1, 1) - timedelta(days=1) if m < 12 else date(y, 12, 31)
    return d - timedelta(days=(d.weekday() - wd) % 7)


def observed(d):
    if d.weekday() == 5:
        return d - timedelta(days=1)
    if d.weekday() == 6:
        return d + timedelta(days=1)
    return d


def nyse_holidays(y):
    hols = {
        observed(date(y, 1, 1)),
        nth_weekday(y, 1, 0, 3),
        nth_weekday(y, 2, 0, 3),
        easter_sunday(y) - timedelta(days=2),
        last_weekday(y, 5, 0),
        observed(date(y, 6, 19)),
        observed(date(y, 7, 4)),
        nth_weekday(y, 9, 0, 1),
        nth_weekday(y, 11, 3, 4),
        observed(date(y, 12, 25)),
    }
    if date(y + 1, 1, 1).weekday() == 5:
        hols.add(date(y, 12, 31))
    return hols


def calendar_status(ny_date):
    hols = nyse_holidays(ny_date.year)
    is_holiday = ny_date in hols
    is_weekend = ny_date.weekday() >= 5
    is_trading_day = (not is_weekend) and (not is_holiday)

    end_d = (
        date(ny_date.year, ny_date.month + 1, 1) - timedelta(days=1)
        if ny_date.month < 12
        else date(ny_date.year, 12, 31)
    )
    last_td = end_d
    while last_td.weekday() >= 5 or last_td in hols:
        last_td -= timedelta(days=1)

    rem_days = 0
    cur = ny_date
    while cur <= last_td:
        if cur.weekday() < 5 and cur not in hols:
            rem_days += 1
        cur += timedelta(days=1)

    return {
        "ny_date": str(ny_date),
        "is_trading_day": is_trading_day,
        "is_holiday": is_holiday,
        "is_month_end_trading_day": is_trading_day and (ny_date == last_td),
        "month_last_trading_day": str(last_td),
        "remaining_trading_days": rem_days,
    }


def fetch_series(sym):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=2y&interval=1d"
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
    }
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    res = data["chart"]["result"][0]
    meta = res["meta"]
    ts_list = res["timestamp"]
    closes = res["indicators"]["quote"][0]["close"]

    by_date = {}
    for t, c in zip(ts_list, closes):
        if c is None:
            continue
        d_str = datetime.fromtimestamp(t, tz=NY_TZ).strftime("%Y-%m-%d")
        by_date[d_str] = float(c)

    reg_price = meta.get("regularMarketPrice")
    reg_time = meta.get("regularMarketTime")
    if reg_price is not None and reg_time is not None:
        reg_d = datetime.fromtimestamp(reg_time, tz=NY_TZ).strftime("%Y-%m-%d")
        by_date[reg_d] = float(reg_price)

    pre_price = meta.get("preMarketPrice")
    pre_time = meta.get("preMarketTime")
    now_ny_str = datetime.now(NY_TZ).strftime("%Y-%m-%d")
    if now_ny_str not in by_date and pre_price is not None and pre_time is not None:
        pre_d = datetime.fromtimestamp(pre_time, tz=NY_TZ).strftime("%Y-%m-%d")
        if pre_d == now_ny_str:
            by_date[now_ny_str] = float(pre_price)

    ordered_dates = sorted(by_date.keys())
    ordered_prices = [by_date[d] for d in ordered_dates]
    return ordered_dates, ordered_prices


def calc_sma200(prices):
    return sum(prices[-200:]) / 200.0


def calc_rsi14(prices):
    period = 14
    ag = sum(max(prices[i] - prices[i - 1], 0.0) for i in range(1, period + 1)) / period
    al = sum(max(prices[i - 1] - prices[i], 0.0) for i in range(1, period + 1)) / period
    for i in range(period + 1, len(prices)):
        diff = prices[i] - prices[i - 1]
        ag = (ag * (period - 1) + max(diff, 0.0)) / period
        al = (al * (period - 1) + max(-diff, 0.0)) / period
    return 100.0 if al == 0 else 100.0 - 100.0 / (1.0 + ag / al)


def evaluate_bucket(short_name, etf_hint, prices, vix_val, cal):
    price = prices[-1]
    ma200 = calc_sma200(prices)
    rsi14 = calc_rsi14(prices)
    diff_pct = (price - ma200) / ma200 * 100.0
    triggered = False

    if not cal["is_trading_day"]:
        action = "⚪ 不操作（美股休市）"
        detail = "今日美股节假日休市"
    elif cal["is_month_end_trading_day"]:
        triggered = True
        if vix_val >= 35.0 or rsi14 <= 30.0:
            action = "🟢 月末+恐慌抄底 -> 买满 100%"
            detail = "触发恐慌买点，全仓买入股票"
        elif price >= ma200:
            if rsi14 >= 75.0:
                action = "🟡 月末偏热 -> 维持 70% 股票"
                detail = "均线上方但 RSI>=75 偏热，留 30% 短债"
            else:
                action = "🟢 月末复位 -> 调至 100% 满仓"
                detail = "稳居 200日均线上方，恢复/保持 100%（已满仓则不动）"
        else:
            action = "🔴 月末破位防守 -> 降至 30% 底仓"
            detail = "月末跌破 200日均线，卖至 30% 底仓 + 70% 短债(SGOV)"
    else:
        if vix_val >= 35.0 or rsi14 <= 30.0:
            triggered = True
            action = "🟢 触发【恐慌抄底】 -> 买满 100%！"
            detail = "把短债(SGOV)全换股票加满至 100%（已满仓则拿稳不动）"
        elif rsi14 >= 78.0:
            triggered = True
            action = "🟠 触发【过热止盈】 -> 减至 70%！"
            detail = "若当前 100% 满仓，卖出 30% 换短债(SGOV)"
        else:
            action = "⚪ 不操作（维持原仓位）"
            detail = "日常无极值触发，200日均线留待月底检查"

    return {
        "name": short_name,
        "hint": etf_hint,
        "price": price,
        "ma200": ma200,
        "diff_pct": diff_pct,
        "rsi14": rsi14,
        "triggered": triggered,
        "action": action,
        "detail": detail,
    }


def post_json(url, payload):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.read().decode("utf-8", errors="replace")


def send_notifications(title, md_body, plain_body, any_triggered):
    sent = []

    # 1. PushPlus (微信推送加 - 国内安卓最省心)
    token = os.environ.get("PUSHPLUS_TOKEN", "").strip()
    if token:
        res = post_json(
            "https://www.pushplus.plus/send",
            {"token": token, "title": title, "content": md_body, "template": "markdown"},
        )
        sent.append(f"PushPlus: {res[:120]}")

    # 2. Server酱 (微信服务号推送)
    sckey = os.environ.get("SERVERCHAN_SENDKEY", "").strip()
    if sckey:
        res = post_json(
            f"https://sctapi.ftqq.com/{sckey}.send",
            {"title": title, "desp": md_body},
        )
        sent.append(f"ServerChan: {res[:120]}")

    # 3. 飞书群机器人 Webhook
    feishu = os.environ.get("FEISHU_WEBHOOK", "").strip()
    if feishu:
        res = post_json(
            feishu,
            {
                "msg_type": "interactive",
                "card": {
                    "header": {
                        "title": {"tag": "plain_text", "content": title},
                        "template": "orange" if any_triggered else "blue",
                    },
                    "elements": [{"tag": "markdown", "content": md_body}],
                },
            },
        )
        sent.append(f"Feishu: {res[:120]}")

    # 4. 企业微信群机器人 Webhook
    wecom = os.environ.get("WECOM_WEBHOOK", "").strip()
    if wecom:
        res = post_json(
            wecom,
            {"msgtype": "markdown", "markdown": {"content": f"### {title}\n{md_body}"}},
        )
        sent.append(f"WeCom: {res[:120]}")

    # 5. 钉钉群机器人 Webhook (关键词设为：美股择时)
    ding = os.environ.get("DINGTALK_WEBHOOK", "").strip()
    if ding:
        res = post_json(
            ding,
            {
                "msgtype": "markdown",
                "markdown": {"title": title, "text": f"### {title}\n{md_body}"},
            },
        )
        sent.append(f"DingTalk: {res[:120]}")

    # 6. ntfy App (安卓开源通知 App)
    ntfy_topic = os.environ.get("NTFY_TOPIC", "").strip()
    if ntfy_topic:
        ntfy_server = os.environ.get("NTFY_SERVER", "https://ntfy.sh").rstrip("/")
        res = post_json(
            ntfy_server,
            {
                "topic": ntfy_topic,
                "title": title,
                "message": plain_body,
                "priority": 4 if any_triggered else 3,
            },
        )
        sent.append(f"ntfy: {res[:120]}")

    # 7. Telegram Bot
    tg_token = os.environ.get("TG_BOT_TOKEN", "").strip()
    tg_chat = os.environ.get("TG_CHAT_ID", "").strip()
    if tg_token and tg_chat:
        res = post_json(
            f"https://api.telegram.org/bot{tg_token}/sendMessage",
            {"chat_id": tg_chat, "text": f"{title}\n\n{plain_body}"},
        )
        sent.append(f"Telegram: {res[:120]}")

    return sent


def main():
    now_sh = datetime.now(SH_TZ)
    now_ny = datetime.now(NY_TZ)
    cal = calendar_status(now_ny.date())

    # 若今日美股节假日休市且非强制测试，默认跳过打扰（可通过 SEND_ON_HOLIDAY=1 开启休市提醒）
    if (not cal["is_trading_day"]) and os.environ.get("SEND_ON_HOLIDAY", "0") != "1" and os.environ.get("GITHUB_EVENT_NAME") == "schedule":
        print(f"今日 ({cal['ny_date']}) 美股节假日休市，定时任务静默跳过。")
        return

    _, spy_p = fetch_series("SPY")
    _, qqq_p = fetch_series("QQQ")
    _, vix_p = fetch_series("%5EVIX")
    vix_val = vix_p[-1]

    spy_r = evaluate_bucket("标普500 (SPY)", "VOO / 标普QDII", spy_p, vix_val, cal)
    qqq_r = evaluate_bucket("纳指100 (QQQ)", "QQQM / 纳指QDII", qqq_p, vix_val, cal)

    any_triggered = spy_r["triggered"] or qqq_r["triggered"]
    if not cal["is_trading_day"]:
        headline = "[美股择时] 今日美股休市 · 不操作"
    elif cal["is_month_end_trading_day"]:
        headline = f"[美股择时] 📅 月末检查日！标普:{spy_r['action'][:8]} | 纳指:{qqq_r['action'][:8]}"
    elif any_triggered:
        headline = "🚨 [美股择时] 今晚触发买卖信号！请查看操作"
    else:
        headline = f"[美股择时] 今晚不操作 (VIX {vix_val:.1f})"

    day_tag = (
        "📅 **当月最后一个交易日（月末例行检查！）**"
        if cal["is_month_end_trading_day"]
        else f"普通交易日（距月末检查 `{cal['month_last_trading_day']}` 剩 `{cal['remaining_trading_days']}` 个交易日）"
    )

    md_lines = [
        f"- **检查时间**：{now_sh.strftime('%Y-%m-%d %H:%M')} (北京时间)",
        f"- **美股日历**：`{cal['ny_date']}` · {day_tag}",
        f"- **VIX 恐慌指数**：**`{vix_val:.2f}`** *(>=35 触发恐慌抄底)*",
        "",
        "---",
    ]
    rem_n = cal["remaining_trading_days"]
    plain_cal_note = "月末检查日!" if cal["is_month_end_trading_day"] else f"距月末剩{rem_n}天"
    plain_lines = [
        f"美股日期: {cal['ny_date']} ({plain_cal_note})",
        f"VIX 指数: {vix_val:.2f} (>=35抄底)",
        "",
    ]

    for r in (spy_r, qqq_r):
        pos_str = "线上" if r["diff_pct"] >= 0 else "线下"
        md_lines.extend(
            [
                f"#### {r['name']} *(操作 {r['hint']})*",
                f"- **指令**：**{r['action']}**",
                f"- **指标**：现价 `{r['price']:.2f}` | MA200 `{r['ma200']:.2f}` (`{r['diff_pct']:+.2f}%` {pos_str}) | RSI `{r['rsi14']:.1f}`",
                f"- **说明**：{r['detail']}",
                "",
            ]
        )
        plain_lines.extend(
            [
                f"【{r['name']}】{r['action']}",
                f"  现价 {r['price']:.2f} | MA200 {r['ma200']:.2f} ({r['diff_pct']:+.2f}% {pos_str}) | RSI {r['rsi14']:.1f}",
                f"  说明: {r['detail']}",
                "",
            ]
        )

    md_body = "\n".join(md_lines).strip()
    plain_body = "\n".join(plain_lines).strip()

    print(headline)
    print("=" * 60)
    print(plain_body)
    print("=" * 60)

    sent = send_notifications(headline, md_body, plain_body, any_triggered)
    if sent:
        print("推送结果:", " | ".join(sent))
    else:
        print("未检测到推送密钥环境变量，仅在控制台输出结果。")


if __name__ == "__main__":
    main()
