#!/usr/bin/env python3
"""
各銘柄の具体的な売買価格を算出
- エントリー価格（指値）
- 利確目標（1段目・2段目）
- 損切りライン
- ATR/サポレジ/VWAP/ボリンジャーバンドに基づく
"""

import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime
import warnings
import concurrent.futures

warnings.filterwarnings("ignore")

TARGETS = {
    # 買い候補
    "8035.T": {"name": "東京エレクトロン", "bias": "buy"},
    "8316.T": {"name": "三井住友FG", "bias": "buy"},
    "6146.T": {"name": "ディスコ", "bias": "buy"},
    "6857.T": {"name": "アドバンテスト", "bias": "buy"},
    "7011.T": {"name": "三菱重工業", "bias": "buy"},
    "6920.T": {"name": "レーザーテック", "bias": "buy"},
    "6098.T": {"name": "リクルートHD", "bias": "buy"},
    # 売り候補
    "8766.T": {"name": "東京海上HD", "bias": "sell"},
    "6586.T": {"name": "マキタ", "bias": "sell"},
    "8802.T": {"name": "三菱地所", "bias": "sell"},
}


def calc_rsi(series, period=14):
    delta = series.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)
    avg_gain = gain.ewm(com=period - 1, min_periods=period).mean()
    avg_loss = loss.ewm(com=period - 1, min_periods=period).mean()
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


def calc_atr(df, period=14):
    h, l, c = df["High"], df["Low"], df["Close"]
    tr = pd.concat([h - l, abs(h - c.shift(1)), abs(l - c.shift(1))], axis=1).max(axis=1)
    return tr.rolling(period).mean()


def calc_bollinger(series, period=20, std_dev=2):
    ma = series.rolling(period).mean()
    std = series.rolling(period).std()
    return ma + std_dev * std, ma, ma - std_dev * std


def calc_pivot(high, low, close):
    """ピボットポイント（前日の高値・安値・終値から）"""
    pivot = (high + low + close) / 3
    r1 = 2 * pivot - low
    r2 = pivot + (high - low)
    s1 = 2 * pivot - high
    s2 = pivot - (high - low)
    return {"pivot": pivot, "R1": r1, "R2": r2, "S1": s1, "S2": s2}


def find_support_resistance(df, window=5):
    """直近の高値・安値からサポレジ抽出"""
    highs = df["High"].rolling(window, center=True).max()
    lows = df["Low"].rolling(window, center=True).min()

    recent = df.tail(20)
    resistance_levels = sorted(recent["High"].nlargest(3).values, reverse=True)
    support_levels = sorted(recent["Low"].nsmallest(3).values)

    return resistance_levels, support_levels


def calc_vwap_from_intraday(ticker):
    """当日5分足からVWAP算出"""
    try:
        stock = yf.Ticker(ticker)
        df = stock.history(period="1d", interval="5m")
        if df.empty or len(df) < 3:
            return None
        tp = (df["High"] + df["Low"] + df["Close"]) / 3
        cum_vol = df["Volume"].cumsum()
        cum_tp_vol = (tp * df["Volume"]).cumsum()
        vwap = cum_tp_vol / cum_vol
        return vwap.iloc[-1]
    except Exception:
        return None


def round_price(price, base=None):
    """呼値に丸める"""
    if price >= 50000:
        return round(price / 50) * 50
    elif price >= 10000:
        return round(price / 10) * 10
    elif price >= 5000:
        return round(price / 5) * 5
    elif price >= 3000:
        return round(price / 1) * 1
    elif price >= 1000:
        return round(price / 1) * 1
    else:
        return round(price, 1)


