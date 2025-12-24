import streamlit as st
import pandas as pd
from datetime import date
import math

# 必ず最初
st.set_page_config(
    page_title="電力切替シミュレーション",
    layout="wide"
)

# 見出しサイズ調整CSS
st.set_page_config(
    page_title="電力切替シミュレーション",
    layout="wide"
)

st.markdown("""
<style>
.section-title {
    font-size: 19px;
    font-weight: 700;
    margin-top: 1.4em;
    margin-bottom: 0.6em;
}
</style>
""", unsafe_allow_html=True)

# ==================================================
# マスタ定義（内部マスタ）
# ==================================================


AREAS = ["北海道", "東北", "東京", "中部", "北陸", "関西", "中国", "四国", "九州"]
VOLTAGES = ["高圧", "特別高圧"]
CALC_METHODS = ["30分値", "月間使用量", "単月使用量"]
COMPARE_TARGETS = ["標準メニュー", "最終保証"]
GREEN_PLANS = ["GREEN 10", "GREEN 100"]
MANAGEMENT_FEES = [3.0, 2.0, 1.5]

# 固定電源単価（円/kWh）
FIXED_POWER_PRICE = {
    "北海道": 30.77, "東北": 28.28, "東京": 25.56, "中部": 20.00,
    "北陸": 17.20, "関西": 20.00, "中国": 20.90, "四国": 20.00, "九州": 20.00
}

# 非化石価格（円/kWh）
NON_FOSSIL_PRICE = {"GREEN 10": 0.14, "GREEN 100": 1.43}

# 容量拠出金（円/kWh 相当）
CAPACITY_PRICE = {"24年度": 2.5, "25年度": 0.8}

# 需給管理手数料（円/kWh）
SUPPLY_MGMT_FEE = 0.42

# 託送（円/kW、円/kWh、損失率）
TAKUSO = {
    ("北海道", "高圧"): {"basic_kw": 842.6, "var_kwh": 2.28, "loss": 0.047},
    ("北海道", "特別高圧"): {"basic_kw": 515.9, "var_kwh": 1.02, "loss": 0.020},
    ("東北", "高圧"): {"basic_kw": 728.2, "var_kwh": 2.15, "loss": 0.052},
    ("東北", "特別高圧"): {"basic_kw": 465.5, "var_kwh": 0.97, "loss": 0.019},
    ("東京", "高圧"): {"basic_kw": 653.87, "var_kwh": 1.84, "loss": 0.037},
    ("東京", "特別高圧"): {"basic_kw": 423.39, "var_kwh": 0.91, "loss": 0.013},
    ("中部", "高圧"): {"basic_kw": 467.5, "var_kwh": 2.21, "loss": 0.038},
    ("中部", "特別高圧"): {"basic_kw": 357.5, "var_kwh": 0.88, "loss": 0.025},
    ("北陸", "高圧"): {"basic_kw": 748.0, "var_kwh": 1.76, "loss": 0.034},
    ("北陸", "特別高圧"): {"basic_kw": 572.0, "var_kwh": 0.85, "loss": 0.013},
    ("関西", "高圧"): {"basic_kw": 663.3, "var_kwh": 2.29, "loss": 0.042},
    ("関西", "特別高圧"): {"basic_kw": 440.0, "var_kwh": 0.84, "loss": 0.029},
    ("中国", "高圧"): {"basic_kw": 658.9, "var_kwh": 2.43, "loss": 0.044},
    ("中国", "特別高圧"): {"basic_kw": 383.9, "var_kwh": 0.70, "loss": 0.025},
    ("四国", "高圧"): {"basic_kw": 712.8, "var_kwh": 2.01, "loss": 0.041},
    ("四国", "特別高圧"): {"basic_kw": 510.4, "var_kwh": 0.77, "loss": 0.013},
    ("九州", "高圧"): {"basic_kw": 553.28, "var_kwh": 2.61, "loss": 0.032},
    ("九州", "特別高圧"): {"basic_kw": 482.05, "var_kwh": 1.27, "loss": 0.013},
}

# 夏季月（仮定：7-9月）
SUMMER_MONTHS = {7, 8, 9}

# 市場価格下限・下限時市場調整単価（現状は0として明示）
MARKET_FLOOR = 0.0
FLOOR_ADJ_SUMMER = 0.0
FLOOR_ADJ_OTHER = 0.0

