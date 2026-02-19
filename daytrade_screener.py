#!/usr/bin/env python3
"""
東証大型株デイトレスクリーニングツール
- 出来高・流動性
- ボラティリティ（ATR, 日中値幅）
- テクニカル指標（RSI, 移動平均線, VWAP）
- 総合スコアでランキング
"""

import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import warnings
import sys
import concurrent.futures

warnings.filterwarnings("ignore")

# ========== 東証大型株リスト（TOPIX Core30 + Large70 相当） ==========
LARGE_CAP_TICKERS = {
    # TOPIX Core30 相当
    "7203.T": "トヨタ自動車",
    "6758.T": "ソニーG",
    "6861.T": "キーエンス",
    "8306.T": "三菱UFJ",
    "9432.T": "NTT",
    "6501.T": "日立製作所",
    "9984.T": "ソフトバンクG",
    "8035.T": "東京エレクトロン",
    "6902.T": "デンソー",
    "7741.T": "HOYA",
    "4063.T": "信越化学",
    "7974.T": "任天堂",
    "6098.T": "リクルートHD",
    "4502.T": "武田薬品",
    "8766.T": "東京海上HD",
    "6367.T": "ダイキン工業",
    "9433.T": "KDDI",
    "4568.T": "第一三共",
    "6594.T": "日本電産",
    "8058.T": "三菱商事",
    "7267.T": "ホンダ",
    "3382.T": "セブン&iHD",
    "9434.T": "ソフトバンク",
    "6981.T": "村田製作所",
    "4519.T": "中外製薬",
    "8001.T": "伊藤忠商事",
    "8316.T": "三井住友FG",
    "6273.T": "SMC",
    "2914.T": "日本たばこ",
    "8411.T": "みずほFG",
    # Large70 相当
    "6920.T": "レーザーテック",
    "6857.T": "アドバンテスト",
    "4661.T": "オリエンタルランド",
    "6762.T": "TDK",
    "7751.T": "キヤノン",
    "6954.T": "ファナック",
    "9983.T": "ファーストリテイリング",
    "4901.T": "富士フイルムHD",
    "6503.T": "三菱電機",
    "7832.T": "バンダイナムコHD",
    "3659.T": "ネクソン",
    "5108.T": "ブリヂストン",
    "6301.T": "コマツ",
    "4543.T": "テルモ",
    "8031.T": "三井物産",
    "9613.T": "NTTデータG",
    "6752.T": "パナソニックHD",
    "4503.T": "アステラス製薬",
    "7201.T": "日産自動車",
    "3407.T": "旭化成",
    "6723.T": "ルネサスエレクトロニクス",
    "8802.T": "三菱地所",
    "2801.T": "キッコーマン",
    "6586.T": "マキタ",
    "5803.T": "フジクラ",
    "7011.T": "三菱重工業",
    "6526.T": "ソシオネクスト",
    "6146.T": "ディスコ",
    "6971.T": "京セラ",
    "9101.T": "日本郵船",
    "2502.T": "アサヒグループHD",
    "8015.T": "豊田通商",
    "6479.T": "ミネベアミツミ",
    "6504.T": "富士電機",
    "7733.T": "オリンパス",
    "5401.T": "日本製鉄",
    "7269.T": "スズキ",
    "6988.T": "日東電工",
    "8830.T": "住友不動産",
    "1925.T": "大和ハウス工業",
}


def fetch_stock_data(ticker, period="3mo", interval="1d"):
    """指定銘柄のデータを取得"""
    try:
        stock = yf.Ticker(ticker)
        df = stock.history(period=period, interval=interval)
        if df.empty or len(df) < 20:
            return None
        return df
    except Exception:
        return None


def calc_rsi(series, period=14):
    """RSI計算"""
    delta = series.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)
    avg_gain = gain.rolling(window=period).mean()
    avg_loss = loss.rolling(window=period).mean()
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


def calc_atr(df, period=14):
    """ATR計算"""
    high = df["High"]
    low = df["Low"]
    close = df["Close"]
    tr1 = high - low
    tr2 = abs(high - close.shift(1))
    tr3 = abs(low - close.shift(1))
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    return tr.rolling(window=period).mean()


def calc_vwap(df):
    """直近日のVWAP概算（日足ベースの近似）"""
    typical_price = (df["High"] + df["Low"] + df["Close"]) / 3
    return typical_price.iloc[-1]


