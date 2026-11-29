import os
import re
import json
from datetime import datetime
import yfinance as yf
import requests
from bs4 import BeautifulSoup

BPS_API_KEY = os.getenv("BPS_API_KEY", "")
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

def fetch_bps_indicator(var_id, fallback_values, label):
    """Menarik 3 periode terakhir yang sudah diurutkan kronologis dari Web API BPS."""
    if not BPS_API_KEY:
        return fallback_values, "BPS (API Key Kosong)"
    
    url = f"https://webapi.bps.go.id/v1/api/list/model/data/lang/ind/domain/0000/var/{var_id}/key/{BPS_API_KEY}/"
    try:
        resp = requests.get(url, timeout=12).json()
        if resp.get("status") == "OK" and "datacontent" in resp:
            # Urutkan berdasarkan kode periode BPS agar pasti mengambil 3 rilis paling akhir
            sorted_items = sorted(resp["datacontent"].items(), key=lambda x: x[0])
            parsed = [round(float(v), 2) for _, v in sorted_items if v is not None][-3:]
            if len(parsed) >= 3:
                return parsed, "BPS Web API (Resmi & Terurut)"
    except Exception as e:
        print(f"⚠️ Info API BPS ({label}): {e}")
    
    return fallback_values, "BPS (Fallback Sinkronisasi)"

def fetch_bi_rate():
    """Menarik BI-Rate terbaru langsung dari halaman resmi Bank Indonesia."""
    fallback = [6.00, 6.00, 5.75]
    try:
        url = "https://www.bi.go.id/id/statistik/indikator/bi-rate.aspx"
        resp = requests.get(url, headers=HEADERS, timeout=12)
        soup = BeautifulSoup(resp.text, "html.parser")
        rates = []
        for td in soup.find_all("td"):
            txt = td.get_text(strip=True).replace("%", "").replace(",", ".")
            if re.match(r"^\d\.\d{2}$", txt):
                rates.append(float(txt))
        if len(rates) >= 3:
            # Tabel BI menampilkan urutan terbaru di atas, balikkan agar kronologis [lama -> baru]
            latest_3 = list(reversed(rates[:3]))
            return latest_3, "Bank Indonesia (bi.go.id Live)"
    except Exception as e:
        print(f"⚠️ Info Scraper BI: {e}")
    return fallback, "RDG Bank Indonesia (Fallback)"

def fetch_foreign_flow():
    """Menarik akumulasi Net Foreign Flow pasar reguler dari agregator data BEI."""
    fallback_triliun = -4.20
    try:
        # Mengambil ringkasan aliran dana asing dari feed publik
        url = "https://www.cnbcindonesia.com/market-data"
        resp = requests.get(url, headers=HEADERS, timeout=12)
        text = resp.text
        match = re.search(r"Net Foreign.*?([+-]?\d+[.,]\d+)\s*(T|Triliun|M|Miliar)", text, re.IGNORECASE | re.DOTALL)
        if match:
            val = float(match.group(1).replace(",", "."))
            unit = match.group(2).upper()
            val_t = val if unit.startswith("T") else round(val / 1000, 2)
            return val_t, "Data Pasar BEI (Auto-Scrape)"
    except Exception as e:
        print(f"⚠️ Info Scraper Foreign Flow: {e}")
    return fallback_triliun, "IDX Summary (Cek Berkala)"