# 初期値
DEFAULT_AREA = "東京"
DEFAULT_VOLTAGE = "高圧"
DEFAULT_CONTRACT_KW = 200.0
DEFAULT_GREEN = "GREEN 10"
DEFAULT_COMPARE = "標準メニュー"
DEFAULT_HYBRID_RATIO = 0.30
DEFAULT_MARKET_PRICE = 15.0

# ==================================================
# 標準メニュー単価（全件定義：85行）
# キーは (エリア, 電圧区分, プラン名)
# ==================================================

STANDARD_MENU_TARIFF = {
    ("北海道", "高圧", "高圧業務用電力"): {"basic_kw": 2693.20, "summer_kwh": 23.40, "other_kwh": 23.40},
    ("北海道", "特別高圧", "特別高圧業務用電力A(30kV)"): {"basic_kw": 2630.50, "summer_kwh": 21.02, "other_kwh": 21.02},
    ("北海道", "特別高圧", "特別高圧業務用電力A(60kV)"): {"basic_kw": 2619.50, "summer_kwh": 20.98, "other_kwh": 20.98},
    ("北海道", "特別高圧", "特別高圧産業用電力A(30kV)"): {"basic_kw": 2696.50, "summer_kwh": 20.07, "other_kwh": 20.07},
    ("北海道", "特別高圧", "特別高圧産業用電力A(60kV)"): {"basic_kw": 2685.50, "summer_kwh": 20.03, "other_kwh": 20.03},
    ("北海道", "高圧", "高圧産業用電力一般"): {"basic_kw": 2880.20, "summer_kwh": 21.62, "other_kwh": 21.62},
    ("北海道", "高圧", "高圧産業用電力Ⅰ型"): {"basic_kw": 2264.20, "summer_kwh": 23.16, "other_kwh": 23.16},
    ("北海道", "高圧", "高圧産業用電力Ⅱ型"): {"basic_kw": 2550.20, "summer_kwh": 22.33, "other_kwh": 22.33},
    ("北海道", "高圧", "高圧産業用電力Ⅲ型"): {"basic_kw": 3287.20, "summer_kwh": 20.55, "other_kwh": 20.55},

    ("東北", "特別高圧", "特別高圧電力A 30kV"): {"basic_kw": 1996.50, "summer_kwh": 29.23, "other_kwh": 28.21},
    ("東北", "特別高圧", "特別高圧電力A 60kV"): {"basic_kw": 1974.50, "summer_kwh": 28.87, "other_kwh": 27.88},
    ("東北", "特別高圧", "特別高圧電⼒B 30kV"): {"basic_kw": 2172.50, "summer_kwh": 28.32, "other_kwh": 27.38},
    ("東北", "特別高圧", "特別高圧電⼒B 60kV"): {"basic_kw": 2106.50, "summer_kwh": 28.32, "other_kwh": 27.38},
    ("東北", "特別高圧", "特別高圧電⼒B 140kV"): {"basic_kw": 2040.50, "summer_kwh": 27.59, "other_kwh": 26.72},
    ("東北", "高圧", "業務用電力"): {"basic_kw": 2053.70, "summer_kwh": 31.74, "other_kwh": 30.54},
    ("東北", "高圧", "高圧電⼒"): {"basic_kw": 2372.70, "summer_kwh": 29.66, "other_kwh": 28.67},
    ("東北", "高圧", "高圧電⼒Ｓ"): {"basic_kw": 1712.70, "summer_kwh": 31.30, "other_kwh": 30.16},

    ("東京", "高圧", "ベーシックプラン"): {"basic_kw": 1890.00, "summer_kwh": 19.51, "other_kwh": 19.51},
    ("東京", "高圧", "業務用電力"): {"basic_kw": 1890.00, "summer_kwh": 20.32, "other_kwh": 19.16},
    ("東京", "高圧", "高圧電力A"): {"basic_kw": 1466.50, "summer_kwh": 20.15, "other_kwh": 19.02},
    ("東京", "高圧", "高圧電力"): {"basic_kw": 1989.00, "summer_kwh": 18.94, "other_kwh": 17.93},
    ("東京", "特別高圧", "ベーシックプラン"): {"basic_kw": 1770.00, "summer_kwh": 18.14, "other_kwh": 18.14},
    ("東京", "特別高圧", "特別高圧電力A(20kV)"): {"basic_kw": 1770.00, "summer_kwh": 18.85, "other_kwh": 17.84},
    ("東京", "特別高圧", "特別高圧電力A(60kV)"): {"basic_kw": 1715.00, "summer_kwh": 18.59, "other_kwh": 17.63},
    ("東京", "特別高圧", "特別高圧電力B(20kV)"): {"basic_kw": 1770.00, "summer_kwh": 18.29, "other_kwh": 17.34},
    ("東京", "特別高圧", "特別高圧電力B(60kV)"): {"basic_kw": 1715.00, "summer_kwh": 18.04, "other_kwh": 17.12},
    ("東京", "特別高圧", "特別高圧電力B(140kV)"): {"basic_kw": 1660.00, "summer_kwh": 17.80, "other_kwh": 16.90},

    ("中部", "高圧", "高圧業務用電力 FRプランA"): {"basic_kw": 1716.26, "summer_kwh": 20.74, "other_kwh": 19.65},
    ("中部", "高圧", "高圧業務用電力 FRプランB"): {"basic_kw": 1914.26, "summer_kwh": 19.62, "other_kwh": 18.63},
    ("中部", "高圧", "高圧業務用電力 FRプランC"): {"basic_kw": 2002.26, "summer_kwh": 19.41, "other_kwh": 18.44},
    ("中部", "高圧", "高圧電力(500kW未満)第2種プランL"): {"basic_kw": 1352.74, "summer_kwh": 21.68, "other_kwh": 20.48},
    ("中部", "高圧", "高圧電力(500kW未満)第2種プランH"): {"basic_kw": 1738.26, "summer_kwh": 19.75, "other_kwh": 18.75},
    ("中部", "高圧", "高圧電力(500kW以上)第2種プランA"): {"basic_kw": 1738.26, "summer_kwh": 19.75, "other_kwh": 18.75},
    ("中部", "高圧", "高圧電力(500kW以上)第2種プランB"): {"basic_kw": 1936.26, "summer_kwh": 18.86, "other_kwh": 17.92},
    ("中部", "特別高圧", "特別高圧業務用電力　第2種(20kV/30kV)プランA"): {"basic_kw": 1667.81, "summer_kwh": 19.13, "other_kwh": 18.15},
    ("中部", "特別高圧", "特別高圧業務用電力　第2種(20kV/30kV)プランB"): {"basic_kw": 1788.28, "summer_kwh": 18.44, "other_kwh": 17.53},
    ("中部", "特別高圧", "特別高圧業務用電力　第2種(20kV/30kV)プランC"): {"basic_kw": 1942.28, "summer_kwh": 18.00, "other_kwh": 17.13},
    ("中部", "特別高圧", "特別高圧業務用電力　第2種(70kV)プランA"): {"basic_kw": 1625.90, "summer_kwh": 18.97, "other_kwh": 18.01},
    ("中部", "特別高圧", "特別高圧業務用電力　第2種(70kV)プランB"): {"basic_kw": 1746.38, "summer_kwh": 18.28, "other_kwh": 17.39},
    ("中部", "特別高圧", "特別高圧業務用電力　第2種(70kV)プランC"): {"basic_kw": 1900.38, "summer_kwh": 17.85, "other_kwh": 16.98},
    ("中部", "特別高圧", "特別高圧電力　第2種(20kV/30kV)プランA"): {"basic_kw": 1679.33, "summer_kwh": 18.85, "other_kwh": 17.90},
    ("中部", "特別高圧", "特別高圧電力　第2種(20kV/30kV)プランB"): {"basic_kw": 1877.33, "summer_kwh": 17.90, "other_kwh": 17.03},
    ("中部", "特別高圧", "特別高圧電力　第2種(70kV)プランA"): {"basic_kw": 1637.43, "summer_kwh": 18.63, "other_kwh": 17.69},
    ("中部", "特別高圧", "特別高圧電力　第2種(70kV)プランB"): {"basic_kw": 1835.43, "summer_kwh": 17.67, "other_kwh": 16.83},
    ("中部", "特別高圧", "特別高圧電力　第2種(140kV)プランA"): {"basic_kw": 1595.52, "summer_kwh": 18.41, "other_kwh": 17.49},
    ("中部", "特別高圧", "特別高圧電力　第2種(140kV)プランB"): {"basic_kw": 1793.52, "summer_kwh": 17.33, "other_kwh": 16.51},

    ("北陸", "高圧", "業務用電力"): {"basic_kw": 2151.00, "summer_kwh": 27.25, "other_kwh": 27.25},
    ("北陸", "高圧", "高圧電力A"): {"basic_kw": 1876.00, "summer_kwh": 27.53, "other_kwh": 27.53},
    ("北陸", "高圧", "高圧電力B"): {"basic_kw": 2151.00, "summer_kwh": 26.34, "other_kwh": 26.34},
    ("北陸", "特別高圧", "業務用特別高圧電力"): {"basic_kw": 2090.50, "summer_kwh": 25.95, "other_kwh": 25.95},
    ("北陸", "特別高圧", "特別高圧電力"): {"basic_kw": 2090.50, "summer_kwh": 25.41, "other_kwh": 25.41},

    ("関西", "高圧", "高圧電力AS"): {"basic_kw": 1911.80, "summer_kwh": 18.07, "other_kwh": 17.00},
    ("関西", "高圧", "高圧電力BS"): {"basic_kw": 2043.80, "summer_kwh": 16.68, "other_kwh": 15.73},
    ("関西", "高圧", "高圧電力AL"): {"basic_kw": 1911.80, "summer_kwh": 18.07, "other_kwh": 17.00},
    ("関西", "高圧", "高圧電力BL"): {"basic_kw": 2043.80, "summer_kwh": 16.68, "other_kwh": 15.73},
    ("関西", "特別高圧", "特別高圧電力A(20kV/30kV)"): {"basic_kw": 1754.50, "summer_kwh": 16.55, "other_kwh": 15.58},
    ("関西", "特別高圧", "特別高圧電力A(70kV)"): {"basic_kw": 1710.50, "summer_kwh": 16.30, "other_kwh": 15.36},
    ("関西", "特別高圧", "特別高圧電力B(20kV/30kV)"): {"basic_kw": 1886.50, "summer_kwh": 15.66, "other_kwh": 14.79},
    ("関西", "特別高圧", "特別高圧電力B(70kV)"): {"basic_kw": 1842.50, "summer_kwh": 15.34, "other_kwh": 14.48},

    ("中国", "高圧", "業務用電力"): {"basic_kw": 1996.50, "summer_kwh": 31.32, "other_kwh": 29.88},
    ("中国", "特別高圧", "特別高圧電力A(20kV)"): {"basic_kw": 1842.50, "summer_kwh": 28.01, "other_kwh": 26.81},
    ("中国", "特別高圧", "特別高圧電力A(60kV)"): {"basic_kw": 1826.00, "summer_kwh": 27.90, "other_kwh": 26.72},
    ("中国", "高圧", "高圧電力A"): {"basic_kw": 1507.00, "summer_kwh": 31.89, "other_kwh": 30.40},
    ("中国", "高圧", "高圧電力B"): {"basic_kw": 1996.50, "summer_kwh": 29.73, "other_kwh": 28.43},
    ("中国", "特別高圧", "特別高圧電力B(20kV)"): {"basic_kw": 1842.50, "summer_kwh": 27.29, "other_kwh": 26.17},
    ("中国", "特別高圧", "特別高圧電力B(60kV)"): {"basic_kw": 1826.00, "summer_kwh": 27.17, "other_kwh": 26.06},
    ("中国", "特別高圧", "特別高圧電力B(100kV)"): {"basic_kw": 1793.00, "summer_kwh": 26.99, "other_kwh": 25.89},

    ("四国", "高圧", "業務用電力(500kW未満)"): {"basic_kw": 1665.08, "summer_kwh": 28.66, "other_kwh": 27.48},
    ("四国", "高圧", "業務用電力(500kW以上)"): {"basic_kw": 1665.08, "summer_kwh": 28.66, "other_kwh": 27.48},
    ("四国", "特別高圧", "特別高圧電力A(20kV)"): {"basic_kw": 1747.85, "summer_kwh": 25.95, "other_kwh": 24.95},
    ("四国", "特別高圧", "特別高圧電力A(60kV)"): {"basic_kw": 1715.37, "summer_kwh": 25.74, "other_kwh": 24.77},
    ("四国", "高圧", "高圧電力A"): {"basic_kw": 1412.61, "summer_kwh": 29.76, "other_kwh": 28.47},
    ("四国", "高圧", "高圧電力B"): {"basic_kw": 1935.37, "summer_kwh": 26.82, "other_kwh": 25.77},
    ("四国", "特別高圧", "特別高圧電力B(20kV)"): {"basic_kw": 1791.85, "summer_kwh": 25.28, "other_kwh": 24.35},
    ("四国", "特別高圧", "特別高圧電力B(60kV)"): {"basic_kw": 1759.37, "summer_kwh": 25.08, "other_kwh": 24.16},

    ("九州", "高圧", "業務用電力A(6kV)"): {"basic_kw": 2142.78, "summer_kwh": 15.85, "other_kwh": 14.92},
    ("九州", "特別高圧", "業務用電力A(20kV)"): {"basic_kw": 1983.55, "summer_kwh": 14.49, "other_kwh": 13.66},
    ("九州", "特別高圧", "業務用電力A(60kV)"): {"basic_kw": 1917.55, "summer_kwh": 14.38, "other_kwh": 13.56},
    ("九州", "高圧", "産業用電力A(6kV)"): {"basic_kw": 2142.78, "summer_kwh": 15.37, "other_kwh": 14.48},
    ("九州", "特別高圧", "産業用電力A(20kV)"): {"basic_kw": 1983.55, "summer_kwh": 14.10, "other_kwh": 13.29},
    ("九州", "特別高圧", "産業用電力A(60kV)"): {"basic_kw": 1917.55, "summer_kwh": 13.99, "other_kwh": 13.20},
    ("九州", "特別高圧", "産業用電力A(100kV)"): {"basic_kw": 1851.55, "summer_kwh": 13.89, "other_kwh": 13.10},
    ("九州", "特別高圧", "産業用電力A(200kV)"): {"basic_kw": 1785.55, "summer_kwh": 13.76, "other_kwh": 13.00},
    ("九州", "高圧", "業務用電力A-I"): {"basic_kw": 1416.78, "summer_kwh": 21.46, "other_kwh": 20.01},
    ("九州", "高圧", "産業用電力A-I"): {"basic_kw": 1471.78, "summer_kwh": 18.86, "other_kwh": 17.64},
}