def analyze_stock(ticker, name):
    """個別銘柄を分析しスコアリング"""
    df = fetch_stock_data(ticker)
    if df is None:
        return None

    close = df["Close"]
    volume = df["Volume"]
    high = df["High"]
    low = df["Low"]
    latest = close.iloc[-1]

    # --- 出来高・流動性 ---
    avg_vol_20 = volume.rolling(20).mean().iloc[-1]
    latest_vol = volume.iloc[-1]
    vol_ratio = latest_vol / avg_vol_20 if avg_vol_20 > 0 else 0
    turnover = latest_vol * latest  # 売買代金概算

    # --- ボラティリティ ---
    atr = calc_atr(df)
    atr_latest = atr.iloc[-1]
    atr_pct = (atr_latest / latest) * 100  # ATR%

    # 日中値幅率（過去5日平均）
    intraday_range = ((high - low) / close * 100)
    avg_intraday_range = intraday_range.tail(5).mean()

    # --- テクニカル ---
    rsi = calc_rsi(close)
    rsi_latest = rsi.iloc[-1]

    ma5 = close.rolling(5).mean().iloc[-1]
    ma25 = close.rolling(25).mean().iloc[-1]

    # トレンド判定
    trend_score = 0
    if latest > ma5:
        trend_score += 1
    if ma5 > ma25:
        trend_score += 1
    if latest > ma25:
        trend_score += 1

    # 5日間の値動き方向
    pct_5d = ((latest - close.iloc[-6]) / close.iloc[-6] * 100) if len(close) >= 6 else 0
    pct_1d = ((latest - close.iloc[-2]) / close.iloc[-2] * 100) if len(close) >= 2 else 0

    # VWAP
    vwap = calc_vwap(df)
    vwap_diff = ((latest - vwap) / vwap) * 100

    # --- 総合スコア計算 ---
    score = 0

    # 出来高スコア (0-25)
    if turnover >= 10_000_000_000:  # 100億円以上
        score += 25
    elif turnover >= 5_000_000_000:
        score += 20
    elif turnover >= 1_000_000_000:
        score += 15
    elif turnover >= 500_000_000:
        score += 10
    else:
        score += 5

    # 出来高急増ボーナス
    if vol_ratio >= 2.0:
        score += 10
    elif vol_ratio >= 1.5:
        score += 5

    # ボラティリティスコア (0-25)
    if 2.0 <= atr_pct <= 5.0:
        score += 25  # デイトレに最適な範囲
    elif 1.5 <= atr_pct < 2.0:
        score += 20
    elif 1.0 <= atr_pct < 1.5:
        score += 15
    elif atr_pct > 5.0:
        score += 10  # 高すぎるリスク
    else:
        score += 5

    # 日中値幅スコア
    if avg_intraday_range >= 3.0:
        score += 10
    elif avg_intraday_range >= 2.0:
        score += 8
    elif avg_intraday_range >= 1.5:
        score += 5

    # テクニカルスコア (0-25)
    # RSI: 30-70が中立、極端な値はエントリーチャンス
    if 30 <= rsi_latest <= 40 or 60 <= rsi_latest <= 70:
        score += 15  # 反転の可能性
    elif rsi_latest < 30 or rsi_latest > 70:
        score += 10  # 過熱/過売りは注意
    else:
        score += 5

    # トレンドスコア
    score += trend_score * 5

    return {
        "コード": ticker.replace(".T", ""),
        "銘柄名": name,
        "株価": f"¥{latest:,.0f}",
        "前日比%": f"{pct_1d:+.2f}%",
        "5日比%": f"{pct_5d:+.2f}%",
        "売買代金(億)": f"{turnover / 1e8:,.0f}",
        "出来高比": f"{vol_ratio:.2f}x",
        "ATR%": f"{atr_pct:.2f}%",
        "日中値幅%": f"{avg_intraday_range:.2f}%",
        "RSI": f"{rsi_latest:.1f}",
        "トレンド": ["↓↓↓", "↓↓", "↓", "→", "↑", "↑↑", "↑↑↑"][trend_score + 3] if -3 <= trend_score <= 3 else "→",
        "総合スコア": score,
        "_turnover": turnover,
        "_vol_ratio": vol_ratio,
        "_atr_pct": atr_pct,
        "_rsi": rsi_latest,
        "_avg_range": avg_intraday_range,
    }


