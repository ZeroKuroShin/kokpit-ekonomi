import json
from datetime import datetime
import yfinance as yf
import requests

# ==========================================
# 1. KONFIGURASI & THRESHOLD LOGIKA KOKPIT
# ==========================================
BPS_API_KEY = "MASUKKAN_API_KEY_BPS_KAMU" # Daftar gratis di webapi.bps.go.id

def get_market_data():
    """Tarik data real-time/harian IHSG dan USD/IDR (3 bulan terakhir)"""
    ihsg = yf.Ticker("^JKSE").history(period="3mo")
    usdidr = yf.Ticker("IDR=X").history(period="3mo")
    
    # Hitung perubahan 1 bulan & 3 bulan
    curr_ihsg = ihsg['Close'].iloc[-1]
    prev_1m_ihsg = ihsg['Close'].iloc[-22] # ~22 hari bursa
    ihsg_chg_1m = ((curr_ihsg - prev_1m_ihsg) / prev_1m_ihsg) * 100

    curr_idr = usdidr['Close'].iloc[-1]
    prev_1m_idr = usdidr['Close'].iloc[-22]
    idr_chg_1m = ((curr_idr - prev_1m_idr) / prev_1m_idr) * 100

    # Logika Lampu Indikator #4 (Rupiah & Pasar Saham)
    if idr_chg_1m > 2.5 or ihsg_chg_1m < -4.0:
        light = "RED"
        status_text = "Tertekan Tajam"
    elif idr_chg_1m > 1.0 or ihsg_chg_1m < -1.5:
        light = "YELLOW"
        status_text = "Waspada Volatilitas"
    else:
        light = "GREEN"
        status_text = "Stabil & Kondusif"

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

def evaluate_macro_manual_or_api():
    """
    Data Makro Kuartalan/Bulanan (PDB, Inflasi, BI Rate, Foreign Flow, Emiten).
    Catatan: Nilai di bawah ini bisa dihubungkan ke API BPS / scraping tabel BI & IDX,
    atau di-override lewat JSON input saat rilis resmi keluar.
    """
    # Contoh struktur data terbaru yang ditarik dari parser BPS/BI/IDX
    pdb_3q = [5.11, 5.05, 5.04] # 3 kuartal beruntun
    inflasi_yoy = 2.65
    bi_rate_3m = [6.00, 6.00, 5.75] # 3 bulan terakhir
    foreign_net_4w_triliun = -4.2 # Akumulasi 4 minggu terakhir (Triliun Rp)

    # Logika #1: Pertumbuhan Ekonomi (Lihat arah 3 kuartal)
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
        "source": "BPS (Berita Resmi Statistik)",
        "release_date": "Kuartalan (Update Otomatis)",
        "note": "Evaluasi arah 3 kuartal terakhir, bukan angka tunggal."
    }

    # Logika #2: Inflasi (Target BI: 1.5% - 3.5%)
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
        "source": "BPS & Bank Indonesia",
        "release_date": "Bulanan (Tgl 1-2)",
        "note": "Mengukur daya beli masyarakat dan tekanan harga barang."
    }

    # Logika #3: Siklus BI-Rate (Lihat tren 3 bulan)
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
        "source": "RDG Bank Indonesia",
        "release_date": "Bulanan (Minggu ke-3)",
        "note": "Menentukan biaya pinjaman dan likuiditas pasar."
    }

    # Logika #5: Arus Dana Asing (Konsistensi 4 Minggu)
    if foreign_net_4w_triliun > 1.5:
        ff_light, ff_dir = "GREEN", "Inflow Konsisten (Akumulasi)"
    elif -1.5 <= foreign_net_4w_triliun <= 1.5:
        ff_light, ff_dir = "YELLOW", "Netral / Campuran"
    else:
        ff_light, ff_dir = "RED", "Outflow Konsisten (Distribusi)"

    ind_5 = {
        "id": 5,
        "title": "Arus Dana Asing (4 Minggu)",
        "value": f"Rp {foreign_net_4w_triliun:+.2f} Triliun",
        "direction": ff_dir,
        "light": ff_light,
        "source": "IDX Summary (BEI)",
        "release_date": "Akumulasi Mingguan/Bulanan",
        "note": "Keluar konsisten saat berita bagus adalah sinyal anomali/risk-off."
    }

    return ind_1, ind_2, ind_3, ind_5

def get_stock_fundamental(ticker="BBCA.JK"):
    """Logika #6: Cek kesehatan fundamental emiten pegangan via Yahoo Finance"""
    stock = yf.Ticker(ticker)
    info = stock.info
    
    rev_growth = (info.get("revenueGrowth", 0) or 0) * 100
    profit_margin = (info.get("profitMargins", 0) or 0) * 100
    pe_ratio = info.get("trailingPE", 0) or 0
    fcf = info.get("freeCashflow", 0) or 0

    if rev_growth > 5 and fcf > 0 and profit_margin > 10:
        light = "GREEN"
        status = "Fundamental Sehat & Kas Kuat"
    elif rev_growth > 0 and fcf >= 0:
        light = "YELLOW"
        status = "Tumbuh Moderat / Margin Terjaga"
    else:
        light = "RED"
        status = "Kinerja Melambat / Kas Tertekan"

    return {
        "id": 6,
        "title": f"Fundamental Saham ({ticker.replace('.JK', '')})",
        "value": f"Rev {rev_growth:+.1f}% | Margin {profit_margin:.1f}%",
        "direction": f"{status} (PER {pe_ratio:.1f}x)",
        "light": light,
        "source": "Laporan Keuangan Kuartalan (IDX/YF)",
        "release_date": "Kuartalan (3 Bulan)",
        "note": f"Free Cash Flow: Rp {fcf/1e12:,.2f} T. Pastikan laba didukung arus kas."
    }

def generate_cockpit_conclusion(indicators):
    """Mesin Kesimpulan Otomatis: Menggabungkan 6 lampu menjadi diagnosa mobil"""
    lights = {item["id"]: item["light"] for item in indicators}
    red_count = list(lights.values()).count("RED")
    yellow_count = list(lights.values()).count("YELLOW")

    # Skenario persis seperti analogi mobil kamu: Ekonomi bagus, tapi eksternal/asing merah
    if lights[1] in ["GREEN", "YELLOW"] and lights[2] == "GREEN" and (lights[4] == "RED" or lights[5] == "RED"):
        return {
            "status": "DANGER_EXTERNAL",
            "score": 55, # Posisi jarum speedometer (0-100)
            "headline": "Kecepatan Bagus, Tapi Lampu Bensin & Suhu Eksternal Merah!",
            "summary": (
                "Mesin ekonomi domestik (PDB & Inflasi) masih melaju stabil. NAMUN, tekanan pada Rupiah "
                "dan keluarnya dana asing secara konsisten menunjukkan adanya sinyal waspada dari investor global. "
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
    ind1, ind2, ind3, ind5 = evaluate_macro_manual_or_api()
    ind4 = get_market_data()
    ind6 = get_stock_fundamental("BBCA.JK") # Bisa diganti dinamis oleh user di web

    all_indicators = sorted([ind1, ind2, ind3, ind4, ind5, ind6], key=lambda x: x["id"])
    verdict = generate_cockpit_conclusion(all_indicators)

    output = {
        "last_updated": datetime.now().strftime("%Y-%m-%d %H:%M WIB"),
        "overall_verdict": verdict,
        "indicators": all_indicators
    }

    with open("macro_status.json", "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    
    print("✅ Data kokpit berhasil diperbarui ke macro_status.json!")

if __name__ == "__main__":
    main()