# ==================================================
# 表示用ラベル
# ==================================================

def fuel_adjustment_label(area: str) -> str:
    if area in ["北陸", "中国"]:
        return "関西電源"
    return "ー"

# ==================================================
# 共通計算関数
# ==================================================

def total_kwh(monthly):
    return float(sum(monthly))

def days_between(start, end):
    return (end - start).days + 1

def load_factor(total, contract_kw, days):
    if contract_kw <= 0 or days <= 0:
        return 0.0
    return total / 24.0 / contract_kw / days

def split_summer_other(monthly):
    summer = 0.0
    other = 0.0
    for i, v in enumerate(monthly, start=1):
        if i in SUMMER_MONTHS:
            summer += float(v)
        else:
            other += float(v)
    return summer, other

def procurement_multiplier(loss_rate: float) -> float:
    if loss_rate >= 1:
        return 1.0
    return 1.0 / (1.0 - loss_rate)

def rounddown(x: float, digits: int = 2) -> float:
    p = 10 ** digits
    return math.floor(x * p) / p

def fmt_yen(x):
    if x is None:
        return "-"
    if isinstance(x, float) and math.isnan(x):
        return "-"
    return f"{int(round(x, 0)):,}"

# ==================================================
# UI（ユーザー提示コードを基準に、必要最小の修正のみ）
# ==================================================

