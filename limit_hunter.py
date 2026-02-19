#!/usr/bin/env python3
"""
ストップ高/ストップ安 張り付き候補スクリーナー
- 値幅制限までの距離を計算
- 出来高急増 + モメンタム + ギャップを総合判定
- 大型株 + 中小型の注目銘柄を横断スキャン
"""

import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime
import time
import sys
import concurrent.futures
import warnings
warnings.filterwarnings("ignore")

# === 値幅制限テーブル（東証の制限値幅） ===
LIMIT_TABLE = [
    (100,       30),
    (200,       50),
    (500,       80),
    (700,      100),
    (1000,     150),
    (1500,     300),
    (2000,     400),
    (3000,     500),
    (5000,     700),
    (7000,    1000),
    (10000,   1500),
    (15000,   3000),
    (20000,   4000),
    (30000,   5000),
    (50000,   7000),
    (70000,  10000),
    (100000, 15000),
    (150000, 30000),
    (200000, 40000),
    (300000, 50000),
    (500000, 70000),
    (700000,100000),
    (1000000,150000),
    (1500000,300000),
    (2000000,400000),
    (3000000,500000),
    (5000000,700000),
    (float("inf"), 1000000),
]

def get_limit_range(base_price):
    """基準価格から値幅制限を取得"""
    for threshold, limit in LIMIT_TABLE:
        if base_price < threshold:
            return limit
    return 1000000

# === スキャン対象銘柄（大型+中小型の注目銘柄） ===
SCAN_TICKERS = {
    # 大型（既存）
    "8035.T": "東京エレクトロン",
    "6857.T": "アドバンテスト",
    "6920.T": "レーザーテック",
    "6146.T": "ディスコ",
    "9984.T": "ソフトバンクG",
    "6758.T": "ソニーG",
    "7203.T": "トヨタ自動車",
    "7011.T": "三菱重工業",
    "5803.T": "フジクラ",
    "6526.T": "ソシオネクスト",
    "6723.T": "ルネサス",
    "8306.T": "三菱UFJ",
    "8316.T": "三井住友FG",
    "6098.T": "リクルートHD",
    "4568.T": "第一三共",
    "6501.T": "日立製作所",
    "7974.T": "任天堂",
    "6981.T": "村田製作所",
    "4063.T": "信越化学",
    "8058.T": "三菱商事",
    "6367.T": "ダイキン",
    "6594.T": "日本電産",
    "6762.T": "TDK",
    "4519.T": "中外製薬",
    "8766.T": "東京海上HD",
    "6954.T": "ファナック",
    # 中小型（ボラティリティ高め・張り付き実績あり系）
    "3778.T": "さくらインターネット",
    "4385.T": "メルカリ",
    "9552.T": "M&A総研",
    "5765.T": "テクノフレックス",
    "4478.T": "フリー",
    "7342.T": "ウェルスナビ",
    "4485.T": "JTOWER",
    "3993.T": "PKSHA",
    "4880.T": "セルソース",
    "5765.T": "テクノフレックス",
    "3658.T": "イーブック",
    "4180.T": "Appier",
    "4431.T": "スマレジ",
    "9348.T": "ispace",
    "5765.T": "テクノフレックス",
    "4AI.T":  "Laboro.AI",
    "6255.T": "NPC",
    "3935.T": "エディア",
    "4215.T": "タキロンCI",
    "6616.T": "トレックスセミ",
    "6890.T": "フェローテック",
    "3825.T": "リミックスポイント",
    "2158.T": "FRONTEO",
    "3906.T": "ALBERT",
    "4592.T": "サンバイオ",
    "7794.T": "イーディーピー",
    "5765.T": "テクノフレックス",
    "4170.T": "Kaizen Platform",
    "6324.T": "ハーモニック",
    "7071.T": "アンビス",
    "4107.T": "伊勢化学",
    "3264.T": "アスコット",
    "2160.T": "ジーエヌアイ",
    "4483.T": "JMDC",
    "3479.T": "TKP",
}