def analyze(ticker, info):
    """売買レベルを算出"""
    try:
        stock = yf.Ticker(ticker)

        # 日足データ
        daily = stock.history(period="3mo", interval="1d")
        if daily.empty or len(daily) < 20:
            return None

        close = daily["Close"]
        current = close.iloc[-1]
        prev_close = close.iloc[-2]
        today_high = daily["High"].iloc[-1]
        today_low = daily["Low"].iloc[-1]
        prev_high = daily["High"].iloc[-2]
        prev_low = daily["Low"].iloc[-2]

        # ATR
        atr = calc_atr(daily).iloc[-1]
        atr_pct = atr / current * 100

        # ボリンジャーバンド
        bb_upper, bb_mid, bb_lower = calc_bollinger(close)

        # ピボット
        pivots = calc_pivot(prev_high, prev_low, prev_close)

        # サポレジ
        resistances, supports = find_support_resistance(daily)

        # VWAP
        vwap = calc_vwap_from_intraday(ticker)

        # RSI
        rsi = calc_rsi(close).iloc[-1]

        # MA
        ma5 = close.rolling(5).mean().iloc[-1]
        ma25 = close.rolling(25).mean().iloc[-1]

        bias = info["bias"]

        if bias == "buy":
            # === 買いの場合 ===
            # エントリー: VWAP付近 or ピボットS1付近 or ボリンジャー中央付近の押し目
            entry_candidates = []
            if vwap and vwap < current:
                entry_candidates.append(vwap)
            entry_candidates.append(pivots["S1"])
            entry_candidates.append(bb_mid.iloc[-1])
            entry_candidates.append(ma5)
            # 現在値からATR*0.3下を基本エントリー（押し目買い）
            entry_pullback = current - atr * 0.3

            # エントリー価格：現在値付近で最も近いサポート
            valid_entries = [e for e in entry_candidates if e < current and e > current - atr]
            if valid_entries:
                entry = max(valid_entries)  # サポートの中で最も現在値に近い
            else:
                entry = entry_pullback

            # 成行で入る場合
            entry_market = current

            # 利確1: ATR*1.0
            tp1 = entry + atr * 1.0
            # 利確2: ATR*2.0 or ボリンジャー上限 or ピボットR1の安い方
            tp2_candidates = [entry + atr * 2.0, bb_upper.iloc[-1], pivots["R1"]]
            tp2 = min([t for t in tp2_candidates if t > tp1], default=entry + atr * 2.0)

            # 損切り: ATR*0.5下 or ピボットS2 or ボリンジャー下限
            sl_candidates = [entry - atr * 0.5, pivots["S2"], bb_lower.iloc[-1]]
            sl = max([s for s in sl_candidates if s < entry], default=entry - atr * 0.5)

        else:
            # === 売り（空売り）の場合 ===
            entry_candidates = []
            if vwap and vwap > current:
                entry_candidates.append(vwap)
            entry_candidates.append(pivots["R1"])
            entry_candidates.append(bb_mid.iloc[-1])
            entry_candidates.append(ma5)
            entry_pullback = current + atr * 0.3

            valid_entries = [e for e in entry_candidates if e > current and e < current + atr]
            if valid_entries:
                entry = min(valid_entries)
            else:
                entry = entry_pullback

            entry_market = current

            # 利確（下方向）
            tp1 = entry - atr * 1.0
            tp2_candidates = [entry - atr * 2.0, bb_lower.iloc[-1], pivots["S1"]]
            tp2 = max([t for t in tp2_candidates if t < tp1], default=entry - atr * 2.0)

            # 損切り（上方向）
            sl_candidates = [entry + atr * 0.5, pivots["R2"], bb_upper.iloc[-1]]
            sl = min([s for s in sl_candidates if s > entry], default=entry + atr * 0.5)

        # リスクリワード計算
        risk = abs(entry - sl)
        reward1 = abs(tp1 - entry)
        reward2 = abs(tp2 - entry)
        rr1 = reward1 / risk if risk > 0 else 0
        rr2 = reward2 / risk if risk > 0 else 0

        return {
            "ticker": ticker.replace(".T", ""),
            "name": info["name"],
            "bias": bias,
            "current": round_price(current),
            "entry_limit": round_price(entry),
            "entry_market": round_price(entry_market),
            "tp1": round_price(tp1),
            "tp2": round_price(tp2),
            "sl": round_price(sl),
            "risk": round_price(risk),
            "reward1": round_price(reward1),
            "reward2": round_price(reward2),
            "rr1": rr1,
            "rr2": rr2,
            "atr": round_price(atr),
            "atr_pct": atr_pct,
            "rsi": rsi,
            "vwap": round_price(vwap) if vwap else "N/A",
            "pivot": round_price(pivots["pivot"]),
            "pivot_r1": round_price(pivots["R1"]),
            "pivot_s1": round_price(pivots["S1"]),
            "bb_upper": round_price(bb_upper.iloc[-1]),
            "bb_lower": round_price(bb_lower.iloc[-1]),
            "ma5": round_price(ma5),
            "ma25": round_price(ma25),
            "today_high": round_price(today_high),
            "today_low": round_price(today_low),
        }
    except Exception as e:
        return None