st.set_page_config(page_title="電力切替シミュレーション", layout="wide")
st.title("電力切替シミュレーション")

st.markdown('<div class="section-title">① 前提条件</div>', unsafe_allow_html=True)
c1, c2, c3 = st.columns(3)
with c1:
    estimate_date = st.date_input("見積作成日", date.today())
with c2:
    calc_method = st.selectbox("計算方法", CALC_METHODS)
with c3:
    start_date = st.date_input("試算開始日", date(2024, 4, 1))
end_date = st.date_input("試算終了日", date(2025, 3, 31))

st.markdown('<div class="section-title">② 契約条件</div>', unsafe_allow_html=True)
c1, c2, c3 = st.columns(3)
with c1:
    area = st.selectbox("エリア", AREAS, index=AREAS.index(DEFAULT_AREA))
with c2:
    voltage = st.selectbox("電圧区分", VOLTAGES, index=VOLTAGES.index(DEFAULT_VOLTAGE))
with c3:
    contract_kw = st.number_input("契約電力（kW）", min_value=1.0, value=float(DEFAULT_CONTRACT_KW), step=10.0)

st.markdown('<div class="section-title">③ プラン条件</div>', unsafe_allow_html=True)
c1, c2, c3 = st.columns(3)
with c1:
    compare_target = st.selectbox("比較対象", COMPARE_TARGETS, index=COMPARE_TARGETS.index(DEFAULT_COMPARE))

