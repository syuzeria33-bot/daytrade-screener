#!/usr/bin/env python3
"""マーケット指数モニター - 日経/TOPIX/ドル円/VIX/S&P500/半導体"""
import yfinance as yf
import time
import sys
import os
from datetime import datetime
import warnings
warnings.filterwarnings("ignore")

INDICES = {
    "^N225":   {"name": "日経225      ", "currency": ""},
    "^TPX":    {"name": "TOPIX        ", "currency": ""},
    "JPY=X":   {"name": "USD/JPY      ", "currency": ""},
    "EURJPY=X":{"name": "EUR/JPY      ", "currency": ""},
    "^GSPC":   {"name": "S&P500       ", "currency": "$"},
    "^DJI":    {"name": "NYダウ        ", "currency": "$"},
    "^IXIC":   {"name": "NASDAQ       ", "currency": "$"},
    "^SOX":    {"name": "SOX半導体     ", "currency": "$"},
    "^VIX":    {"name": "VIX恐怖指数   ", "currency": ""},
    "GC=F":    {"name": "GOLD         ", "currency": "$"},
    "CL=F":    {"name": "WTI原油       ", "currency": "$"},
    "^TNX":    {"name": "米10年利回り   ", "currency": ""},
}

prev_prices = {}

def sparkline(values, width=15):
    if not values or len(values) < 2:
        return " " * width
    mn, mx = min(values), max(values)
    rng = mx - mn if mx != mn else 1
    chars = "▁▂▃▄▅▆▇█"
    result = ""
    step = max(1, len(values) // width)
    sampled = values[::step][-width:]
    for v in sampled:
        idx = int((v - mn) / rng * (len(chars) - 1))
        result += chars[idx]
    return result

def main():
    os.system("clear")
    print("\033[97;40m")
    print("╔════════════════════════════════════════════════════════════════╗")
    print("║  ███╗   ███╗ █████╗ ██████╗ ██╗  ██╗███████╗████████╗       ║")
    print("║  ████╗ ████║██╔══██╗██╔══██╗██║ ██╔╝██╔════╝╚══██╔══╝       ║")
    print("║  ██╔████╔██║███████║██████╔╝█████╔╝ █████╗     ██║          ║")
    print("║  ██║╚██╔╝██║██╔══██║██╔══██╗██╔═██╗ ██╔══╝     ██║          ║")
    print("║  ██║ ╚═╝ ██║██║  ██║██║  ██║██║  ██╗███████╗   ██║          ║")
    print("║  ╚═╝     ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝╚══════╝   ╚═╝ OVERVIEW║")
    print("╚════════════════════════════════════════════════════════════════╝")
    print("\033[0m")

    history_data = {t: [] for t in INDICES}
    cycle = 0

    while True:
        cycle += 1
        now = datetime.now().strftime("%H:%M:%S")

        sys.stdout.write(f"\033[12;0H")
        print(f"\033[96m  [{now}] GLOBAL MARKET OVERVIEW  cycle #{cycle}\033[0m")
        print(f"  {'═' * 70}")
        print(f"  {'INDEX':<16} {'PRICE':>14} {'CHG':>9} {'SPARK':>17}  STATUS")
        print(f"  {'─' * 70}")

        for ticker, info in INDICES.items():
            try:
                stock = yf.Ticker(ticker)
                hist = stock.history(period="5d", interval="1h")
                if hist.empty:
                    print(f"  {info['name']:<16} {'---':>14}")
                    continue

                current = hist["Close"].iloc[-1]
                prices = hist["Close"].tolist()[-30:]
                history_data[ticker] = prices

                prev = prev_prices.get(ticker, current)
                day_open = hist["Close"].iloc[0] if len(hist) > 0 else current
                change_pct = ((current - prev) / prev * 100) if prev else 0

                prev_prices[ticker] = current

                if change_pct > 0.05:
                    color = "\033[92m"
                    arrow = "▲"
                elif change_pct < -0.05:
                    color = "\033[91m"
                    arrow = "▼"
                else:
                    color = "\033[97m"
                    arrow = "─"

                spark = sparkline(prices)

                # ステータス
                if ticker == "^VIX":
                    if current > 30:
                        status = "\033[91m⚠ PANIC\033[0m"
                    elif current > 20:
                        status = "\033[93m! CAUTION\033[0m"
                    else:
                        status = "\033[92m✓ CALM\033[0m"
                elif "JPY" in ticker or "=X" in ticker:
                    if change_pct > 0.3:
                        status = "\033[91m円安↑\033[0m"
                    elif change_pct < -0.3:
                        status = "\033[92m円高↓\033[0m"
                    else:
                        status = "\033[97m安定\033[0m"
                else:
                    if change_pct > 1:
                        status = "\033[92m🔥 RALLY\033[0m"
                    elif change_pct < -1:
                        status = "\033[91m💧 SELL-OFF\033[0m"
                    elif change_pct > 0.3:
                        status = "\033[92m↑ BULL\033[0m"
                    elif change_pct < -0.3:
                        status = "\033[91m↓ BEAR\033[0m"
                    else:
                        status = "\033[97m  FLAT\033[0m"

                cur = info["currency"]
                if current > 10000:
                    price_str = f"{cur}{current:>12,.0f}"
                elif current > 100:
                    price_str = f"{cur}{current:>12,.2f}"
                else:
                    price_str = f"{cur}{current:>12,.3f}"

                print(f"  {color}{info['name']:<16} {price_str} {arrow}{change_pct:>+6.2f}%  \033[96m{spark}\033[0m  {status}")

            except Exception:
                print(f"  {info['name']:<16} {'ERROR':>14}")

        print(f"  {'═' * 70}")

        # 市場状態
        hour = datetime.now().hour
        minute = datetime.now().minute
        if 9 <= hour < 11 or (hour == 11 and minute <= 30):
            market_status = "\033[92m● 東証 前場 OPEN\033[0m"
        elif (hour == 12 and minute >= 30) or (12 < hour < 15):
            market_status = "\033[92m● 東証 後場 OPEN\033[0m"
        elif 23 <= hour or hour < 6:
            market_status = "\033[92m● NY市場 OPEN\033[0m"
        else:
            market_status = "\033[93m○ 東証 CLOSED\033[0m"

        print(f"  {market_status}  |  \033[90mNext refresh: {60}s\033[0m")

        time.sleep(60)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n  Stopped.")