def main():
    print("=" * 80)
    print("  東証大型株 デイトレスクリーニング")
    print(f"  実行日時: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 80)
    print(f"\n対象銘柄数: {len(LARGE_CAP_TICKERS)}銘柄")
    print("データ取得中...\n")

    results = []
    errors = []

    # 並列でデータ取得
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        futures = {
            executor.submit(analyze_stock, ticker, name): (ticker, name)
            for ticker, name in LARGE_CAP_TICKERS.items()
        }
        done = 0
        total = len(futures)
        for future in concurrent.futures.as_completed(futures):
            done += 1
            ticker, name = futures[future]
            sys.stdout.write(f"\r  処理中... {done}/{total} ({ticker})" + " " * 20)
            sys.stdout.flush()
            try:
                result = future.result()
                if result:
                    results.append(result)
                else:
                    errors.append(ticker)
            except Exception as e:
                errors.append(f"{ticker}: {e}")

    print("\n")

    if not results:
        print("データ取得に失敗しました。ネットワーク接続を確認してください。")
        return

    # スコア順にソート
    results.sort(key=lambda x: x["総合スコア"], reverse=True)

    # ========== 総合ランキング TOP20 ==========
    print("=" * 80)
    print("  【総合スコア TOP20】デイトレ候補銘柄")
    print("=" * 80)

    display_cols = ["コード", "銘柄名", "株価", "前日比%", "売買代金(億)", "出来高比",
                    "ATR%", "日中値幅%", "RSI", "トレンド", "総合スコア"]
    df_result = pd.DataFrame(results[:20])[display_cols]
    df_result.index = range(1, len(df_result) + 1)
    df_result.index.name = "順位"
    print(df_result.to_string())

    # ========== カテゴリ別 TOP5 ==========
    print("\n")
    print("=" * 80)
    print("  【出来高急増 TOP5】注目の出来高変化")
    print("=" * 80)
    vol_sorted = sorted(results, key=lambda x: x["_vol_ratio"], reverse=True)[:5]
    for i, r in enumerate(vol_sorted, 1):
        print(f"  {i}. {r['コード']} {r['銘柄名']:　<10} 出来高比: {r['出来高比']}  売買代金: {r['売買代金(億)']}億円  株価: {r['株価']}")

    print("\n")
    print("=" * 80)
    print("  【ボラティリティ TOP5】値動きの大きい銘柄")
    print("=" * 80)
    vol_sorted = sorted(results, key=lambda x: x["_atr_pct"], reverse=True)[:5]
    for i, r in enumerate(vol_sorted, 1):
        print(f"  {i}. {r['コード']} {r['銘柄名']:　<10} ATR%: {r['ATR%']}  日中値幅: {r['日中値幅%']}  株価: {r['株価']}")

    print("\n")
    print("=" * 80)
    print("  【売買代金 TOP5】流動性の高い銘柄")
    print("=" * 80)
    turn_sorted = sorted(results, key=lambda x: x["_turnover"], reverse=True)[:5]
    for i, r in enumerate(turn_sorted, 1):
        print(f"  {i}. {r['コード']} {r['銘柄名']:　<10} 売買代金: {r['売買代金(億)']}億円  出来高比: {r['出来高比']}  株価: {r['株価']}")

    print("\n")
    print("=" * 80)
    print("  【RSI注目銘柄】過熱/過売りシグナル")
    print("=" * 80)
    oversold = [r for r in results if r["_rsi"] < 30]
    overbought = [r for r in results if r["_rsi"] > 70]
    if oversold:
        print("  ▼ 売られすぎ (RSI < 30) - 反発狙い候補:")
        for r in oversold:
            print(f"    {r['コード']} {r['銘柄名']:　<10} RSI: {r['RSI']}  株価: {r['株価']}  前日比: {r['前日比%']}")
    if overbought:
        print("  ▲ 買われすぎ (RSI > 70) - 利確/空売り候補:")
        for r in overbought:
            print(f"    {r['コード']} {r['銘柄名']:　<10} RSI: {r['RSI']}  株価: {r['株価']}  前日比: {r['前日比%']}")
    if not oversold and not overbought:
        print("  現在、極端なRSIシグナルの銘柄はありません。")

    # ========== 注意事項 ==========
    print("\n")
    print("-" * 80)
    print("  ※ 本ツールは情報提供を目的としており、投資助言ではありません。")
    print("  ※ デイトレードは高リスクです。投資判断は自己責任でお願いします。")
    print("  ※ データはYahoo Finance経由で取得。リアルタイムではなく遅延があります。")
    print("-" * 80)

    if errors:
        print(f"\n  ⚠ データ取得失敗: {len(errors)}銘柄")


if __name__ == "__main__":
    main()
