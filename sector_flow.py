#!/usr/bin/env python3
"""セクター別資金フロー＆相関モニター"""
import yfinance as yf
import time
import sys
import os
from datetime import datetime
import warnings
warnings.filterwarnings("ignore")

SECTORS = {
    "半導体": ["8035.T", "6857.T", "6920.T", "6146.T", "6723.T"],
    "金融": ["8306.T", "8316.T", "8411.T", "8766.T"],
    "自動車": ["7203.T", "7267.T", "7269.T", "6902.T"],
    "商社": ["8058.T", "8001.T", "8031.T", "8015.T"],
    "電機": ["6501.T", "6758.T", "6503.T", "6752.T"],
    "防衛/重工": ["7011.T", "6301.T"],
    "不動産": ["8802.T", "8830.T"],
    "医薬品": ["4502.T", "4568.T", "4503.T", "4519.T"],
}

SECTOR_NAMES = {
    "半導体": "SEMICONDUCTOR",
    "金融": "FINANCIAL   ",
    "自動車": "AUTOMOBILE  ",
    "商社": "TRADING     ",
    "電機": "ELECTRONICS ",
    "防衛/重工": "DEFENSE     ",
    "不動産": "REAL ESTATE ",
    "医薬品": "PHARMA      ",
}

def heat_block(val):
    if val > 2:
        return "\033[97;42m"  # 緑背景
    elif val > 1:
        return "\033[92m"
    elif val > 0.3:
        return "\033[32m"
    elif val > -0.3:
        return "\033[90m"
    elif val > -1:
        return "\033[31m"
    elif val > -2:
        return "\033[91m"
    else:
        return "\033[97;41m"  # 赤背景

def flow_arrow(val):
    if val > 2:
        return "████▶ INFLOW "
    elif val > 1:
        return "███▷  INFLOW "
    elif val > 0.3:
        return "██▷   inflow "
    elif val > -0.3:
        return "──── NEUTRAL "
    elif val > -1:
        return "◁██  outflow "
    elif val > -2:
        return "◀███  OUTFLOW"
    else:
        return "◀████ OUTFLOW"

def main():
    os.system("clear")
    print("\033[97;40m")
    print("╔═══════════════════════════════════════════════════════════════╗")
    print("║  ███████╗███████╗ ██████╗████████╗ ██████╗ ██████╗         ║")
    print("║  ██╔════╝██╔════╝██╔════╝╚══██╔══╝██╔═══██╗██╔══██╗        ║")
    print("║  ███████╗█████╗  ██║        ██║   ██║   ██║██████╔╝        ║")
    print("║  ╚════██║██╔══╝  ██║        ██║   ██║   ██║██╔══██╗        ║")
    print("║  ███████║███████╗╚██████╗   ██║   ╚██████╔╝██║  ██║        ║")
    print("║  ╚══════╝╚══════╝ ╚═════╝   ╚═╝    ╚═════╝ ╚═╝  ╚═╝ FLOW  ║")
    print("╚═══════════════════════════════════════════════════════════════╝")
    print("\033[0m")

    cycle = 0
    while True:
        cycle += 1
        now = datetime.now().strftime("%H:%M:%S")

        sys.stdout.write(f"\033[12;0H")
        print(f"\033[96m  [{now}] SECTOR ROTATION & MONEY FLOW  cycle #{cycle}\033[0m")
        print(f"  {'═' * 66}")
        print(f"  {'SECTOR':<14} {'EN NAME':<14} {'CHG%':>7} {'FLOW':<15} {'HEAT':<12} {'VOL'}")
        print(f"  {'─' * 66}")

        sector_data = []

        for sector, tickers in SECTORS.items():
            changes = []
            vol_ratios = []

            for t in tickers:
                try:
                    stock = yf.Ticker(t)
                    hist = stock.history(period="5d", interval="1d")
                    if hist.empty or len(hist) < 2:
                        continue
                    c = hist["Close"].iloc[-1]
                    p = hist["Close"].iloc[-2]
                    chg = (c - p) / p * 100
                    changes.append(chg)

                    vol_today = hist["Volume"].iloc[-1]
                    vol_avg = hist["Volume"].iloc[:-1].mean()
                    if vol_avg > 0:
                        vol_ratios.append(vol_today / vol_avg)
                except:
                    pass

            if not changes:
                continue

            avg_chg = sum(changes) / len(changes)
            avg_vol = sum(vol_ratios) / len(vol_ratios) if vol_ratios else 1.0

            sector_data.append((sector, avg_chg, avg_vol))

        # ソート（変動大きい順）
        sector_data.sort(key=lambda x: x[1], reverse=True)

        for sector, avg_chg, avg_vol in sector_data:
            color = heat_block(avg_chg)
            flow = flow_arrow(avg_chg)
            en_name = SECTOR_NAMES.get(sector, sector)

            # ヒートブロック
            blocks = int(abs(avg_chg) * 3)
            blocks = min(blocks, 8)
            if avg_chg > 0:
                heat = "\033[92m" + "▓" * blocks + "░" * (8 - blocks) + "\033[0m"
            else:
                heat = "\033[91m" + "▓" * blocks + "░" * (8 - blocks) + "\033[0m"

            vol_str = f"{avg_vol:.1f}x"
            if avg_vol > 1.5:
                vol_str = f"\033[93m{vol_str} 🔥\033[0m"
            elif avg_vol > 1.0:
                vol_str = f"\033[97m{vol_str}\033[0m"
            else:
                vol_str = f"\033[90m{vol_str}\033[0m"

            print(f"  {color}{sector:<14}\033[0m {en_name:<14} {avg_chg:>+6.2f}% {color}{flow}\033[0m {heat} {vol_str}")

        print(f"  {'═' * 66}")

        # ローテーションサマリー
        if sector_data:
            best = sector_data[0]
            worst = sector_data[-1]
            print(f"  \033[92m▲ STRONGEST: {best[0]} ({best[1]:+.2f}%)\033[0m")
            print(f"  \033[91m▼ WEAKEST:   {worst[0]} ({worst[1]:+.2f}%)\033[0m")

            if best[0] in ["半導体", "電機"]:
                print(f"  \033[93m→ テック主導の相場。半導体関連に資金流入中\033[0m")
            elif best[0] in ["金融"]:
                print(f"  \033[93m→ 金利上昇期待。メガバンク中心の相場\033[0m")
            elif best[0] in ["商社"]:
                print(f"  \033[93m→ バフェット銘柄・資源関連に資金シフト\033[0m")
            elif best[0] in ["防衛/重工"]:
                print(f"  \033[93m→ 地政学リスク意識。防衛関連に物色\033[0m")
            elif best[0] in ["不動産"]:
                print(f"  \033[93m→ 金利低下期待。不動産セクターに資金流入\033[0m")

        print(f"\033[90m  {'─' * 66}\033[0m")
        print(f"\033[90m  FLOW: ████▶=強い買い | ◀████=強い売り | HEAT: ▓=変動幅\033[0m")

        time.sleep(60)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n  Stopped.")