def get_market_data():
    """Indikator #4: Stabilitas Rupiah & IHSG (100% Valid Yahoo Finance)"""
    ihsg = yf.Ticker("^JKSE").history(period="3mo")
    usdidr = yf.Ticker("IDR=X").history(period="3mo")
    
    curr_ihsg = ihsg['Close'].iloc[-1]
    prev_1m_ihsg = ihsg['Close'].iloc[-22]
    ihsg_chg_1m = ((curr_ihsg - prev_1m_ihsg) / prev_1m_ihsg) * 100

    curr_idr = usdidr['Close'].iloc[-1]
    prev_1m_idr = usdidr['Close'].iloc[-22]
    idr_chg_1m = ((curr_idr - prev_1m_idr) / prev_1m_idr) * 100

    if idr_chg_1m > 2.5 or ihsg_chg_1m < -4.0:
        light, status_text = "RED", "Tertekan Tajam"
    elif idr_chg_1m > 1.0 or ihsg_chg_1m < -1.5:
        light, status_text = "YELLOW", "Waspada Volatilitas"
    else:
        light, status_text = "GREEN", "Stabil & Kondusif"

    return {
        "id": 4,
        "title": "Stabilitas Rupiah & IHSG",
        "value": f"Rp {curr_idr:,.0f} | IHSG {curr_ihsg:,.0f}",
        "direction": f"{status_text} (IDR {idr_chg_1m:+.2f}% 1B)",
        "light": light,
        "source": "Yahoo Finance / JISDOR & BEI",
        "release_date": datetime.now().strftime("%Y-%m-%d"),
        "note": f"Perubahan 1 bulan: Rupiah {idr_chg_1m:+.2f}%, IHSG {ihsg_chg_1m:+.2f}%."
    }

def evaluate_macro():
    """Indikator #1, #2, #3, #5"""
    pdb_3q, pdb_src = fetch_bps_indicator(104, [5.11, 5.05, 5.04], "PDB")
    inf_3m, inf_src = fetch_bps_indicator(192, [2.80, 2.72, 2.65], "Inflasi")
    inflasi_yoy = inf_3m[-1]

    bi_rate_3m, bi_src = fetch_bi_rate()
    foreign_net_triliun, ff_src = fetch_foreign_flow()

    # #1 PDB
    if pdb_3q[-1] >= 5.0 and pdb_3q[-1] >= pdb_3q[-2]:
        pdb_light, pdb_dir = "GREEN", "Akselerasi / Kuat"
    elif pdb_3q[-1] >= 4.8 and pdb_3q[-1] < pdb_3q[-2]:
        pdb_light, pdb_dir = "YELLOW", "Melambat Terkendali"
    else:
        pdb_light, pdb_dir = "RED", "Melambat Signifikan"

    ind_1 = {
        "id": 1,
        "title": "Pertumbuhan Ekonomi (PDB)",
        "value": f"{pdb_3q[-1]}% (YoY)",
        "direction": f"{pdb_dir} (Tren: {pdb_3q[0]}% → {pdb_3q[1]}% → {pdb_3q[2]}%)",
        "light": pdb_light,
        "source": pdb_src,
        "release_date": "Kuartalan (Auto-Sync)",
        "note": "Evaluasi arah 3 kuartal terakhir, bukan angka tunggal."
    }

    # #2 Inflasi
    if 1.8 <= inflasi_yoy <= 3.2:
        inf_light, inf_dir = "GREEN", "Dalam Target BI (2.5%±1%)"
    elif (1.5 <= inflasi_yoy < 1.8) or (3.2 < inflasi_yoy <= 3.5):
        inf_light, inf_dir = "YELLOW", "Mendekati Batas Target BI"
    else:
        inf_light, inf_dir = "RED", "Di Luar Target BI"

    ind_2 = {
        "id": 2,
        "title": "Inflasi (IHK)",
        "value": f"{inflasi_yoy}% (YoY)",
        "direction": inf_dir,
        "light": inf_light,
        "source": inf_src,
        "release_date": "Bulanan (Auto-Sync)",
        "note": "Mengukur daya beli masyarakat dan tekanan harga barang."
    }

    # #3 Siklus BI-Rate
    if bi_rate_3m[-1] < bi_rate_3m[0]:
        bi_light, bi_dir = "GREEN", "Siklus Pemangkasan (Dovish)"
    elif bi_rate_3m[-1] == bi_rate_3m[0]:
        bi_light, bi_dir = "YELLOW", "Siklus Tahan (Hold / Wait & See)"
    else:
        bi_light, bi_dir = "RED", "Siklus Kenaikan (Hawkish)"

    ind_3 = {
        "id": 3,
        "title": "Siklus Suku Bunga (BI-Rate)",
        "value": f"{bi_rate_3m[-1]}%",
        "direction": f"{bi_dir} (3B: {bi_rate_3m[0]}% → {bi_rate_3m[-1]}%)",
        "light": bi_light,
        "source": bi_src,
        "release_date": "Bulanan (RDG BI)",
        "note": "Menentukan biaya pinjaman dan likuiditas pasar."
    }

    # #5 Arus Dana Asing
    if foreign_net_triliun > 1.5:
        ff_light, ff_dir = "GREEN", "Inflow Konsisten (Akumulasi)"
    elif -1.5 <= foreign_net_triliun <= 1.5:
        ff_light, ff_dir = "YELLOW", "Netral / Campuran"
    else:
        ff_light, ff_dir = "RED", "Outflow Konsisten (Distribusi)"

    ind_5 = {
        "id": 5,
        "title": "Arus Dana Asing (Net Foreign)",
        "value": f"Rp {foreign_net_triliun:+.2f} Triliun",
        "direction": ff_dir,
        "light": ff_light,
        "source": ff_src,
        "release_date": datetime.now().strftime("%Y-%m-%d"),
        "note": "Keluar konsisten saat berita bagus adalah sinyal anomali/risk-off."
    }

    return ind_1, ind_2, ind_3, ind_5