# エリア×電圧区分に該当するプランのみ表示（ここがエラー防止の要）
available_plans = sorted({
    k[2]
    for k in STANDARD_MENU_TARIFF.keys()
    if k[0] == area and k[1] == voltage
})
if not available_plans:
    st.error(f"標準メニュー単価が未定義です：{area} × {voltage}")
    st.stop()

with c2:
    plan = st.selectbox("契約プラン名", available_plans)

with c3:
    green_plan = st.selectbox("GREENプラン", GREEN_PLANS, index=GREEN_PLANS.index(DEFAULT_GREEN))

c4, c5, c6 = st.columns(3)
with c4:
    capacity_year = st.selectbox("容量拠出金年度", ["24年度", "25年度"], index=1)
with c5:
    management_fee = st.selectbox("管理費用（円/kWh）", MANAGEMENT_FEES, index=0)
with c6:
    hybrid_ratio = st.slider("目標ベース使用率", 0.0, 1.0, float(DEFAULT_HYBRID_RATIO), 0.01)

market_price = st.number_input("市場価格（円/kWh）", min_value=0.0, value=float(DEFAULT_MARKET_PRICE), step=0.1)

st.markdown('<div class="section-title">④ 月別使用量入力</div>', unsafe_allow_html=True)
monthly_kwh = [st.number_input(f"{i}月（kWh）", value=1000.0, step=10.0) for i in range(1, 13)]

