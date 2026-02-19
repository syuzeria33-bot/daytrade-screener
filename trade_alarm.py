#!/usr/bin/env python3
"""
デイトレ売買アラームシステム
- スクリーニング結果からオススメ銘柄を監視
- 売り/買いシグナルをリアルタイム検知してアラート
- macOS通知 + ターミナルアラート
"""

import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import time
import subprocess
import sys
import os
import json
import warnings

warnings.filterwarnings("ignore")

# ========== オススメ銘柄 ==========
# スクリーニング結果に基づく推奨

WATCH_LIST = {
    # --- 買い候補 ---
    "8035.T": {
        "name": "東京エレクトロン",
        "bias": "buy",
        "reason": "総合スコア1位。売買代金321億で流動性◎、ATR3.62%でデイトレ向き値動き、上昇トレンド継続中",
    },
    "8316.T": {
        "name": "三井住友FG",
        "bias": "buy",
        "reason": "総合スコア1位タイ。メガバンク強い上昇トレンド、前日比+2.62%の勢い、売買代金151億",
    },
    "6146.T": {
        "name": "ディスコ",
        "bias": "buy",
        "reason": "総合スコア1位タイ。半導体関連で前日比+3.30%、売買代金294億、ATR4.62%で大きい値幅",
    },
    "6857.T": {
        "name": "アドバンテスト",
        "bias": "buy",
        "reason": "売買代金347億でトップ。半導体テスター需要、ATR5.18%で大きな値幅が狙える",
    },
    "7011.T": {
        "name": "三菱重工業",
        "bias": "buy",
        "reason": "防衛関連で注目。売買代金215億、ATR3.90%、日中値幅3.32%でデイトレ向き",
    },
    # --- 反発狙い（売られすぎ→買い） ---
    "6920.T": {
        "name": "レーザーテック",
        "bias": "buy",
        "reason": "RSI27.8で売られすぎ。半導体関連の反発狙い、ボラティリティ高くリバウンド幅期待",
    },
    "6098.T": {
        "name": "リクルートHD",
        "bias": "buy",
        "reason": "RSI27.6で売られすぎ。ATR5.50%で値幅大、前日比+1.61%で反発の兆し",
    },
    # --- 売り（空売り）候補 ---
    "8766.T": {
        "name": "東京海上HD",
        "bias": "sell",
        "reason": "RSI83.6で過熱。前日比-0.76%で調整の兆し、利確・空売り候補",
    },
    "6586.T": {
        "name": "マキタ",
        "bias": "sell",
        "reason": "RSI86.0で最も過熱。反落リスク高い、空売り or 利確タイミング",
    },
    "8802.T": {
        "name": "三菱地所",
        "bias": "sell",
        "reason": "RSI85.2で過熱。不動産株過熱感あり、調整下落に注意",
    },
}

# ========== アラーム設定 ==========
CHECK_INTERVAL = 60  # チェック間隔(秒)
INTRADAY_INTERVAL = "5m"  # 5分足

# シグナル閾値
RSI_OVERSOLD = 30
RSI_OVERBOUGHT = 70
VOLUME_SPIKE_RATIO = 2.0  # 平均の2倍
PRICE_MOVE_ALERT = 1.5  # 1.5%以上の急変動


def notify_mac(title, message, sound="Glass"):
    """macOS通知を送信"""
    try:
        script = f'''
        display notification "{message}" with title "{title}" sound name "{sound}"
        '''
        subprocess.run(["osascript", "-e", script], capture_output=True, timeout=5)
    except Exception:
        pass


def notify_terminal(signal_type, ticker, name, message, price):
    """ターミナルにアラート表示"""
    now = datetime.now().strftime("%H:%M:%S")
    if signal_type == "BUY":
        color = "\033[92m"  # 緑
        icon = "🔔 買"
    elif signal_type == "SELL":
        color = "\033[91m"  # 赤
        icon = "🔔 売"
    else:
        color = "\033[93m"  # 黄
        icon = "⚠️ 注意"

    reset = "\033[0m"
    print(f"\n{color}{'='*60}")
    print(f"  {icon} シグナル  [{now}]")
    print(f"  {ticker} {name}  ¥{price:,.0f}")
    print(f"  {message}")
    print(f"{'='*60}{reset}\n")

    # ベル音
    print("\a", end="", flush=True)