def analyze_limit_potential(ticker, name):
    """張り付き可能性を分析"""
    try:
        stock = yf.Ticker(ticker)

        # 日足
        daily = stock.history(period="1mo", interval="1d")
        if daily.empty or len(daily) < 3:
            return None

        prev_close = daily["Close"].iloc[-2]  # 前日終値（基準価格）
        today_open = daily["Open"].iloc[-1]
        today_high = daily["High"].iloc[-1]
        today_low = daily["Low"].iloc[-1]
        today_close = daily["Close"].iloc[-1]
        today_vol = daily["Volume"].iloc[-1]

        # 過去平均出来高
        avg_vol = daily["Volume"].iloc[-10:-1].mean() if len(daily) >= 11 else daily["Volume"].iloc[:-1].mean()

        # 値幅制限
        limit_range = get_limit_range(prev_close)
        limit_up = prev_close + limit_range      # ストップ高
        limit_down = prev_close - limit_range     # ストップ安

        # 現在値からストップ高/安までの距離
        dist_to_up = limit_up - today_close
        dist_to_down = today_close - limit_down
        dist_to_up_pct = (dist_to_up / today_close) * 100
        dist_to_down_pct = (dist_to_down / today_close) * 100

        # 本日の値動き
        today_change = today_close - prev_close
        today_change_pct = (today_change / prev_close) * 100
        limit_used_pct = abs(today_change) / limit_range * 100  # 値幅消化率

        # 出来高倍率
        vol_ratio = today_vol / avg_vol if avg_vol > 0 else 1

        # ギャップ（寄り付きギャップ）
        gap = today_open - prev_close
        gap_pct = (gap / prev_close) * 100

        # 勢い（高値が上限に近いか）
        intraday_range = today_high - today_low
        intraday_range_pct = (intraday_range / today_close) * 100

        # 5分足で直近の勢いを見る
        momentum_score = 0
        try:
            intra = stock.history(period="1d", interval="5m")
            if not intra.empty and len(intra) >= 6:
                last_6 = intra["Close"].tail(6)
                recent_trend = (last_6.iloc[-1] - last_6.iloc[0]) / last_6.iloc[0] * 100
                if recent_trend > 1.0:
                    momentum_score += 20
                elif recent_trend > 0.5:
                    momentum_score += 10

                # 直近出来高加速
                vol_last_3 = intra["Volume"].tail(3).mean()
                vol_prev_3 = intra["Volume"].iloc[-6:-3].mean()
                if vol_prev_3 > 0 and vol_last_3 / vol_prev_3 > 2:
                    momentum_score += 15
                elif vol_prev_3 > 0 and vol_last_3 / vol_prev_3 > 1.5:
                    momentum_score += 10
        except:
            pass

        # === 張り付きスコア計算 ===
        score_up = 0   # ストップ高の可能性
        score_down = 0 # ストップ安の可能性

        # 値幅消化率（大きいほど限界に近い）
        if today_change > 0:
            if limit_used_pct >= 80:
                score_up += 40
            elif limit_used_pct >= 60:
                score_up += 30
            elif limit_used_pct >= 40:
                score_up += 20
            elif limit_used_pct >= 20:
                score_up += 10
        else:
            if limit_used_pct >= 80:
                score_down += 40
            elif limit_used_pct >= 60:
                score_down += 30
            elif limit_used_pct >= 40:
                score_down += 20
            elif limit_used_pct >= 20:
                score_down += 10

        # 出来高急増
        if vol_ratio >= 5:
            score_up += 20
            score_down += 20
        elif vol_ratio >= 3:
            score_up += 15
            score_down += 15
        elif vol_ratio >= 2:
            score_up += 10
            score_down += 10

        # ギャップアップ/ダウン
        if gap_pct > 3:
            score_up += 15
        elif gap_pct > 1:
            score_up += 10
        if gap_pct < -3:
            score_down += 15
        elif gap_pct < -1:
            score_down += 10

        # モメンタム
        if today_change > 0:
            score_up += momentum_score
        else:
            score_down += momentum_score

        # 連続上昇/下落
        consecutive = 0
        for i in range(min(5, len(daily) - 1)):
            idx = -(i + 1)
            if daily["Close"].iloc[idx] > daily["Close"].iloc[idx - 1]:
                consecutive += 1
            else:
                break
        if consecutive >= 3:
            score_up += 10

        consecutive_down = 0
        for i in range(min(5, len(daily) - 1)):
            idx = -(i + 1)
            if daily["Close"].iloc[idx] < daily["Close"].iloc[idx - 1]:
                consecutive_down += 1
            else:
                break
        if consecutive_down >= 3:
            score_down += 10

        # 高値引け（引けがほぼ高値）
        if intraday_range > 0:
            high_close_ratio = (today_close - today_low) / intraday_range
            if high_close_ratio > 0.9 and today_change > 0:
                score_up += 10  # 高値引け → 翌日も上
            low_close_ratio = (today_high - today_close) / intraday_range
            if low_close_ratio > 0.9 and today_change < 0:
                score_down += 10  # 安値引け → 翌日も下

        # どちらが高いか
        if score_up > score_down:
            direction = "ストップ高"
            score = score_up
            target = limit_up
            distance = dist_to_up
            distance_pct = dist_to_up_pct
        else:
            direction = "ストップ安"
            score = score_down
            target = limit_down
            distance = dist_to_down
            distance_pct = dist_to_down_pct

        if score < 15:
            return None

        return {
            "ticker": ticker.replace(".T", ""),
            "name": name,
            "price": today_close,
            "prev_close": prev_close,
            "change_pct": today_change_pct,
            "limit_up": limit_up,
            "limit_down": limit_down,
            "limit_range": limit_range,
            "limit_used_pct": limit_used_pct,
            "direction": direction,
            "target": target,
            "distance": abs(distance),
            "distance_pct": distance_pct,
            "vol_ratio": vol_ratio,
            "gap_pct": gap_pct,
            "score": score,
            "intraday_range_pct": intraday_range_pct,
            "_score_up": score_up,
            "_score_down": score_down,
        }

    except Exception as e:
        return None