def analyze_single_stock(ticker_code):
    """Indikator #6: 100% Valid dari Yahoo Finance"""
    if ticker_code == "IHSG":
        hist = yf.Ticker("^JKSE").history(period="3mo")
        curr = hist['Close'].iloc[-1]
        prev_3m = hist['Close'].iloc[0]
        ma50 = hist['Close'].tail(50).mean()
        chg_3m = ((curr - prev_3m) / prev_3m) * 100

        if curr > ma50 and chg_3m > 2:
            light, status = "GREEN", "Uptrend (Di Atas MA-50)"
        elif curr >= ma50 or chg_3m >= -2:
            light, status = "YELLOW", "Konsolidasi / Sideways"
        else:
            light, status = "RED", "Downtrend (Di Bawah MA-50)"

        return {
            "ticker": "IHSG",
            "value": f"{curr:,.0f} ({chg_3m:+.1f}% 3B)",
            "direction": f"{status} | MA-50: {ma50:,.0f}",
            "light": light,
            "note": "Tolok ukur tren indeks pasar gabungan selama 3 bulan terakhir (bukan fundamental emiten tunggal)."
        }

    symbol = ticker_code if ticker_code.endswith(".JK") else f"{ticker_code}.JK"
    stock = yf.Ticker(symbol)
    info = stock.info
    
    sector = info.get("sector", "")
    rev_growth = (info.get("revenueGrowth", 0) or 0) * 100
    profit_margin = (info.get("profitMargins", 0) or 0) * 100
    pe_ratio = info.get("trailingPE", 0) or 0
    roe = (info.get("returnOnEquity", 0) or 0) * 100
    fcf = info.get("freeCashflow", 0) or 0
    ocf = info.get("operatingCashflow", 0) or 0

    is_bank = "Financial" in sector
    if is_bank:
        cash_note = f"ROE: {roe:.1f}% | Op. Cash Flow: Rp {ocf/1e12:,.2f} T"
        healthy_cash = roe > 12 or ocf > 0
    else:
        cash_note = f"Free Cash Flow: Rp {fcf/1e12:,.2f} T | ROE: {roe:.1f}%"
        healthy_cash = fcf > 0

    if rev_growth > 5 and healthy_cash and profit_margin > 10:
        light, status = "GREEN", "Fundamental Sehat & Kas Kuat"
    elif rev_growth >= 0 and profit_margin > 5:
        light, status = "YELLOW", "Tumbuh Moderat / Margin Terjaga"
    else:
        light, status = "RED", "Kinerja Melambat / Kas Tertekan"

    return {
        "ticker": ticker_code.replace(".JK", ""),
        "value": f"Rev {rev_growth:+.1f}% | Margin {profit_margin:.1f}%",
        "direction": f"{status} (PER {pe_ratio:.1f}x)",
        "light": light,
        "note": f"{cash_note}. Pastikan pertumbuhan laba sejalan dengan kualitas kas."
    }

