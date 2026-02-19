#!/usr/bin/env python3
"""テクニカル指標ダッシュボード - RSI/MACD/BB/MA"""
import yfinance as yf
import pandas as pd
import numpy as np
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
    "8802.T": "三菱地所",
}

def calc_rsi(s, p=14):
    d = s.diff()
    g = d.where(d > 0, 0.0).ewm(com=p-1, min_periods=p).mean()
    l = (-d.where(d < 0, 0.0)).ewm(com=p-1, min_periods=p).mean()
    return 100 - (100 / (1 + g / l))

def rsi_bar(val, width=20):
    pos = int(val / 100 * width)
    pos = max(0, min(width, pos))
    if val < 30:
        color = "\033[92m"  # 緑（売られすぎ→買い）
        label = "OVERSOLD"
    elif val > 70:
        color = "\033[91m"  # 赤（買われすぎ→売り）
        label = "OVERBOUGHT"
    else:
        color = "\033[97m"
        label = "NEUTRAL"
    bar_str = "░" * pos + "│" + "░" * (width - pos)
    return f"{color}{bar_str} {val:5.1f} {label}\033[0m"

def trend_indicator(close, ma5, ma25):
    signals = []
    if close > ma5 > ma25:
        return "\033[92m ▲▲▲ STRONG UP \033[0m"
    elif close > ma5:
        return "\033[92m ▲▲  UP       \033[0m"
    elif close > ma25:
        return "\033[93m ▲   WEAK UP  \033[0m"
    elif close < ma5 < ma25:
        return "\033[91m ▼▼▼ STRONG DN\033[0m"
    elif close < ma5:
        return "\033[91m ▼▼  DOWN     \033[0m"
    else:
        return "\033[97m ──  FLAT     \033[0m"

def macd_signal(hist_prev, hist_curr):
    if hist_prev < 0 and hist_curr >= 0:
        return "\033[92m✦ GOLDEN X\033[0m"
    elif hist_prev > 0 and hist_curr <= 0:
        return "\033[91m✦ DEAD X  \033[0m"
    elif hist_curr > 0:
        return "\033[92m  BULL    \033[0m"
    else:
        return "\033[91m  BEAR    \033[0m"

def bb_position(close, upper, lower):
    if upper == lower:
        return "\033[97m  MID     \033[0m"
    pct = (close - lower) / (upper - lower) * 100
    if pct > 95:
        return f"\033[91m ▲ TOP {pct:.0f}%\033[0m"
    elif pct < 5:
        return f"\033[92m ▼ BOT {pct:.0f}%\033[0m"
    elif pct > 70:
        return f"\033[93m ↑ HI  {pct:.0f}%\033[0m"
    elif pct < 30:
        return f"\033[96m ↓ LO  {pct:.0f}%\033[0m"
    else:
        return f"\033[97m   MID {pct:.0f}%\033[0m"

def main():
    os.system("clear")
    print("\033[97;40m")
    print("╔═══════════════════════════════════════════════════════════════════════════╗")
    print("║  ████████╗███████╗ ██████╗██╗  ██╗    ██████╗  █████╗ ███████╗██╗  ██╗  ║")
    print("║  ╚══██╔══╝██╔════╝██╔════╝██║  ██║    ██╔══██╗██╔══██╗██╔════╝██║  ██║  ║")
    print("║     ██║   █████╗  ██║     ███████║    ██║  ██║███████║███████╗███████║  ║")
    print("║     ██║   ██╔══╝  ██║     ██╔══██║    ██║  ██║██╔══██║╚════██║██╔══██║  ║")
    print("║     ██║   ███████╗╚██████╗██║  ██║    ██████╔╝██║  ██║███████║██║  ██║  ║")
    print("║     ╚═╝   ╚══════╝ ╚═════╝╚═╝  ╚═╝    ╚═════╝ ╚═╝  ╚═╝╚══════╝╚═╝  ╚═╝  ║")
    print("╚═══════════════════════════════════════════════════════════════════════════╝")
    print("\033[0m")

    cycle = 0
    while True:
        cycle += 1
        now = datetime.now().strftime("%H:%M:%S")

        sys.stdout.write(f"\033[12;0H")
        print(f"\033[96m  [{now}] TECHNICAL DASHBOARD  cycle #{cycle}\033[0m")
        print()

        for ticker, name in TICKERS.items():
            try:
                stock = yf.Ticker(ticker)
                df = stock.history(period="3mo", interval="1d")
                if df.empty or len(df) < 26:
                    continue

                close = df["Close"]
                c = close.iloc[-1]

                rsi = calc_rsi(close).iloc[-1]
                ma5 = close.rolling(5).mean().iloc[-1]
                ma25 = close.rolling(25).mean().iloc[-1]

                ema12 = close.ewm(span=12).mean()
                ema26 = close.ewm(span=26).mean()
                macd_l = ema12 - ema26
                sig = macd_l.ewm(span=9).mean()
                hist = macd_l - sig
                hist_prev = hist.iloc[-2]
                hist_curr = hist.iloc[-1]

                bb_ma = close.rolling(20).mean()
                bb_std = close.rolling(20).std()
                bb_up = (bb_ma + 2 * bb_std).iloc[-1]
                bb_lo = (bb_ma - 2 * bb_std).iloc[-1]

                code = ticker.replace(".T", "")
                print(f"  \033[1m{code} {name}\033[0m  ¥{c:,.0f}")
                print(f"    RSI    {rsi_bar(rsi)}")
                print(f"    TREND  {trend_indicator(c, ma5, ma25)}  5MA:¥{ma5:,.0f} 25MA:¥{ma25:,.0f}")
                print(f"    MACD   {macd_signal(hist_prev, hist_curr)}  Hist:{hist_curr:+.1f}")
                print(f"    BB     {bb_position(c, bb_up, bb_lo)}  U:¥{bb_up:,.0f} L:¥{bb_lo:,.0f}")
                print()

            except Exception:
                pass

        print(f"\033[90m  RSI: \033[92m<30=BUY\033[90m | \033[91m>70=SELL\033[90m | MACD: \033[92m✦GX=BUY\033[90m | \033[91m✦DX=SELL\033[0m")

        time.sleep(60)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n  Stopped.")
