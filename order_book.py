#!/usr/bin/env python3
"""注文状況モニター - 監視銘柄のポジション＆損益トラッカー"""
import yfinance as yf
import time
import sys
import os
from datetime import datetime
import warnings
warnings.filterwarnings("ignore")

# エントリー価格（calc_levels.pyの結果）
POSITIONS = {
    "8035.T": {"name": "東エレク", "side": "LONG",  "entry": 44750, "tp1": 46360, "tp2": 47970, "sl": 43940, "lot": 100},
    "8316.T": {"name": "三井住友", "side": "LONG",  "entry": 6025,  "tp1": 6220,  "tp2": 6275,  "sl": 5925,  "lot": 100},
    "6146.T": {"name": "ディスコ", "side": "LONG",  "entry": 74550, "tp1": 78000, "tp2": 81400, "sl": 72850, "lot": 100},
    "6857.T": {"name": "アドテスト", "side": "LONG",  "entry": 27490, "tp1": 28910, "tp2": 30330, "sl": 26780, "lot": 100},
    "7011.T": {"name": "三菱重工", "side": "LONG",  "entry": 4943,  "tp1": 5135,  "tp2": 5170,  "sl": 4848,  "lot": 100},
    "6920.T": {"name": "レーザー", "side": "LONG",  "entry": 30850, "tp1": 32430, "tp2": 34010, "sl": 30120, "lot": 100},
    "6098.T": {"name": "リクルート", "side": "LONG",  "entry": 6265,  "tp1": 6620,  "tp2": 6975,  "sl": 6085,  "lot": 100},
    "8766.T": {"name": "東京海上", "side": "SHORT", "entry": 6425,  "tp1": 6285,  "tp2": 6150,  "sl": 6490,  "lot": 100},
    "6586.T": {"name": "マキタ  ", "side": "SHORT", "entry": 6035,  "tp1": 5825,  "tp2": 5610,  "sl": 6075,  "lot": 100},
    "8802.T": {"name": "三菱地所", "side": "SHORT", "entry": 4903,  "tp1": 4738,  "tp2": 4572,  "sl": 4953,  "lot": 100},
}

def progress_bar(current, entry, tp1, sl, side, width=25):
    """エントリー〜TP/SL間の進捗バー"""
    if side == "LONG":
        total_range = tp1 - sl
        current_pos = current - sl
    else:
        total_range = sl - tp1
        current_pos = sl - current

    if total_range == 0:
        pct = 50
    else:
        pct = current_pos / total_range * 100
    pct = max(0, min(100, pct))

    # エントリーの位置
    if side == "LONG":
        entry_pct = (entry - sl) / total_range * 100
    else:
        entry_pct = (sl - entry) / total_range * 100

    filled = int(pct / 100 * width)
    entry_pos = int(entry_pct / 100 * width)

    bar_chars = list("░" * width)
    # エントリーライン
    if 0 <= entry_pos < width:
        bar_chars[entry_pos] = "│"

    for i in range(min(filled, width)):
        if bar_chars[i] != "│":
            if pct > entry_pct:
                bar_chars[i] = "█"
            else:
                bar_chars[i] = "▓"

    bar_str = "".join(bar_chars)

    if pct > entry_pct + 5:
        color = "\033[92m"  # 利益
    elif pct < entry_pct - 5:
        color = "\033[91m"  # 損失
    else:
        color = "\033[93m"  # 中立

    return f"{color}SL{bar_str}TP\033[0m"