def main():
    print()
    print("=" * 78)
    print("  東証大型株 デイトレ 具体的売買プラン")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 78)
    print("  データ取得中...")

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
        futures = {ex.submit(analyze, t, i): (t, i) for t, i in TARGETS.items()}
        for f in concurrent.futures.as_completed(futures):
            r = f.result()
            if r:
                results.append(r)

    buys = [r for r in results if r["bias"] == "buy"]
    sells = [r for r in results if r["bias"] == "sell"]

    # ======= 買い候補 =======
    print("\n")
    print("\033[92m" + "=" * 78)
    print("  【買い候補】エントリー・利確・損切り")
    print("=" * 78 + "\033[0m")

    for r in sorted(buys, key=lambda x: x["rr1"], reverse=True):
        print(f"""
  ┌──────────────────────────────────────────────────────────────────────┐
  │ {r['ticker']}  {r['name']}
  │ 現在値: ¥{r['current']:,}   RSI: {r['rsi']:.1f}   ATR: ¥{r['atr']:,}({r['atr_pct']:.1f}%)
  ├──────────────────────────────────────────────────────────────────────┤
  │
  │  📍 エントリー（指値）:  ¥{r['entry_limit']:,}
  │  📍 エントリー（成行）:  ¥{r['entry_market']:,}
  │
  │  🎯 利確① (ATR×1.0):    ¥{r['tp1']:,}  (+¥{r['reward1']:,})
  │  🎯 利確② (ATR×2.0):    ¥{r['tp2']:,}  (+¥{r['reward2']:,})
  │  🛑 損切り:              ¥{r['sl']:,}  (-¥{r['risk']:,})
  │
  │  リスクリワード:  ①{r['rr1']:.2f}倍  ②{r['rr2']:.2f}倍
  ├──────────────────────────────────────────────────────────────────────┤
  │  参考指標
  │  VWAP: ¥{r['vwap']}  Pivot: ¥{r['pivot']:,}
  │  BB上限: ¥{r['bb_upper']:,}  BB下限: ¥{r['bb_lower']:,}
  │  5MA: ¥{r['ma5']:,}  25MA: ¥{r['ma25']:,}
  │  本日高値: ¥{r['today_high']:,}  本日安値: ¥{r['today_low']:,}
  │  Pivot R1: ¥{r['pivot_r1']:,}  Pivot S1: ¥{r['pivot_s1']:,}
  └──────────────────────────────────────────────────────────────────────┘""")

    # ======= 売り候補 =======
    print("\n")
    print("\033[91m" + "=" * 78)
    print("  【売り（空売り）候補】エントリー・利確・損切り")
    print("=" * 78 + "\033[0m")

    for r in sorted(sells, key=lambda x: x["rr1"], reverse=True):
        print(f"""
  ┌──────────────────────────────────────────────────────────────────────┐
  │ {r['ticker']}  {r['name']}
  │ 現在値: ¥{r['current']:,}   RSI: {r['rsi']:.1f}   ATR: ¥{r['atr']:,}({r['atr_pct']:.1f}%)
  ├──────────────────────────────────────────────────────────────────────┤
  │
  │  📍 空売りエントリー（指値）:  ¥{r['entry_limit']:,}
  │  📍 空売りエントリー（成行）:  ¥{r['entry_market']:,}
  │
  │  🎯 利確①（買い戻し）:  ¥{r['tp1']:,}  (+¥{r['reward1']:,})
  │  🎯 利確②（買い戻し）:  ¥{r['tp2']:,}  (+¥{r['reward2']:,})
  │  🛑 損切り（買い戻し）:  ¥{r['sl']:,}  (-¥{r['risk']:,})
  │
  │  リスクリワード:  ①{r['rr1']:.2f}倍  ②{r['rr2']:.2f}倍
  ├──────────────────────────────────────────────────────────────────────┤
  │  参考指標
  │  VWAP: ¥{r['vwap']}  Pivot: ¥{r['pivot']:,}
  │  BB上限: ¥{r['bb_upper']:,}  BB下限: ¥{r['bb_lower']:,}
  │  5MA: ¥{r['ma5']:,}  25MA: ¥{r['ma25']:,}
  │  本日高値: ¥{r['today_high']:,}  本日安値: ¥{r['today_low']:,}
  │  Pivot R1: ¥{r['pivot_r1']:,}  Pivot S1: ¥{r['pivot_s1']:,}
  └──────────────────────────────────────────────────────────────────────┘""")

    # ======= まとめ表 =======
    print("\n")
    print("=" * 78)
    print("  【早見表】")
    print("=" * 78)
    print(f"  {'':>4} {'銘柄':<14} {'売買':>4} {'エントリー':>10} {'利確①':>10} {'利確②':>10} {'損切り':>10} {'RR':>5}")
    print("  " + "-" * 74)
    all_results = sorted(buys, key=lambda x: x["rr1"], reverse=True) + sorted(sells, key=lambda x: x["rr1"], reverse=True)
    for r in all_results:
        bias_str = "買い" if r["bias"] == "buy" else "売り"
        print(f"  {r['ticker']:>4} {r['name']:<12} {bias_str:>4} ¥{r['entry_limit']:>9,} ¥{r['tp1']:>9,} ¥{r['tp2']:>9,} ¥{r['sl']:>9,} {r['rr1']:>4.1f}x")

    print()
    print("-" * 78)
    print("  ※ 指値エントリーは押し目/戻りを狙った価格。成行は今すぐ入る場合の価格。")
    print("  ※ 利確①で半分決済、残りを利確②まで引っ張る分割決済推奨。")
    print("  ※ 損切りは必ず設定。ATRベースのため相場に合った幅になっています。")
    print("  ※ リスクリワード(RR)1.5倍以上が理想。1.0倍以下は見送り推奨。")
    print("  ※ 投資判断は自己責任でお願いします。")
    print("-" * 78)


if __name__ == "__main__":
    main()
