import json
import os
import urllib.request
from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo

SH_TZ = ZoneInfo("Asia/Shanghai")
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
}


def fetch_csi300_kline_and_quote():
    # 1. 腾讯实时行情（精准获取盘中现价、涨跌幅、以及交易日期以自动识别中国节假日调休）
    req_qt = urllib.request.Request("https://qt.gtimg.cn/q=sh000300", headers=HEADERS)
    with urllib.request.urlopen(req_qt, timeout=15) as r:
        raw_qt = r.read().decode("gbk", errors="replace")
    parts = raw_qt.split("~")
    live_price = float(parts[3])
    pct_chg = float(parts[32])
    quote_time_str = parts[30]  # e.g. "20261201161410"
    quote_date_fmt = f"{quote_time_str[:4]}-{quote_time_str[4:6]}-{quote_time_str[6:8]}"

    # 2. 腾讯日K线（320个交易日，计算精准 MA200 与 日线 RSI14）
    url_day = "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=sh000300,day,,,320,"
    req_d = urllib.request.Request(url_day, headers=HEADERS)
    with urllib.request.urlopen(req_d, timeout=15) as r:
        dd = json.loads(r.read().decode("utf-8"))
    day_bars = dd["data"]["sh000300"]["day"]
    by_day = {b[0]: float(b[2]) for b in day_bars}
    by_day[quote_date_fmt] = live_price
    day_dates = sorted(by_day.keys())
    day_closes = [by_day[d] for d in day_dates]

    # 3. 腾讯周K线（100周，计算精准 周线 RSI14）
    url_wk = "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=sh000300,week,,,100,"
    req_w = urllib.request.Request(url_wk, headers=HEADERS)
    with urllib.request.urlopen(req_w, timeout=15) as r:
        dw = json.loads(r.read().decode("utf-8"))
    wk_bars = dw["data"]["sh000300"]["week"]
    wk_closes = [float(b[2]) for b in wk_bars]
    if wk_bars:
        last_wk_date = datetime.strptime(wk_bars[-1][0], "%Y-%m-%d").date()
        q_date = datetime.strptime(quote_date_fmt, "%Y-%m-%d").date()
        if last_wk_date.isocalendar()[:2] == q_date.isocalendar()[:2]:
            wk_closes[-1] = live_price
        elif q_date > last_wk_date:
            wk_closes.append(live_price)

    return {
        "live_price": live_price,
        "pct_chg": pct_chg,
        "quote_date": quote_date_fmt,
        "day_closes": day_closes,
        "wk_closes": wk_closes,
    }


def fetch_valuation():
    """获取沪深300近10年PE估值分位点及中证红利股息率（雪球蛋卷公开接口）"""
    out = {
        "pe": None,
        "pe_pct": None,
        "csi300_div": None,
        "div_index_yield": None,
    }
    try:
        req = urllib.request.Request("https://danjuanfunds.com/djapi/index_eva/dj", headers=HEADERS)
        with urllib.request.urlopen(req, timeout=15) as r:
            d = json.loads(r.read().decode("utf-8"))
        for it in d.get("data", {}).get("items", []):
            code = it.get("index_code")
            if code == "SH000300":
                out["pe"] = float(it["pe"]) if it.get("pe") is not None else None
                out["pe_pct"] = float(it["pe_percentile"]) * 100.0 if it.get("pe_percentile") is not None else None
                out["csi300_div"] = float(it["yeild"]) * 100.0 if it.get("yeild") is not None else None
            elif code == "SH000922":
                out["div_index_yield"] = float(it["yeild"]) * 100.0 if it.get("yeild") is not None else None
    except Exception as e:
        print("Valuation API warning:", e)
    return out


def calc_sma(prices, window=200):
    return sum(prices[-window:]) / float(window)