def main():
    os.system("clear")
    print("\033[97;40m")
    print("╔═══════════════════════════════════════════════════════════════════════╗")
    print("║  ██████╗  ██████╗ ███████╗██╗████████╗██╗ ██████╗ ███╗   ██╗███████╗║")
    print("║  ██╔══██╗██╔═══██╗██╔════╝██║╚══██╔══╝██║██╔═══██╗████╗  ██║██╔════╝║")
    print("║  ██████╔╝██║   ██║███████╗██║   ██║   ██║██║   ██║██╔██╗ ██║███████╗║")
    print("║  ██╔═══╝ ██║   ██║╚════██║██║   ██║   ██║██║   ██║██║╚██╗██║╚════██║║")
    print("║  ██║     ╚██████╔╝███████║██║   ██║   ██║╚██████╔╝██║ ╚████║███████║║")
    print("║  ╚═╝      ╚═════╝ ╚══════╝╚═╝   ╚═╝   ╚═╝ ╚═════╝ ╚═╝  ╚═══╝╚══════╝║")
    print("╚═══════════════════════════════════════════════════════════════════════╝")
    print("\033[0m")

    cycle = 0
    while True:
        cycle += 1
        now = datetime.now().strftime("%H:%M:%S")

        sys.stdout.write(f"\033[12;0H")
        print(f"\033[96m  [{now}] POSITION & P/L TRACKER  cycle #{cycle}\033[0m")
        print(f"  {'═' * 72}")
        print(f"  {'CODE':<8} {'NAME':<8} {'SIDE':>5} {'ENTRY':>9} {'NOW':>9} {'P/L':>10} {'P/L%':>7}  PROGRESS")
        print(f"  {'─' * 72}")

        total_pl = 0
        total_investment = 0

        for ticker, pos in POSITIONS.items():
            try:
                stock = yf.Ticker(ticker)
                hist = stock.history(period="1d", interval="1m")
                if hist.empty:
                    continue

                current = hist["Close"].iloc[-1]
                entry = pos["entry"]
                lot = pos["lot"]
                side = pos["side"]

                if side == "LONG":
                    pl = (current - entry) * lot
                    pl_pct = (current - entry) / entry * 100
                else:
                    pl = (entry - current) * lot
                    pl_pct = (entry - current) / entry * 100

                total_pl += pl
                total_investment += entry * lot

                code = ticker.replace(".T", "")

                if pl > 0:
                    pl_color = "\033[92m"
                    pl_sign = "+"
                elif pl < 0:
                    pl_color = "\033[91m"
                    pl_sign = ""
                else:
                    pl_color = "\033[97m"
                    pl_sign = ""

                # TP/SL到達チェック
                hit = ""
                if side == "LONG":
                    if current >= pos["tp1"]:
                        hit = "\033[92m ★TP1 HIT!\033[0m"
                    elif current >= pos["tp2"]:
                        hit = "\033[92m ★★TP2 HIT!\033[0m"
                    elif current <= pos["sl"]:
                        hit = "\033[91m ✖SL HIT!\033[0m"
                else:
                    if current <= pos["tp1"]:
                        hit = "\033[92m ★TP1 HIT!\033[0m"
                    elif current <= pos["tp2"]:
                        hit = "\033[92m ★★TP2 HIT!\033[0m"
                    elif current >= pos["sl"]:
                        hit = "\033[91m ✖SL HIT!\033[0m"

                bar = progress_bar(current, entry, pos["tp1"], pos["sl"], side)

                side_str = f"\033[92mLONG\033[0m " if side == "LONG" else f"\033[91mSHORT\033[0m"

                print(f"  {code:<8} {pos['name']:<8} {side_str} ¥{entry:>7,} ¥{current:>7,.0f} {pl_color}¥{pl_sign}{pl:>8,.0f} {pl_sign}{pl_pct:>5.2f}%\033[0m  {bar}{hit}")

            except Exception:
                pass

        print(f"  {'─' * 72}")

        # 合計損益
        total_pct = (total_pl / total_investment * 100) if total_investment > 0 else 0
        if total_pl > 0:
            tc = "\033[92m"
            ts = "+"
        elif total_pl < 0:
            tc = "\033[91m"
            ts = ""
        else:
            tc = "\033[97m"
            ts = ""

        print(f"  {tc}{'TOTAL P/L':>45} ¥{ts}{total_pl:>8,.0f} {ts}{total_pct:>5.2f}%\033[0m")
        print(f"  {'═' * 72}")
        print(f"\033[90m  SL{'░' * 5}│{'░' * 5}TP = █利益域 ▓損失域 │=ENTRY | lot=100株 | Ctrl+C quit\033[0m")

        time.sleep(30)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n  Stopped.")
