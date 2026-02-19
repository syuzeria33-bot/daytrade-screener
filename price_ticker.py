#!/usr/bin/env python3
"""リアルタイム株価ティッカー - マトリックス風"""
import yfinance as yf
import time
import sys
import os
from datetime import datetime
import warnings
warnings.filterwarnings("ignore")

TICKERS = {
    "8035.T": "東エレク", "8316.T": "三井住友", "6146.T": "ディスコ",
    "6857.T": "アドテスト", "7011.T": "三菱重工", "6920.T": "レーザー",
    "6098.T": "リクルート", "8766.T": "東京海上", "6586.T": "マキタ",
    "8802.T": "三菱地所", "9984.T": "SBG", "7203.T": "トヨタ",
    "6758.T": "ソニーG", "8306.T": "三菱UFJ", "5803.T": "フジクラ",
    "4063.T": "信越化学", "7974.T": "任天堂", "6501.T": "日立",
}

prev_prices = {}

def get_prices():
    result = {}
    tickers_str = " ".join(TICKERS.keys())
    try:
        data = yf.download(tickers_str, period="1d", interval="1m", progress=False)
        if data.empty:
            return result
        close = data["Close"]
        for t in TICKERS:
            try:
                if t in close.columns:
                    val = close[t].dropna()
                    if len(val) > 0:
                        result[t] = float(val.iloc[-1])
            except:
                pass
    except:
        pass
    return result

def main():
    os.system("clear")
    print("\033[97;40m")
    print("=" * 72)
    print("  ██████╗ ██████╗ ██╗ ██████╗███████╗  ████████╗██╗ ██████╗██╗  ██╗")
    print("  ██╔══██╗██╔══██╗██║██╔════╝██╔════╝  ╚══██╔══╝██║██╔════╝██║ ██╔╝")
    print("  ██████╔╝██████╔╝██║██║     █████╗        ██║   ██║██║     █████╔╝ ")
    print("  ██╔═══╝ ██╔══██╗██║██║     ██╔══╝        ██║   ██║██║     ██╔═██╗ ")
    print("  ██║     ██║  ██║██║╚██████╗███████╗       ██║   ██║╚██████╗██║  ██╗")
    print("  ╚═╝     ╚═╝  ╚═╝╚═╝ ╚═════╝╚══════╝       ╚═╝   ╚═╝ ╚═════╝╚═╝  ╚═╝")
    print("=" * 72)
    print("\033[0m")

    cycle = 0
    while True:
        cycle += 1
        prices = get_prices()
        now = datetime.now().strftime("%H:%M:%S")

        sys.stdout.write(f"\033[11;0H")  # カーソル位置
        print(f"\033[96m  [{now}] LIVE  cycle #{cycle}\033[0m")
        print(f"  {'─' * 68}")
        print(f"  {'CODE':<8} {'NAME':<10} {'PRICE':>12} {'CHG':>10} {'STATUS':<10}")
        print(f"  {'─' * 68}")

        for ticker, name in TICKERS.items():
            price = prices.get(ticker)
            if price is None:
                print(f"  {ticker.replace('.T',''):<8} {name:<10} {'---':>12} {'---':>10} \033[90m WAIT \033[0m")
                continue

            prev = prev_prices.get(ticker, price)
            change = ((price - prev) / prev * 100) if prev else 0
            prev_prices[ticker] = price

            if change > 0.1:
                color = "\033[92m"  # 緑
                arrow = "▲"
                status = "UP  "
            elif change < -0.1:
                color = "\033[91m"  # 赤
                arrow = "▼"
                status = "DOWN"
            else:
                color = "\033[97m"  # 白
                arrow = "─"
                status = "FLAT"

            print(f"  {color}{ticker.replace('.T',''):<8} {name:<10} ¥{price:>10,.0f} {arrow}{change:>+7.2f}% {status}\033[0m")

        print(f"  {'─' * 68}")
        print(f"\033[90m  {len(prices)}/{len(TICKERS)} symbols loaded | Ctrl+C to quit\033[0m")

        hour = datetime.now().hour
        if hour < 9 or hour >= 15:
            print(f"\n\033[93m  ⏸ MARKET CLOSED\033[0m")
            time.sleep(60)
        else:
            time.sleep(30)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n  Stopped.")