def calc_rsi14(prices):
    period = 14
    ag = sum(max(prices[i] - prices[i - 1], 0.0) for i in range(1, period + 1)) / period
    al = sum(max(prices[i - 1] - prices[i], 0.0) for i in range(1, period + 1)) / period
    for i in range(period + 1, len(prices)):
        diff = prices[i] - prices[i - 1]
        ag = (ag * (period - 1) + max(diff, 0.0)) / period
        al = (al * (period - 1) + max(-diff, 0.0)) / period
    return 100.0 if al == 0 else 100.0 - 100.0 / (1.0 + ag / al)


def ashare_calendar_status(today_sh, quote_date_str, last_done_month):
    is_trading_today = (quote_date_str == str(today_sh))

    # 计算本月剩余工作日（周一至周五）及国庆前最后一个交易日（9月30日）
    end_d = (
        date(today_sh.year, today_sh.month + 1, 1) - timedelta(days=1)
        if today_sh.month < 12
        else date(today_sh.year, 12, 31)
    )
    last_wd = end_d
    # 9月30日通常是国庆长假前最后一个A股交易日（虽然10月才放假，9月不受影响，但若月底恰逢周末则前移）
    while last_wd.weekday() >= 5:
        last_wd -= timedelta(days=1)

    rem_weekdays = 0
    cur = today_sh
    while cur <= last_wd:
        if cur.weekday() < 5:
            rem_weekdays += 1
        cur += timedelta(days=1)

    cur_ym = today_sh.strftime("%Y-%m")
    prev_month_last = date(today_sh.year, today_sh.month, 1) - timedelta(days=1)
    prev_ym = prev_month_last.strftime("%Y-%m")

    # 判定是否为【月度例行操作日】：
    # 1) 今天是本月最后一个工作日且正常开市；
    # 2) 或者上月底因春节等长假休市未触发月检，今天是节后首个交易日（自动补发月检！）
    missed_prev_month = (
        is_trading_today
        and today_sh.day <= 10
        and last_done_month != ""
        and last_done_month < prev_ym
    )
    is_month_end_check = is_trading_today and ((today_sh == last_wd) or missed_prev_month)

    return {
        "today": str(today_sh),
        "cur_ym": cur_ym,
        "is_trading_today": is_trading_today,
        "is_month_end_check": is_month_end_check,
        "missed_prev_holiday_makeup": missed_prev_month,
        "month_last_weekday": str(last_wd),
        "remaining_weekdays": rem_weekdays,
    }