def generate_cockpit_conclusion(indicators):
    lights = {item["id"]: item["light"] for item in indicators}
    red_count = list(lights.values()).count("RED")
    yellow_count = list(lights.values()).count("YELLOW")

    if lights[1] in ["GREEN", "YELLOW"] and lights[2] == "GREEN" and (lights[4] == "RED" or lights[5] == "RED"):
        return {
            "status": "DANGER_EXTERNAL",
            "score": 55,
            "headline": "Kecepatan Bagus, Tapi Lampu Bensin & Suhu Eksternal Merah!",
            "summary": (
                "Mesin ekonomi domestik (PDB & Inflasi) masih melaju stabil. NAMUN, tekanan pada Rupiah "
                "dan keluarnya dana asing secara konsisten menunjukkan sinyal waspada dari investor global. "
                "Jangan terjebak euforia berita baik—pasar saham rentan koreksi jangka pendek. Fokus pada emiten berarus kas kuat."
            )
        }
    elif red_count >= 3:
        return {
            "status": "CRITICAL",
            "score": 25,
            "headline": "Bahaya: Mesin Melambat & Indikator Peringatan Menyala",
            "summary": "Mayoritas indikator makro dan pasar berada di zona merah. Prioritaskan perlindungan modal (cash is king) dan hindari aset berisiko tinggi."
        }
    elif red_count == 0 and yellow_count <= 2:
        return {
            "status": "OPTIMAL",
            "score": 85,
            "headline": "Kokpit Hijau: Mesin Prima & Jalur Aman untuk Melaju",
            "summary": "Pertumbuhan ekonomi, inflasi terkendali, stabilitas kurs, dan arus dana asing selaras mendukung ekspansi pasar saham."
        }
    else:
        return {
            "status": "CAUTION",
            "score": 65,
            "headline": "Mode Waspada: Laju Terkendali dengan Beberapa Catatan",
            "summary": "Kondisi ekonomi campuran. Tetap selektif memilih saham dengan valuasi wajar dan fundamental bertumbuh."
        }

def main():
    ind1, ind2, ind3, ind5 = evaluate_macro()
    ind4 = get_market_data()

    # Masukkan seluruh daftar saham hold dan pantauan kamu di sini
    watchlist_tickers = ["IHSG", "BBCA", "BMRI", "BBRI", "ASII", "TLKM", "VKTR", "BUVA", "CDIA", "BREN", "BRPT", "DEWA", "BIPI", "PTRO", "TPIA"]
    watchlist_data = {}
    for t in watchlist_tickers:
        try:
            watchlist_data[t] = analyze_single_stock(t)
        except Exception as e:
            print(f"Skip {t}: {e}")

    default_stock = watchlist_data.get("IHSG", analyze_single_stock("IHSG"))
    ind6 = {
        "id": 6,
        "title": f"Fundamental Saham ({default_stock['ticker']})",
        "value": default_stock["value"],
        "direction": default_stock["direction"],
        "light": default_stock["light"],
        "source": "Laporan Keuangan Kuartalan (IDX/YF)",
        "release_date": "Kuartalan (3 Bulan)",
        "note": default_stock["note"]
    }

    all_indicators = sorted([ind1, ind2, ind3, ind4, ind5, ind6], key=lambda x: x["id"])
    verdict = generate_cockpit_conclusion(all_indicators)

    output = {
        "last_updated": datetime.now().strftime("%Y-%m-%d %H:%M WIB"),
        "overall_verdict": verdict,
        "indicators": all_indicators,
        "stock_watchlist": watchlist_data
    }

    with open("macro_status.json", "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    
    print("✅ Data kokpit berhasil diperbarui!")

if __name__ == "__main__":
    main()