def calc_rsi(series, period=14):
    """RSI計算"""
    delta = series.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)
    avg_gain = gain.ewm(com=period - 1, min_periods=period).mean()
    avg_loss = loss.ewm(com=period - 1, min_periods=period).mean()
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


def calc_macd(series, fast=12, slow=26, signal=9):
    """MACD計算"""
    ema_fast = series.ewm(span=fast).mean()
    ema_slow = series.ewm(span=slow).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal).mean()
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram


def calc_bollinger(series, period=20, std_dev=2):
    """ボリンジャーバンド計算"""
    ma = series.rolling(period).mean()
    std = series.rolling(period).std()
    upper = ma + std_dev * std
    lower = ma - std_dev * std
    return upper, ma, lower


def get_intraday_data(ticker):
    """日中データ取得"""
    try:
        stock = yf.Ticker(ticker)
        # 当日の5分足
        df = stock.history(period="5d", interval=INTRADAY_INTERVAL)
        if df.empty:
            return None
        return df
    except Exception:
        return None


def get_daily_data(ticker):
    """日足データ取得（テクニカル計算用）"""
    try:
        stock = yf.Ticker(ticker)
        df = stock.history(period="3mo", interval="1d")
        if df.empty or len(df) < 20:
            return None
        return df
    except Exception:
        return None


def check_signals(ticker, info, daily_df, intraday_df, prev_state):
    """売買シグナルを判定"""
    signals = []
    code = ticker.replace(".T", "")
    name = info["name"]
    bias = info["bias"]

    if daily_df is None or intraday_df is None:
        return signals, prev_state

    close_daily = daily_df["Close"]
    close_intra = intraday_df["Close"]
    volume_intra = intraday_df["Volume"]
    current_price = close_intra.iloc[-1]

    # --- RSI シグナル ---
    rsi_daily = calc_rsi(close_daily).iloc[-1]
    rsi_intra = calc_rsi(close_intra).iloc[-1] if len(close_intra) > 14 else 50

    prev_rsi = prev_state.get("rsi", 50)

    # RSIが30を下から上にクロス → 買いシグナル
    if prev_rsi < RSI_OVERSOLD and rsi_daily >= RSI_OVERSOLD:
        signals.append(("BUY", f"RSIが{RSI_OVERSOLD}を上抜け（{rsi_daily:.1f}）→ 反発サイン"))

    # RSIが70を上から下にクロス → 売りシグナル
    if prev_rsi > RSI_OVERBOUGHT and rsi_daily <= RSI_OVERBOUGHT:
        signals.append(("SELL", f"RSIが{RSI_OVERBOUGHT}を下抜け（{rsi_daily:.1f}）→ 過熱解消"))

    # 極端なRSI
    if rsi_daily < 25:
        signals.append(("BUY", f"RSI極端に低い（{rsi_daily:.1f}）→ 強い反発期待"))
    if rsi_daily > 80:
        signals.append(("SELL", f"RSI極端に高い（{rsi_daily:.1f}）→ 過熱注意"))

    # --- MACD シグナル ---
    macd_line, signal_line, histogram = calc_macd(close_daily)
    if len(histogram) >= 2:
        prev_hist = histogram.iloc[-2]
        curr_hist = histogram.iloc[-1]

        # MACDゴールデンクロス
        if prev_hist < 0 and curr_hist >= 0:
            signals.append(("BUY", f"MACDゴールデンクロス → 上昇転換サイン"))

        # MACDデッドクロス
        if prev_hist > 0 and curr_hist <= 0:
            signals.append(("SELL", f"MACDデッドクロス → 下降転換サイン"))

    # --- ボリンジャーバンド シグナル ---
    upper, ma, lower = calc_bollinger(close_daily)
    if not np.isnan(upper.iloc[-1]):
        if current_price <= lower.iloc[-1]:
            signals.append(("BUY", f"ボリンジャーバンド下限タッチ（¥{lower.iloc[-1]:,.0f}）→ 反発期待"))
        if current_price >= upper.iloc[-1]:
            signals.append(("SELL", f"ボリンジャーバンド上限タッチ（¥{upper.iloc[-1]:,.0f}）→ 反落注意"))

    # --- 出来高急増 ---
    if len(volume_intra) > 10:
        avg_vol = volume_intra.iloc[-20:].mean() if len(volume_intra) >= 20 else volume_intra.mean()
        latest_vol = volume_intra.iloc[-1]
        if avg_vol > 0 and latest_vol / avg_vol >= VOLUME_SPIKE_RATIO:
            vol_ratio = latest_vol / avg_vol
            signals.append(("BUY" if bias == "buy" else "SELL",
                          f"出来高急増（{vol_ratio:.1f}倍）→ 大口参入の可能性"))

    # --- 急変動アラート ---
    if len(close_intra) >= 2:
        prev_close = close_intra.iloc[-2]
        pct_change = ((current_price - prev_close) / prev_close) * 100
        if abs(pct_change) >= PRICE_MOVE_ALERT:
            if pct_change > 0:
                signals.append(("BUY" if bias == "buy" else "WARN",
                              f"5分間で+{pct_change:.2f}%の急騰"))
            else:
                signals.append(("SELL" if bias == "sell" else "WARN",
                              f"5分間で{pct_change:.2f}%の急落"))

    # --- 移動平均線クロス（5分足） ---
    if len(close_intra) >= 25:
        ma5 = close_intra.rolling(5).mean()
        ma25 = close_intra.rolling(25).mean()
        if len(ma5.dropna()) >= 2 and len(ma25.dropna()) >= 2:
            prev_diff = ma5.iloc[-2] - ma25.iloc[-2]
            curr_diff = ma5.iloc[-1] - ma25.iloc[-1]
            if prev_diff < 0 and curr_diff >= 0:
                signals.append(("BUY", f"5分足 5MA/25MA ゴールデンクロス"))
            if prev_diff > 0 and curr_diff <= 0:
                signals.append(("SELL", f"5分足 5MA/25MA デッドクロス"))

    # --- VWAP シグナル（5分足） ---
    if len(intraday_df) > 5:
        typical = (intraday_df["High"] + intraday_df["Low"] + intraday_df["Close"]) / 3
        cum_vol = intraday_df["Volume"].cumsum()
        cum_tp_vol = (typical * intraday_df["Volume"]).cumsum()
        vwap = cum_tp_vol / cum_vol
        if len(vwap.dropna()) >= 2:
            prev_vs_vwap = close_intra.iloc[-2] - vwap.iloc[-2]
            curr_vs_vwap = close_intra.iloc[-1] - vwap.iloc[-1]
            if prev_vs_vwap < 0 and curr_vs_vwap >= 0:
                signals.append(("BUY", f"VWAP上抜け（VWAP: ¥{vwap.iloc[-1]:,.0f}）→ 買い優勢"))
            if prev_vs_vwap > 0 and curr_vs_vwap <= 0:
                signals.append(("SELL", f"VWAP下抜け（VWAP: ¥{vwap.iloc[-1]:,.0f}）→ 売り優勢"))

    # 状態更新
    new_state = {
        "rsi": rsi_daily,
        "price": current_price,
    }

    return signals, new_state