st.markdown('<div class="section-title">④ 月別使用量入力</div>', unsafe_allow_html=True)
st.table(pd.DataFrame({
    "項目": [
        "見積作成日", "計算方法", "試算期間", "エリア", "電圧区分", "比較対象",
        "契約プラン名", "契約電力", "GREENプラン", "容量拠出金年度",
        "管理費用", "目標ベース使用率", "市場価格"
    ],
    "内容": [
        estimate_date, calc_method, f"{start_date} ～ {end_date}", area, voltage,
        compare_target, plan, f"{int(contract_kw)} kW", green_plan, capacity_year,
        f"{management_fee:.2f}", f"{hybrid_ratio:.0%}", f"{market_price:.2f}"
    ]
}))

st.markdown('<div class="section-title">⑥ 計算結果（計算シート再現）</div>', unsafe_allow_html=True)

if st.button("計算を実行（計算シート）"):
    # 託送取得（未定義はエラーで止める）
    tak = TAKUSO.get((area, voltage))
    if tak is None:
        st.error(f"託送単価テーブルに該当がありません：{area} × {voltage}")
        st.stop()

    tak_basic_unit = float(tak["basic_kw"])
    tak_var_unit = float(tak["var_kwh"])
    loss_rate = float(tak["loss"])
    loss_mult = procurement_multiplier(loss_rate)

    # 標準メニュー単価取得（UIで候補を絞っているが念のためガード）
    key = (area, voltage, plan)
    if key not in STANDARD_MENU_TARIFF:
        st.error(f"標準メニュー単価が未定義です：{area} × {voltage} × {plan}")
        st.stop()
    t = STANDARD_MENU_TARIFF[key]
    plan_basic_unit = float(t["basic_kw"])
    plan_summer_unit = float(t["summer_kwh"])
    plan_other_unit = float(t["other_kwh"])

    # 参照単価
    fixed_unit = float(FIXED_POWER_PRICE[area])
    fuel_label = fuel_adjustment_label(area)
    non_fossil_unit = float(NON_FOSSIL_PRICE[green_plan])
    cap_unit = float(CAPACITY_PRICE[capacity_year])

    # 基本集計
    total = total_kwh(monthly_kwh)
    days = days_between(start_date, end_date)
    lf = load_factor(total, contract_kw, days)
    summer_kwh, other_kwh = split_summer_other(monthly_kwh)

    # 比較対象（標準メニュー年額）
    compare_amount = None
    if compare_target == "標準メニュー":
        basic_amount = plan_basic_unit * contract_kw * 12.0
        energy_amount = summer_kwh * plan_summer_unit + other_kwh * plan_other_unit
        compare_amount = basic_amount + energy_amount

    # 年額：託送（需要kWh）
    tak_basic_amount = tak_basic_unit * contract_kw * 12.0
    tak_var_amount = tak_var_unit * total
    tak_total_amount = tak_basic_amount + tak_var_amount

    # 年額：需給管理（調達kWh）
    procure_kwh_total = total * loss_mult
    supply_mgmt_amount = procure_kwh_total * SUPPLY_MGMT_FEE

    # 年額：管理費・非化石・容量（需要kWh）
    mgmt_amount = total * management_fee
    non_fossil_amount = total * non_fossil_unit
    capacity_amount = total * cap_unit

    common_add = tak_total_amount + supply_mgmt_amount + mgmt_amount + non_fossil_amount + capacity_amount

    # ハイブリッド・市場連動（年額）
    hybrid_power_cost = total * (hybrid_ratio * fixed_unit + (1.0 - hybrid_ratio) * market_price)
    market_power_cost = total * market_price

    upw_hybrid = hybrid_power_cost + common_add
    upw_market = market_power_cost + common_add

    rows = []
    if compare_amount is not None:
        rows.append({
            "プラン": f"{compare_target}（{plan}）",
            "年間電気料金（円）": compare_amount,
            "使用単価（主要）": f"基本{plan_basic_unit:.2f}/kW, 夏{plan_summer_unit:.2f}, 他{plan_other_unit:.2f}"
        })
    else:
        rows.append({
            "プラン": f"{compare_target}（{plan}）",
            "年間電気料金（円）": None,
            "使用単価（主要）": "標準メニュー年額は比較対象が標準メニューのときのみ算出"
        })

    rows.extend([
        {"プラン": "ハイブリッドプラン", "年間電気料金（円）": upw_hybrid,
         "使用単価（主要）": f"固定{fixed_unit:.2f}×{hybrid_ratio:.0%} + 市場{market_price:.2f}×{(1-hybrid_ratio):.0%}"},
        {"プラン": "市場連動プラン", "年間電気料金（円）": upw_market,
         "使用単価（主要）": f"市場{market_price:.2f}"},
    ])

    result_df = pd.DataFrame(rows)
    result_disp = result_df.copy()
    result_disp["年間電気料金（円）"] = result_disp["年間電気料金（円）"].apply(fmt_yen)
    st.table(result_disp)

    st.subheader("参照単価・条件")
    ref_rows = [
        ["固定電源単価", f"{fixed_unit:.2f} 円/kWh"],
        ["適用燃調", fuel_label],
        ["託送基本料金", f"{tak_basic_unit:.2f} 円/kW"],
        ["託送従量料金", f"{tak_var_unit:.2f} 円/kWh"],
        ["損失率", f"{loss_rate:.4f}"],
        ["損失率増分", f"{loss_mult:.6f}"],
        ["需給管理手数料", f"{SUPPLY_MGMT_FEE:.2f} 円/kWh（調達kWhに適用）"],
        ["管理費用", f"{management_fee:.2f} 円/kWh"],
        ["非化石価格", f"{non_fossil_unit:.2f} 円/kWh"],
        ["容量拠出金相当額", f"{cap_unit:.2f} 円/kWh（{capacity_year}）"],
        ["標準メニュー基本料金単価", f"{plan_basic_unit:.2f} 円/kW"],
        ["標準メニュー従量_夏季", f"{plan_summer_unit:.2f} 円/kWh"],
        ["標準メニュー従量_その他季", f"{plan_other_unit:.2f} 円/kWh"],
        ["市場価格下限", f"{MARKET_FLOOR:.2f} 円/kWh"],
        ["下限時市場調整単価夏季", f"{FLOOR_ADJ_SUMMER:.2f} 円/kWh"],
        ["下限時市場調整単価他季", f"{FLOOR_ADJ_OTHER:.2f} 円/kWh"],
    ]
    st.table(pd.DataFrame(ref_rows, columns=["項目", "値"]))

    st.subheader("ハイブリッドプラン（月別内訳：12ヶ月×行）")

    # 画像の列名に合わせる（後段に、電気料金合計と1kWh単価も付ける）
    # 重要：基本料金は「標準メニュー基本」ではなく「託送基本」を用いる（提示スプレッドシートの式に合わせる）
    monthly_rows = []
    for m, use_kwh in enumerate(monthly_kwh, start=1):
        use_kwh = float(use_kwh)

        procure_kwh_m = use_kwh * loss_mult

        fixed_kwh_m = rounddown(procure_kwh_m * hybrid_ratio, 2)
        market_kwh_m = rounddown(procure_kwh_m - fixed_kwh_m, 2)

        # 基本料金（スプレッドシート再現）
        # =ROUNDDOWN(if(A12="-","-",$B$3*$E$3*if(B12=0,0.5,0.85)),2)
        # ここで $E$3 は「託送基本料金（円/kW）」の前提
        basic_fee_m = rounddown(
            contract_kw * tak_basic_unit * (0.5 if use_kwh == 0 else 0.85),
            2
        )

        market_procurement_m = rounddown(market_kwh_m * market_price, 0)
        fixed_procurement_m = rounddown(fixed_kwh_m * fixed_unit, 0)
        fuel_adjust_m = 0.0

        takuso_var_fee_m = rounddown(use_kwh * tak_var_unit, 0)
        supply_mgmt_fee_m = rounddown(procure_kwh_m * SUPPLY_MGMT_FEE, 0)
        our_mgmt_fee_m = rounddown(use_kwh * management_fee, 0)
        non_fossil_fee_m = rounddown(use_kwh * non_fossil_unit, 0)
        capacity_fee_m = rounddown(use_kwh * cap_unit, 0)

        # 電力量料金（スプレッドシート再現）
        # =if(A12="-","-",sum(G12:L12))
        energy_fee_m = rounddown(
            market_procurement_m
            + fixed_procurement_m
            + fuel_adjust_m
            + takuso_var_fee_m
            + supply_mgmt_fee_m
            + our_mgmt_fee_m
            + non_fossil_fee_m
            + capacity_fee_m,
            0
        )

        # 電気料金合計（表示側は「基本＋電力量」で再現）
        total_fee_m = rounddown(basic_fee_m + energy_fee_m, 0)

        # 1kWhあたり単価
        unit_price_m = "-" if use_kwh <= 0 else rounddown(total_fee_m / use_kwh, 3)

        # 年月表記は開始日からの月並びに合わせる（表示のみ）
        ym_year = start_date.year
        ym_month = start_date.month + (m - 1)
        ym_year += (ym_month - 1) // 12
        ym_month = ((ym_month - 1) % 12) + 1
        ym_label = f"{ym_year}年{ym_month}月"

        monthly_rows.append({
            "年月": ym_label,
            "使用電力量（kWh）": rounddown(use_kwh, 0),
            "市場電源": market_kwh_m,
            "固定電源": fixed_kwh_m,
            "基本料金（円）": basic_fee_m,
            "電力量料金（円）": energy_fee_m,
            "市場電源調達費": market_procurement_m,
            "固定電源調達費": fixed_procurement_m,
            "固定電源調達燃料調整費": rounddown(fuel_adjust_m, 0),
            "託送従量料金": takuso_var_fee_m,
            "需給管理手数料": supply_mgmt_fee_m,
            "当社管理費": our_mgmt_fee_m,
            "非化石証書費": non_fossil_fee_m,
            "容量拠出金相当額": capacity_fee_m,
            "電気料金合計": total_fee_m,
            "1kWhあたり単価": unit_price_m,
        })

    df_monthly = pd.DataFrame(monthly_rows)
    st.dataframe(df_monthly, use_container_width=True)

    st.subheader("参考指標")
    st.write(f"合計使用電力量：{total:,.0f} kWh")
    st.write(f"負荷率：{lf:.6f}")
    st.write(f"夏季kWh（7-9月）：{summer_kwh:,.0f} kWh")
    st.write(f"他季kWh：{other_kwh:,.0f} kWh")