def main():
    print()
    print("\033[1m" + "=" * 78)
    print("  ストップ高/ストップ安 張り付き候補スクリーナー")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 78 + "\033[0m")
    print(f"\n  スキャン対象: {len(SCAN_TICKERS)}銘柄（大型+中小型）")
    print("  データ取得中...\n")

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        futures = {
            ex.submit(analyze_limit_potential, t, n): (t, n)
            for t, n in SCAN_TICKERS.items()
        }
        done = 0
        total = len(futures)
        for f in concurrent.futures.as_completed(futures):
            done += 1
            t, n = futures[f]
            sys.stdout.write(f"\r  処理中... {done}/{total} ({t})" + " " * 20)
            sys.stdout.flush()
            try:
                r = f.result()
                if r:
                    results.append(r)
            except:
                pass

    print("\n")

    if not results:
        print("  張り付き候補は見つかりませんでした。")
        return

    # スコア順ソート
    results.sort(key=lambda x: x["score"], reverse=True)

    # ========== ストップ高候補 ==========
    up_candidates = [r for r in results if r["direction"] == "ストップ高"]
    down_candidates = [r for r in results if r["direction"] == "ストップ安"]

    print("\033[92m" + "=" * 78)
    print("  【ストップ高 張り付き候補】")
    print("=" * 78 + "\033[0m")

    if not up_candidates:
        print("  該当なし")
    else:
        for i, r in enumerate(up_candidates[:15], 1):
            # 危険度表示
            if r["score"] >= 60:
                heat = "\033[91m★★★ 極めて高い\033[0m"
                bar_color = "\033[91m"
            elif r["score"] >= 40:
                heat = "\033[93m★★☆ 高い     \033[0m"
                bar_color = "\033[93m"
            elif r["score"] >= 25:
                heat = "\033[96m★☆☆ やや高い  \033[0m"
                bar_color = "\033[96m"
            else:
                heat = "\033[90m☆☆☆ 低い     \033[0m"
                bar_color = "\033[90m"

            # 値幅消化バー
            used = min(r["limit_used_pct"], 100)
            bar_len = 20
            filled = int(used / 100 * bar_len)
            limit_bar = f"{bar_color}{'█' * filled}{'░' * (bar_len - filled)}\033[0m {used:.0f}%"

            print(f"""
  {i:>2}. \033[1m{r['ticker']}  {r['name']}\033[0m
      現在値: ¥{r['price']:,.0f}  (前日比 {r['change_pct']:+.2f}%)
      ストップ高: ¥{r['limit_up']:,.0f}  (残り ¥{r['distance']:,.0f} / {r['distance_pct']:.1f}%)
      値幅消化: {limit_bar}
      出来高: {r['vol_ratio']:.1f}倍  ギャップ: {r['gap_pct']:+.1f}%  日中値幅: {r['intraday_range_pct']:.1f}%
      張り付き確率: {heat}  スコア: {r['score']}""")

    print()
    print("\033[91m" + "=" * 78)
    print("  【ストップ安 張り付き候補】")
    print("=" * 78 + "\033[0m")

    if not down_candidates:
        print("  該当なし")
    else:
        for i, r in enumerate(down_candidates[:10], 1):
            if r["score"] >= 60:
                heat = "\033[91m★★★ 極めて高い\033[0m"
                bar_color = "\033[91m"
            elif r["score"] >= 40:
                heat = "\033[93m★★☆ 高い     \033[0m"
                bar_color = "\033[93m"
            elif r["score"] >= 25:
                heat = "\033[96m★☆☆ やや高い  \033[0m"
                bar_color = "\033[96m"
            else:
                heat = "\033[90m☆☆☆ 低い     \033[0m"
                bar_color = "\033[90m"

            used = min(r["limit_used_pct"], 100)
            bar_len = 20
            filled = int(used / 100 * bar_len)
            limit_bar = f"{bar_color}{'█' * filled}{'░' * (bar_len - filled)}\033[0m {used:.0f}%"

            print(f"""
  {i:>2}. \033[1m{r['ticker']}  {r['name']}\033[0m
      現在値: ¥{r['price']:,.0f}  (前日比 {r['change_pct']:+.2f}%)
      ストップ安: ¥{r['limit_down']:,.0f}  (残り ¥{r['distance']:,.0f} / {r['distance_pct']:.1f}%)
      値幅消化: {limit_bar}
      出来高: {r['vol_ratio']:.1f}倍  ギャップ: {r['gap_pct']:+.1f}%  日中値幅: {r['intraday_range_pct']:.1f}%
      張り付き確率: {heat}  スコア: {r['score']}""")

    # ========== 早見表 ==========
    print("\n")
    print("=" * 78)
    print("  【張り付き候補 早見表】スコア順")
    print("=" * 78)
    print(f"  {'#':>2} {'CODE':<6} {'NAME':<14} {'方向':<8} {'現在値':>9} {'目標値':>9} {'残り':>7} {'消化率':>5} {'出来高':>5} {'SCORE':>5}")
    print(f"  {'-' * 76}")

    for i, r in enumerate(results[:20], 1):
        if r["score"] >= 60:
            sc = f"\033[91m{r['score']:>4}\033[0m"
        elif r["score"] >= 40:
            sc = f"\033[93m{r['score']:>4}\033[0m"
        else:
            sc = f"\033[96m{r['score']:>4}\033[0m"

        dir_str = f"\033[92m↑S高\033[0m" if r["direction"] == "ストップ高" else f"\033[91m↓S安\033[0m"
        print(f"  {i:>2} {r['ticker']:<6} {r['name']:<12} {dir_str}  ¥{r['price']:>8,.0f} ¥{r['target']:>8,.0f} {r['distance_pct']:>5.1f}% {r['limit_used_pct']:>4.0f}% {r['vol_ratio']:>4.1f}x  {sc}")

    # ========== 注意事項 ==========
    print()
    print("-" * 78)
    print("  ※ 張り付きスコアは値幅消化率・出来高・ギャップ・モメンタムから算出")
    print("  ※ ★★★ = スコア60以上: 張り付き可能性かなり高い")
    print("  ※ ★★☆ = スコア40以上: 注目。後場にかけて加速する可能性")
    print("  ※ ★☆☆ = スコア25以上: やや兆候あり。ウォッチリスト入り")
    print("  ※ ストップ高狙いは寄り付き直後 or 後場寄りが勝負所")
    print("  ※ 張り付き銘柄は翌日GU/GDリスクも大きい。ロット管理必須")
    print("-" * 78)


if __name__ == "__main__":
    main()