def print_recommendations():
    """オススメ銘柄を表示"""
    print("\n" + "=" * 70)
    print("  【本日のオススメ銘柄】")
    print("=" * 70)

    print("\n  \033[92m■ 買い候補\033[0m")
    print("  " + "-" * 66)
    for ticker, info in WATCH_LIST.items():
        if info["bias"] == "buy":
            code = ticker.replace(".T", "")
            print(f"  {code} {info['name']}")
            print(f"    → {info['reason']}")
            print()

    print("  \033[91m■ 売り（空売り）候補\033[0m")
    print("  " + "-" * 66)
    for ticker, info in WATCH_LIST.items():
        if info["bias"] == "sell":
            code = ticker.replace(".T", "")
            print(f"  {code} {info['name']}")
            print(f"    → {info['reason']}")
            print()

    print("=" * 70)


def print_status(states, cycle):
    """現在の監視状況を表示"""
    now = datetime.now().strftime("%H:%M:%S")
    print(f"\r  [{now}] 監視中... (サイクル #{cycle})", end="", flush=True)


def main():
    print("\033[1m")
    print("=" * 70)
    print("   東証大型株 デイトレ売買アラームシステム")
    print(f"   {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    print("\033[0m")

    # オススメ表示
    print_recommendations()

    print("\n  アラーム設定:")
    print(f"    監視銘柄数: {len(WATCH_LIST)}")
    print(f"    チェック間隔: {CHECK_INTERVAL}秒")
    print(f"    RSI閾値: 買い<{RSI_OVERSOLD} / 売り>{RSI_OVERBOUGHT}")
    print(f"    出来高急増: 平均の{VOLUME_SPIKE_RATIO}倍以上")
    print(f"    急変動: {PRICE_MOVE_ALERT}%以上")
    print()
    print("  シグナル条件:")
    print("    - RSI クロス（30/70ライン）")
    print("    - MACD ゴールデンクロス / デッドクロス")
    print("    - ボリンジャーバンド タッチ")
    print("    - 出来高急増")
    print("    - 5分足 移動平均線クロス")
    print("    - VWAP 上抜け/下抜け")
    print("    - 急変動（5分間で±1.5%以上）")
    print()
    print("  Ctrl+C で停止")
    print("-" * 70)

    # 初期データ取得
    print("\n  初期データ取得中...")
    states = {}
    daily_cache = {}
    for ticker in WATCH_LIST:
        daily_df = get_daily_data(ticker)
        daily_cache[ticker] = daily_df
        if daily_df is not None:
            rsi_val = calc_rsi(daily_df["Close"]).iloc[-1]
            states[ticker] = {"rsi": rsi_val, "price": daily_df["Close"].iloc[-1]}
        else:
            states[ticker] = {"rsi": 50, "price": 0}

    print("  初期データ取得完了。監視開始します。\n")

    # 通知済みシグナル管理（同じシグナルの連発防止）
    notified = {}
    cycle = 0
    daily_refresh_counter = 0

    try:
        while True:
            cycle += 1
            daily_refresh_counter += 1

            # 日足データは10分に1回更新
            if daily_refresh_counter >= 10:
                daily_refresh_counter = 0
                for ticker in WATCH_LIST:
                    df = get_daily_data(ticker)
                    if df is not None:
                        daily_cache[ticker] = df

            # 各銘柄をチェック
            for ticker, info in WATCH_LIST.items():
                intraday_df = get_intraday_data(ticker)
                daily_df = daily_cache.get(ticker)

                signals, new_state = check_signals(
                    ticker, info, daily_df, intraday_df, states.get(ticker, {})
                )
                states[ticker] = new_state

                code = ticker.replace(".T", "")
                name = info["name"]
                price = new_state.get("price", 0)

                for signal_type, message in signals:
                    # 同一シグナルの通知制限（5分間）
                    sig_key = f"{ticker}:{signal_type}:{message[:20]}"
                    last_notified = notified.get(sig_key, 0)
                    if time.time() - last_notified < 300:
                        continue
                    notified[sig_key] = time.time()

                    # ターミナル通知
                    notify_terminal(signal_type, code, name, message, price)

                    # macOS通知
                    if signal_type == "BUY":
                        notify_mac(
                            f"買いシグナル: {code} {name}",
                            f"¥{price:,.0f} - {message}",
                            "Glass"
                        )
                    elif signal_type == "SELL":
                        notify_mac(
                            f"売りシグナル: {code} {name}",
                            f"¥{price:,.0f} - {message}",
                            "Basso"
                        )
                    else:
                        notify_mac(
                            f"注意: {code} {name}",
                            f"¥{price:,.0f} - {message}",
                            "Purr"
                        )

            print_status(states, cycle)

            # 取引時間外チェック（9:00-15:00）
            now = datetime.now()
            hour = now.hour
            if hour < 9 or hour >= 15:
                print(f"\n\n  ⏸  取引時間外です（{now.strftime('%H:%M')}）。次の取引時間まで待機中...")
                # 次の9:00まで待機（簡易版：5分おきにチェック）
                time.sleep(300)
                continue

            time.sleep(CHECK_INTERVAL)

    except KeyboardInterrupt:
        print("\n\n  監視を停止しました。")

        # セッションサマリー
        print("\n" + "=" * 70)
        print("  【セッションサマリー】")
        print("=" * 70)
        print(f"  監視サイクル: {cycle}回")
        print(f"  検出シグナル: {len(notified)}件")
        if notified:
            print("  シグナル履歴:")
            for key in notified:
                parts = key.split(":")
                print(f"    {parts[0]} [{parts[1]}] {parts[2]}...")
        print("=" * 70)
        print()


if __name__ == "__main__":
    main()
