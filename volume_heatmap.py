#!/usr/bin/env python3
"""出来高ヒートマップ＆売買代金モニター"""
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
    "7974.T": "任天堂", "4568.T": "第一三共", "6501.T": "日立",
}

def bar(pct, width=30):
    filled = int(pct / 100 * width)
    filled = min(filled, width)
    if pct > 150:
        color = "\033[91m"  # 赤（急増）
    elif pct > 100:
        color = "\033[93m"  # 黄
    elif pct > 50:
        color = "\033[92m"  # 緑
    else:
        color = "\033[90m"  # グレー
    return f"{color}{'█' * filled}{'░' * (width - filled)}\033[0m"

def main():
    os.system("clear")
    print("\033[97;40m")
    print("╔══════════════════════════════════════════════════════════════════════╗")
    print("║  ██╗   ██╗ ██████╗ ██╗     ██╗   ██╗███╗   ███╗███████╗           ║")
    print("║  ██║   ██║██╔═══██╗██║     ██║   ██║████╗ ████║██╔════╝           ║")
    print("║  ██║   ██║██║   ██║██║     ██║   ██║██╔████╔██║█████╗             ║")
    print("║  ╚██╗ ██╔╝██║   ██║██║     ██║   ██║██║╚██╔╝██║██╔══╝             ║")
    print("║   ╚████╔╝ ╚██████╔╝███████╗╚██████╔╝██║ ╚═╝ ██║███████╗           ║")
    print("║    ╚═══╝   ╚═════╝ ╚══════╝ ╚═════╝ ╚═╝     ╚═╝╚══════╝  HEATMAP ║")
    print("╚══════════════════════════════════════════════════════════════════════╝")
    print("\033[0m")

    cycle = 0
    while True:
        cycle += 1
        now = datetime.now().strftime("%H:%M:%S")

        sys.stdout.write(f"\033[12;0H")
        print(f"\033[96m  [{now}] VOLUME MONITOR  cycle #{cycle}\033[0m")
        print(f"  {'─' * 68}")
        print(f"  {'CODE':<8} {'NAME':<8} {'売買代金':>10} {'出来高比':>8} {'HEATMAP':<35}")
        print(f"  {'─' * 68}")

        total_turnover = 0

        for ticker, name in TICKERS.items():
            try:
                stock = yf.Ticker(ticker)
                hist = stock.history(period="5d", interval="1d")
                if hist.empty or len(hist) < 2:
                    print(f"  {ticker.replace('.T',''):<8} {name:<8} {'---':>10} {'---':>8}")
                    continue

                today_vol = hist["Volume"].iloc[-1]
                today_close = hist["Close"].iloc[-1]
                avg_vol = hist["Volume"].iloc[:-1].mean()

                vol_ratio = (today_vol / avg_vol * 100) if avg_vol > 0 else 0
                turnover = today_vol * today_close
                total_turnover += turnover

                turnover_oku = turnover / 1e8

                heatbar = bar(vol_ratio)
                ratio_str = f"{vol_ratio:.0f}%"

                if vol_ratio > 150:
                    tag = " \033[91m🔥SPIKE\033[0m"
                elif vol_ratio > 100:
                    tag = " \033[93m↑HOT\033[0m"
                else:
                    tag = ""

                print(f"  {ticker.replace('.T',''):<8} {name:<8} {turnover_oku:>8,.0f}億 {ratio_str:>7} {heatbar}{tag}")

            except Exception:
                print(f"  {ticker.replace('.T',''):<8} {name:<8} {'ERR':>10}")

        print(f"  {'─' * 68}")
        print(f"\033[97m  TOTAL TURNOVER: ¥{total_turnover/1e8:,.0f}億円\033[0m")
        print(f"\033[90m  ██=出来高比vs5日平均 | 🔥>150% | ↑>100% | Ctrl+C quit\033[0m")

        time.sleep(45)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n  Stopped.")