def evaluate_ashare(mkt, val, cal):
    price = mkt["live_price"]
    pct_chg = mkt["pct_chg"]
    ma200 = calc_sma(mkt["day_closes"], 200)
    diff_ma200 = (price - ma200) / ma200 * 100.0
    d_rsi = calc_rsi14(mkt["day_closes"])
    w_rsi = calc_rsi14(mkt["wk_closes"])
    pe = val["pe"]
    pe_pct = val["pe_pct"]

    if pe_pct is None:
        zone_tag = "估值暂缺（仅参考RSI与均线）"
    elif pe_pct < 15.0:
        zone_tag = f"💎 极度冰点区（近10年分位 {pe_pct:.1f}% < 15%）"
    elif pe_pct < 30.0:
        zone_tag = f"🟢 绿色低估区（近10年分位 {pe_pct:.1f}% < 30%）"
    elif pe_pct < 75.0:
        zone_tag = f"🟡 黄色正常区（近10年分位 {pe_pct:.1f}%，处于 30%~75% 之间）"
    elif pe_pct < 80.0:
        zone_tag = f"🟠 偏热高估区（近10年分位 {pe_pct:.1f}% >= 75%）"
    else:
        zone_tag = f"🔴 红色泡沫区（近10年分位 {pe_pct:.1f}% >= 80%）"

    triggered = False

    # 一、先判断突发日度极值（无论月中还是月底，极值优先响应）
    if d_rsi >= 80.0 or w_rsi >= 75.0:
        triggered = True
        short_act = "🟠 触发【疯牛脉冲止盈】 -> 今日15:00前卖出一半(50%)！"
        how_to = (
            "打开招行App，在今日 15:00 收盘前，将持有的【易方达沪深300联接(110020) / 招商中证A500联接(022455)】"
            "**赎回已满7天份额的 50%**，资金转入【招商鑫悦中短债(006630) / 朝朝宝】落袋为安！"
        )
    elif d_rsi <= 28.0:
        triggered = True
        short_act = "🟢 触发【恐慌踩踏黄金坑】 -> 今日15:00前逢低加仓一笔！"
        how_to = (
            "市场出现罕见超卖踩踏（日线RSI<=28）！可在今日 15:00 前打开招行App，从【朝朝宝 / 短债006630】"
            "抽出一份资金买入【沪深300联接(110020) 或 中证A500联接(022455)】捡便宜筹码。"
        )
    # 二、若为月底例行检查日，给出完整月度定投与调仓操作指南
    elif cal["is_month_end_check"]:
        triggered = True
        if pe_pct is not None and pe_pct < 15.0:
            short_act = "💎 【月底操作：重拳抄底加满至 100%】"
            how_to = (
                "当前处于十年罕见的极度低估冰点！请在今日 15:00 前打开招行App，把短债(006630)/朝朝宝中预留给A股宽基的子弹"
                "**全部买入 110020 或 022455（加满至宽基波段桶的 100%）**，买完安心锁仓。"
            )
        elif pe_pct is not None and pe_pct < 30.0:
            short_act = "🟢 【月底操作：执行本月定投买入】"
            how_to = (
                "当前处于绿色低估攒筹码区（PE分位<30%）。若你的宽基波段仓位尚未满 75%~80%，"
                "请在今日 15:00 前在招行买入本月定投份额（110020 或 022455）；若已满 80% 则持有不动。"
            )
        elif pe_pct is not None and pe_pct >= 80.0:
            short_act = "🔴 【月底操作：泡沫高估，清仓撤退！】"
            how_to = (
                "当前已进入红色高估泡沫区（PE分位>=80%）！请在今日 15:00 前将已满7天的宽基份额（110020/022455）"
                "**全部赎回（或仅留10%观察仓）**，换入招行纯债（006629 / 003376）锁住牛市胜果！"
            )
        elif (pe_pct is not None and pe_pct >= 75.0):
            short_act = "🟠 【月底操作：估值偏贵，止盈减仓 50%】"
            how_to = (
                "当前估值偏热（PE分位 75%~80%）。若你当前仍处于重仓状态，请在今日 15:00 前赎回一半（50%）已满7天的宽基份额，"
                "转入招行纯债（006630/006629）锁定利润。"
            )
        elif price < ma200 and (pe_pct is not None and pe_pct >= 60.0):
            short_act = "🟠 【月底操作：中高估值破均线，控仓防守（不新买）】"
            how_to = (
                "估值处于中高位(PE分位>=60%)且跌破200日均线。**若你手里仍重仓宽基**，建议在今日15:00前减仓至 30% 以内转入招行纯债(006630)避险；"
                "**若你目前空仓或轻仓**，本月暂停买入宽基，新钱继续存「朝朝宝」或短债等跌回绿色低估区(<30%)。"
            )
        else:
            short_act = "⚪ 【月底操作：不买也不卖（躺平持有）】"
            how_to = (
                "当前处于黄色正常估值区（既不便宜也不泡沫）。**手里已有的宽基筹码继续拿着不动**；"
                "本月新发工资/闲钱**暂停买入宽基**，直接存入招行「朝朝宝」或中短债（006630）吃利息攒子弹。"
            )
    # 三、普通交易日且无极值：纯数据播报，无需操作
    else:
        short_act = "⚪ 今日不操作（仅数据播报）"
        how_to = "未触发日线极值（28 < 日RSI < 80 且 周RSI < 75），定投与估值评估留待月底检查日操作。"

    div_note = ""
    if val["div_index_yield"] is not None:
        dy = val["div_index_yield"]
        if dy < 3.5:
            div_note = f"⚠️ 中证红利股息率 `{dy:.2f}%` (<3.5% 过热预警！可考虑将红利底仓 007466 止盈一半)"
        else:
            div_note = f"中证红利股息率 `{dy:.2f}%` (>=3.5% 健康，红利底仓 `007466` 继续安心长拿收息)"

    return {
        "price": price,
        "pct_chg": pct_chg,
        "ma200": ma200,
        "diff_ma200": diff_ma200,
        "d_rsi": d_rsi,
        "w_rsi": w_rsi,
        "pe": pe,
        "pe_pct": pe_pct,
        "zone_tag": zone_tag,
        "triggered": triggered,
        "short_act": short_act,
        "how_to": how_to,
        "div_note": div_note,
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


def send_notifications(title, md_body, plain_body, highlight):
    sent = []
    token = os.environ.get("PUSHPLUS_TOKEN", "").strip()
    if token:
        res = post_json(
            "https://www.pushplus.plus/send",
            {"token": token, "title": title, "content": md_body, "template": "markdown"},
        )
        sent.append(f"PushPlus: {res[:100]}")

    sckey = os.environ.get("SERVERCHAN_SENDKEY", "").strip()
    if sckey:
        res = post_json(
            f"https://sctapi.ftqq.com/{sckey}.send",
            {"title": title, "desp": md_body},
        )
        sent.append(f"ServerChan: {res[:100]}")

    feishu = os.environ.get("FEISHU_WEBHOOK", "").strip()
    if feishu:
        res = post_json(
            feishu,
            {
                "msg_type": "interactive",
                "card": {
                    "header": {
                        "title": {"tag": "plain_text", "content": title},
                        "template": "orange" if highlight else "turquoise",
                    },
                    "elements": [{"tag": "markdown", "content": md_body}],
                },
            },
        )
        sent.append(f"Feishu: {res[:100]}")

    wecom = os.environ.get("WECOM_WEBHOOK", "").strip()
    if wecom:
        res = post_json(
            wecom,
            {"msgtype": "markdown", "markdown": {"content": f"### {title}\n{md_body}"}},
        )
        sent.append(f"WeCom: {res[:100]}")

    ding = os.environ.get("DINGTALK_WEBHOOK", "").strip()
    if ding:
        res = post_json(
            ding,
            {"msgtype": "markdown", "markdown": {"title": title, "text": f"### {title}\n{md_body}"}},
        )
        sent.append(f"DingTalk: {res[:100]}")

    ntfy_topic = os.environ.get("NTFY_TOPIC", "").strip()
    if ntfy_topic:
        ntfy_server = os.environ.get("NTFY_SERVER", "https://ntfy.sh").rstrip("/")
        res = post_json(
            ntfy_server,
            {
                "topic": ntfy_topic,
                "title": title,
                "message": plain_body,
                "priority": 4 if highlight else 3,
            },
        )
        sent.append(f"ntfy: {res[:100]}")

    tg_token = os.environ.get("TG_BOT_TOKEN", "").strip()
    tg_chat = os.environ.get("TG_CHAT_ID", "").strip()
    if tg_token and tg_chat:
        res = post_json(
            f"https://api.telegram.org/bot{tg_token}/sendMessage",
            {"chat_id": tg_chat, "text": f"{title}\n\n{plain_body}"},
        )
        sent.append(f"Telegram: {res[:100]}")

    return sent


def main():
    now_sh = datetime.now(SH_TZ)
    state_file = ".ashare_month_checked"
    last_done_ym = ""
    if os.path.exists(state_file):
        with open(state_file) as f:
            last_done_ym = f.read().strip()

    mkt = fetch_csi300_kline_and_quote()
    cal = ashare_calendar_status(now_sh.date(), mkt["quote_date"], last_done_ym)

    # 若今日A股因法定节假日休市，定时运行自动静默跳过（手动测试 Run workflow 仍正常展示数据）
    if (not cal["is_trading_today"]) and os.environ.get("GITHUB_EVENT_NAME") == "schedule":
        print(f"今日 ({cal['today']}) A股休市（最新行情日期 {mkt['quote_date']}），静默跳过推送。")
        return

    val = fetch_valuation()
    res = evaluate_ashare(mkt, val, cal)

    pe_short = f"PE分位{res['pe_pct']:.0f}%" if res["pe_pct"] is not None else f"日RSI {res['d_rsi']:.0f}"
    if cal["is_month_end_check"]:
        headline = f"[美股择时·A股宽基] 📅 月底操作评估：{res['short_act']}"
    elif res["triggered"]:
        headline = f"🚨 [美股择时·A股宽基] {res['short_act']}"
    else:
        headline = f"[美股择时·A股宽基] 今日不操作 ({pe_short} | 沪深300 {res['pct_chg']:+.2f}%)"

    # 注意标题保留关键字“美股择时”以兼容钉钉单机器人同一关键词过滤
    cal_desc = (
        "📅 **本月最后一个交易日（月底例行评估！）**"
        if cal["is_month_end_check"]
        else f"普通交易日（距月底检查 `{cal['month_last_weekday']}` 剩 `{cal['remaining_weekdays']}` 个工作日）"
    )
    if not cal["is_trading_today"]:
        cal_desc = f"当前非盘中交易日（展示最近收盘日 `{mkt['quote_date']}` 数据）"

    pe_line = (
        f"PE `{res['pe']:.2f}` | {res['zone_tag']}"
        if res["pe"] is not None and res["pe_pct"] is not None
        else res["zone_tag"]
    )
    ma_pos = "线上" if res["diff_ma200"] >= 0 else "线下"

    md_lines = [
        f"- **推送时间**：{now_sh.strftime('%Y-%m-%d %H:%M')} *(招行场外基金 15:00 截止当日申赎)*",
        f"- **交易日历**：{cal_desc}",
        "",
        "---",
        "#### 沪深300 宽基波段仓 *(招行 `110020` / 中证A500 `022455`)*",
        f"- **今日结论**：**{res['short_act']}**",
        f"- **具体怎么操作**：{res['how_to']}",
        f"- **估值红绿灯**：{pe_line}",
        f"- **行情与情绪**：点位 `{res['price']:.2f}` (`{res['pct_chg']:+.2f}%`) | MA200 `{res['ma200']:.2f}` (`{res['diff_ma200']:+.2f}%` {ma_pos})",
        f"- **超买超卖指标**：日线 RSI `{res['d_rsi']:.1f}` *(<=28抄底 / >=80止盈)* | 周线 RSI `{res['w_rsi']:.1f}` *(>=75止盈)*",
    ]
    if res["div_note"]:
        md_lines.extend(["", "---", f"- **顺带看一眼红利底仓**：{res['div_note']}"])

    plain_lines = [
        f"日历: {cal_desc}",
        f"结论: {res['short_act']}",
        f"操作指南: {res['how_to']}",
        f"估值: {pe_line}",
        f"沪深300: {res['price']:.2f} ({res['pct_chg']:+.2f}%) | MA200 {res['ma200']:.2f} ({res['diff_ma200']:+.2f}% {ma_pos})",
        f"情绪: 日RSI {res['d_rsi']:.1f} | 周RSI {res['w_rsi']:.1f}",
    ]
    if res["div_note"]:
        plain_lines.append(f"红利底仓: {res['div_note']}")

    md_body = "\n".join(md_lines)
    plain_body = "\n".join(plain_lines)

    print(headline)
    print("=" * 65)
    print(plain_body)
    print("=" * 65)

    sent = send_notifications(headline, md_body, plain_body, res["triggered"])
    if sent:
        print("推送结果:", " | ".join(sent))
    else:
        print("未配置推送环境变量，仅在控制台打印结果。")

    if cal["is_month_end_check"]:
        with open(state_file, "w") as f:
            f.write(cal["cur_ym"])


if __name__ == "__main__":
    main()
