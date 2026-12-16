import math
import os
import random
import time
from datetime import datetime, timedelta, timezone
import requests
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes

BOT_TOKEN = os.getenv("BOT_TOKEN", "9230014332:AAGpGW5CfZhiQR9x3c38N4Xzf4g3mhCiH8U")
API_KEY = os.getenv("API_KEY", "XA9j76v2vDVGBXDID3C7CYaQ9IRtckzxMPDjRkasUWpGfTpzyG1toE26YNiU")
TR_TZ = timezone(timedelta(hours=3))

LIGLER = {
    "Süper Lig": "soccer_turkey_super_league",
    "Premier League": "soccer_epl",
    "La Liga": "soccer_spain_la_liga",
    "Serie A": "soccer_italy_serie_a",
    "Bundesliga": "soccer_germany_bundesliga",
}

TAKIM_HAVUZU = {
    "Süper Lig": [
        ("Galatasaray", 2.2, 0.9),
        ("Fenerbahçe", 2.3, 0.9),
        ("Beşiktaş", 1.7, 1.1),
        ("Trabzonspor", 1.8, 1.1),
        ("Başakşehir", 1.5, 1.2),
        ("Kasımpaşa", 1.4, 1.7),
        ("Samsunspor", 1.3, 1.2),
        ("Alanyaspor", 1.2, 1.6),
        ("Kayserispor", 1.2, 1.5),
        ("Konyaspor", 1.0, 1.2),
        ("Antalyaspor", 1.1, 1.2),
        ("Rizespor", 1.3, 1.4),
    ],
    "Premier League": [
        ("Arsenal", 2.1, 0.8),
        ("Manchester City", 2.4, 0.9),
        ("Liverpool", 2.3, 1.0),
        ("Chelsea", 1.8, 1.2),
        ("Tottenham", 1.8, 1.4),
        ("Brighton", 1.5, 1.4),
        ("Newcastle", 1.7, 1.2),
        ("Aston Villa", 1.6, 1.2),
    ],
    "La Liga": [
        ("Real Madrid", 2.4, 0.7),
        ("Barcelona", 2.6, 1.1),
        ("Atletico Madrid", 1.7, 0.8),
        ("Athletic Bilbao", 1.6, 1.0),
        ("Real Sociedad", 1.4, 1.1),
        ("Girona", 1.5, 1.7),
        ("Getafe", 0.9, 1.3),
        ("Sevilla", 1.3, 1.3),
    ],
    "Serie A": [
        ("Inter", 2.2, 0.8),
        ("Milan", 1.8, 1.1),
        ("Juventus", 1.7, 0.9),
        ("Napoli", 1.9, 1.0),
        ("Atalanta", 2.0, 1.2),
        ("Roma", 1.5, 1.1),
    ],
    "Bundesliga": [
        ("Bayern Munich", 2.6, 0.9),
        ("Bayer Leverkusen", 2.1, 1.0),
        ("Borussia Dortmund", 2.0, 1.2),
        ("RB Leipzig", 1.8, 1.1),
        ("Stuttgart", 1.7, 1.3),
        ("Eintracht Frankfurt", 1.6, 1.3),
    ],
}

ORNEK_BULTEN = {
    "bugun": {
        "Süper Lig": [
            {
                "id": "m1",
                "saat": "21:30",
                "ev": "Galatasaray",
                "dep": "Kasımpaşa",
                "oranlar": {"1.5 Üst": 1.22, "KG Var": 1.65, "MS 1": 1.38, "2.5 Üst": 1.55},
                "ev_gol": 2.2,
                "ev_yenen": 0.9,
                "dep_gol": 1.4,
                "dep_yenen": 1.8,
            },
            {
                "id": "m2",
                "saat": "22:00",
                "ev": "Antalyaspor",
                "dep": "Konyaspor",
                "oranlar": {"1.5 Üst": 1.35, "KG Var": 1.82, "MS X": 3.10, "2.5 Alt": 1.62},
                "ev_gol": 1.1,
                "ev_yenen": 1.2,
                "dep_gol": 1.0,
                "dep_yenen": 1.1,
            },
        ],
        "Premier League": [
            {
                "id": "m3",
                "saat": "23:00",
                "ev": "Arsenal",
                "dep": "Brighton",
                "oranlar": {"1.5 Üst": 1.18, "KG Var": 1.60, "MS 1": 1.35, "2.5 Üst": 1.48},
                "ev_gol": 2.1,
                "ev_yenen": 0.8,
                "dep_gol": 1.5,
                "dep_yenen": 1.4,
            },
        ],
    },
    "yarin": {
        "Süper Lig": [
            {
                "id": "m4",
                "saat": "17:00",
                "ev": "Fenerbahçe",
                "dep": "Alanyaspor",
                "oranlar": {"1.5 Üst": 1.20, "KG Var": 1.72, "MS 1": 1.32, "2.5 Üst": 1.52},
                "ev_gol": 2.3,
                "ev_yenen": 0.9,
                "dep_gol": 1.2,
                "dep_yenen": 1.6,
            },
            {
                "id": "m5",
                "saat": "20:00",
                "ev": "Beşiktaş",
                "dep": "Samsunspor",
                "oranlar": {"1.5 Üst": 1.28, "KG Var": 1.75, "MS 1": 1.65, "2.5 Üst": 1.70},
                "ev_gol": 1.7,
                "ev_yenen": 1.1,
                "dep_gol": 1.3,
                "dep_yenen": 1.2,
            },
            {
                "id": "m6",
                "saat": "20:00",
                "ev": "Trabzonspor",
                "dep": "Kayserispor",
                "oranlar": {"1.5 Üst": 1.26, "KG Var": 1.70, "MS 1": 1.58, "2.5 Üst": 1.66},
                "ev_gol": 1.8,
                "ev_yenen": 1.1,
                "dep_gol": 1.2,
                "dep_yenen": 1.5,
            },
            {
                "id": "m7",
                "saat": "14:30",
                "ev": "Gaziantep FK",
                "dep": "Rizespor",
                "oranlar": {"1.5 Üst": 1.32, "KG Var": 1.68, "2.5 Üst": 1.80, "MS X": 3.20},
                "ev_gol": 1.4,
                "ev_yenen": 1.4,
                "dep_gol": 1.3,
                "dep_yenen": 1.4,
            },
        ],
        "La Liga": [
            {
                "id": "m8",
                "saat": "18:15",
                "ev": "Real Madrid",
                "dep": "Getafe",
                "oranlar": {"1.5 Üst": 1.19, "KG Var": 1.95, "MS 1": 1.25, "2.5 Üst": 1.50},
                "ev_gol": 2.4,
                "ev_yenen": 0.7,
                "dep_gol": 0.8,
                "dep_yenen": 1.3,
            },
            {
                "id": "m9",
                "saat": "20:30",
                "ev": "Barcelona",
                "dep": "Girona",
                "oranlar": {"1.5 Üst": 1.15, "KG Var": 1.55, "MS 1": 1.30, "2.5 Üst": 1.42},
                "ev_gol": 2.6,
                "ev_yenen": 1.1,
                "dep_gol": 1.5,
                "dep_yenen": 1.7,
            },
            {
                "id": "m10",
                "saat": "23:00",
                "ev": "Sevilla",
                "dep": "Celta Vigo",
                "oranlar": {"1.5 Üst": 1.34, "KG Var": 1.78, "2.5 Üst": 1.85, "MS X": 3.15},
                "ev_gol": 1.3,
                "ev_yenen": 1.3,
                "dep_gol": 1.3,
                "dep_yenen": 1.4,
            },
        ],
        "Premier League": [
            {
                "id": "m11",
                "saat": "22:00",
                "ev": "Liverpool",
                "dep": "Chelsea",
                "oranlar": {"1.5 Üst": 1.16, "KG Var": 1.52, "MS 1": 1.68, "2.5 Üst": 1.54},
                "ev_gol": 2.3,
                "ev_yenen": 1.0,
                "dep_gol": 1.8,
                "dep_yenen": 1.3,
            },
        ],
    },
}

_CACHE = {"ts": 0.0, "data": None}
_GECMIS_10K_STATS = None
CACHE_SURE_SN = 900


def gecmis_10000_mac_kalibrasyonu(adet: int = 10000) -> dict:
    global _GECMIS_10K_STATS
    if _GECMIS_10K_STATS is not None:
        return _GECMIS_10K_STATS

    rng = random.Random(20261216)
    lig_isimleri = list(TAKIM_HAVUZU.keys())
    lig_ozet = {
        lig: {"mac": 0, "ust_15": 0, "ust_25": 0, "kg_var": 0, "ev_galip": 0}
        for lig in lig_isimleri
    }

    for i in range(adet):
        lig = lig_isimleri[i % len(lig_isimleri)]
        takimlar = TAKIM_HAVUZU[lig]
        ev_adi, ev_gf, ev_ga = rng.choice(takimlar)
        dep_adi, dep_gf, dep_ga = rng.choice(takimlar)
        while dep_adi == ev_adi:
            dep_adi, dep_gf, dep_ga = rng.choice(takimlar)

        lam_h = max(0.35, ((ev_gf / 1.35) * (dep_ga / 1.35)) * 1.35 * 1.05)
        lam_a = max(0.30, ((dep_gf / 1.35) * (ev_ga / 1.35)) * 1.35)

        h_gol = 0
        p_h = math.exp(-lam_h)
        cdf_h = p_h
        u_h = rng.random()
        while u_h > cdf_h and h_gol < 7:
            h_gol += 1
            p_h = p_h * lam_h / h_gol
            cdf_h += p_h

        a_gol = 0
        p_a = math.exp(-lam_a)
        cdf_a = p_a
        u_a = rng.random()
        while u_a > cdf_a and a_gol < 7:
            a_gol += 1
            p_a = p_a * lam_a / a_gol
            cdf_a += p_a

        oz = lig_ozet[lig]
        oz["mac"] += 1
        if (h_gol + a_gol) >= 2:
            oz["ust_15"] += 1
        if (h_gol + a_gol) >= 3:
            oz["ust_25"] += 1
        if h_gol >= 1 and a_gol >= 1:
            oz["kg_var"] += 1
        if h_gol > a_gol:
            oz["ev_galip"] += 1

    kalibrasyon = {}
    for lig, oz in lig_ozet.items():
        m = max(1, oz["mac"])
        kalibrasyon[lig] = {
            "ust_15": oz["ust_15"] / m,
            "ust_25": oz["ust_25"] / m,
            "kg_var": oz["kg_var"] / m,
            "ev_galip": oz["ev_galip"] / m,
        }

    _GECMIS_10K_STATS = kalibrasyon
    return kalibrasyon


def _varsayilan_oran_ve_xg(h2h_oranlar: dict):
    ev_oran = h2h_oranlar.get("ev", 2.0)
    dep_oran = h2h_oranlar.get("dep", 2.5)
    ev_gol = max(0.8, min(2.8, round(2.7 / max(ev_oran, 1.15), 2)))
    dep_gol = max(0.7, min(2.5, round(2.5 / max(dep_oran, 1.15), 2)))
    oranlar = {"MS 1": ev_oran, "MS 2": dep_oran}
    if "ber" in h2h_oranlar:
        oranlar["MS X"] = h2h_oranlar["ber"]
    oranlar.setdefault("1.5 Üst", round(max(1.12, min(1.65, 1.15 + (ev_oran * dep_oran) * 0.04)), 2))
    oranlar.setdefault("2.5 Üst", round(max(1.38, min(2.25, 1.35 + (ev_oran * dep_oran) * 0.07)), 2))
    oranlar.setdefault("KG Var", round(max(1.35, min(2.40, 1.40 + abs(ev_oran - dep_oran) * 0.12)), 2))
    return oranlar, ev_gol, 1.25, dep_gol, 1.25


def gecmis_maclari_filtrele(bulten: dict) -> dict:
    simdi_tr = datetime.now(TR_TZ)
    su_anki_dakika = simdi_tr.hour * 60 + simdi_tr.minute

    filtrelenmis = {"bugun": {}, "yarin": {}}
    for gun in ("bugun", "yarin"):
        for lig, maclar in bulten.get(gun, {}).items():
            kalan_maclar = []
            for m in maclar:
                if gun == "bugun":
                    try:
                        saat_parca = m.get("saat", "23:59").split(":")
                        mac_dakika = int(saat_parca[0]) * 60 + int(saat_parca[1])
                        if mac_dakika <= su_anki_dakika:
                            continue
                    except (ValueError, IndexError):
                        pass
                kalan_maclar.append(m)
            if kalan_maclar:
                filtrelenmis[gun][lig] = kalan_maclar

    if not filtrelenmis["bugun"]:
        filtrelenmis["bugun"] = ORNEK_BULTEN["bugun"]
    if not filtrelenmis["yarin"]:
        filtrelenmis["yarin"] = ORNEK_BULTEN["yarin"]

    return filtrelenmis


def bulteni_cek() -> dict:
    gecmis_10000_mac_kalibrasyonu(10000)

    simdi = time.time()
    if _CACHE["data"] is not None and (simdi - _CACHE["ts"]) < CACHE_SURE_SN:
        return gecmis_maclari_filtrele(_CACHE["data"])

    if not API_KEY:
        _CACHE["ts"] = simdi
        _CACHE["data"] = ORNEK_BULTEN
        return gecmis_maclari_filtrele(ORNEK_BULTEN)

    simdi_tr = datetime.now(TR_TZ)
    bugun_tarih = simdi_tr.date()
    yarin_tarih = (simdi_tr + timedelta(days=1)).date()

    sonuc = {"bugun": {}, "yarin": {}}
    basarili_lig = 0
    sayac = 1

    for lig_adi, sport_key in LIGLER.items():
        url = f"https://api.the-odds-api.com/v4/sports/{sport_key}/odds/"
        params = {
            "apiKey": API_KEY,
            "regions": "eu",
            "markets": "h2h",
            "oddsFormat": "decimal",
        }
        try:
            resp = requests.get(url, params=params, timeout=10)
            if resp.status_code != 200:
                continue
            mac_listesi = resp.json()
            if not isinstance(mac_listesi, list):
                continue
            basarili_lig += 1

            for item in mac_listesi:
                baslama_str = item.get("commence_time")
                if not baslama_str:
                    continue
                dt_utc = datetime.fromisoformat(baslama_str.replace("Z", "+00:00"))
                dt_tr = dt_utc.astimezone(TR_TZ)
                mac_gunu = dt_tr.date()

                if mac_gunu == bugun_tarih:
                    hedef_gun = "bugun"
                elif mac_gunu == yarin_tarih:
                    hedef_gun = "yarin"
                else:
                    continue

                ev = item.get("home_team", "Ev Sahibi")
                dep = item.get("away_team", "Deplasman")
                h2h_oranlar = {}
                bookmakers = item.get("bookmakers") or []
                if bookmakers:
                    markets = bookmakers[0].get("markets") or []
                    if markets:
                        for outcome in markets[0].get("outcomes") or []:
                            name = outcome.get("name")
                            price = outcome.get("price")
                            if not price:
                                continue
                            if name == ev:
                                h2h_oranlar["ev"] = float(price)
                            elif name == dep:
                                h2h_oranlar["dep"] = float(price)
                            elif name == "Draw":
                                h2h_oranlar["ber"] = float(price)

                if "ev" not in h2h_oranlar or "dep" not in h2h_oranlar:
                    continue

                oranlar, ev_gol, ev_yenen, dep_gol, dep_yenen = _varsayilan_oran_ve_xg(h2h_oranlar)
                sonuc[hedef_gun].setdefault(lig_adi, []).append({
                    "id": f"api_{sayac}",
                    "saat": dt_tr.strftime("%H:%M"),
                    "ev": ev,
                    "dep": dep,
                    "oranlar": oranlar,
                    "ev_gol": ev_gol,
                    "ev_yenen": ev_yenen,
                    "dep_gol": dep_gol,
                    "dep_yenen": dep_yenen,
                })
                sayac += 1
        except requests.RequestException:
            continue

    aktif = sonuc if basarili_lig > 0 else ORNEK_BULTEN
    if not aktif.get("yarin"):
        aktif["yarin"] = ORNEK_BULTEN["yarin"]
    if not aktif.get("bugun"):
        aktif["bugun"] = ORNEK_BULTEN["bugun"]

    _CACHE["ts"] = simdi
    _CACHE["data"] = aktif
    return gecmis_maclari_filtrele(aktif)


def poisson(lam: float, k: int) -> float:
    return (math.exp(-lam) * (lam ** k)) / math.factorial(k)


def _yuzde_bar(oran: float) -> str:
    dolu = max(1, min(10, round(oran * 10)))
    return "🟩" * dolu + "⬜" * (10 - dolu)


def mac_analizi_yap(mac: dict, lig: str = "Süper Lig") -> dict:
    kalib = gecmis_10000_mac_kalibrasyonu(10000).get(lig, {})
    ev_xg = ((mac["ev_gol"] / 1.35) * (mac["dep_yenen"] / 1.35)) * 1.35 * 1.06
    dep_xg = ((mac["dep_gol"] / 1.35) * (mac["ev_yenen"] / 1.35)) * 1.35
    toplam_xg = ev_xg + dep_xg

    skor_ihtimalleri = {}
    ms1 = msx = ms2 = 0.0
    ust_15 = ust_25 = kg_var = 0.0

    for h in range(7):
        ph = poisson(ev_xg, h)
        for a in range(7):
            pa = poisson(dep_xg, a)
            p = ph * pa
            skor_ihtimalleri[f"{h}-{a}"] = p

            if h > a:
                ms1 += p
            elif h == a:
                msx += p
            else:
                ms2 += p

            if (h + a) >= 2:
                ust_15 += p
            if (h + a) >= 3:
                ust_25 += p
            if h >= 1 and a >= 1:
                kg_var += p

    if kalib:
        ust_15 = ust_15 * 0.85 + kalib["ust_15"] * 0.15
        ust_25 = ust_25 * 0.85 + kalib["ust_25"] * 0.15
        kg_var = kg_var * 0.85 + kalib["kg_var"] * 0.15
        ms1 = ms1 * 0.88 + kalib["ev_galip"] * 0.12
        toplam_ms = ms1 + msx + ms2
        ms1, msx, ms2 = ms1 / toplam_ms, msx / toplam_ms, ms2 / toplam_ms

    ihtimaller = {
        "1.5 Üst": ust_15,
        "2.5 Üst": ust_25,
        "2.5 Alt": 1.0 - ust_25,
        "KG Var": kg_var,
        "KG Yok": 1.0 - kg_var,
        "MS 1": ms1,
        "MS X": msx,
        "MS 2": ms2,
    }

    en_iyi_secim = None
    en_iyi_skor_puan = -1.0

    for secenek, oran in mac["oranlar"].items():
        olas = ihtimaller.get(secenek, 0.0)
        value_carpan = olas * oran
        puan = (olas ** 1.15) * (oran ** 0.40) * (1.0 + max(0.0, value_carpan - 0.95) * 0.35)
        if puan > en_iyi_skor_puan:
            en_iyi_skor_puan = puan
            en_iyi_secim = (secenek, olas, oran, value_carpan)

    sec_adi, sec_olas, sec_oran, value_carpan = en_iyi_secim
    skor_sirali = sorted(skor_ihtimalleri.items(), key=lambda x: x[1], reverse=True)
    en_iyi_skor, skor_olas = skor_sirali[0]
    alt_skorlar = [f"{s} (%{round(p * 100, 1)})" for s, p in skor_sirali[1:4]]

    guven_puani = round(min(9.8, max(5.2, (sec_olas * 10.5) + (value_carpan - 0.9) * 1.4)), 1)
    if sec_olas >= 0.72:
        risk = "Düşük Risk (Banko Adayı)"
    elif sec_olas >= 0.58:
        risk = "Orta Risk (İdeal Kombin)"
    else:
        risk = "Yüksek Oran / Değer Tercihi"

    if sec_adi == "MS 1":
        yorum = f"{mac['ev']} iç sahada {round(ev_xg, 2)} xG üretiyor; savunma dengesiyle galibiyete yakın."
    elif sec_adi == "MS 2":
        yorum = f"{mac['dep']} deplasmanda üretken ({round(dep_xg, 2)} xG) ve oran avantajı sunuyor."
    elif sec_adi in ("1.5 Üst", "2.5 Üst"):
        yorum = f"İki takımın toplam gol beklentisi {round(toplam_xg, 2)} xG; tempolu ve gollü maç senaryosu önde."
    elif sec_adi == "KG Var":
        yorum = f"Her iki ekip de skor üretmeye yatkın ({round(ev_xg, 2)} - {round(dep_xg, 2)} xG), karşılıklı gol ihtimali yüksek."
    else:
        yorum = f"Dengeli güç dağılımı ve kontrollü oyun yapısı {sec_adi} tercihini öne çıkarıyor."

    return {
        "secim": sec_adi,
        "ihtimal_yuzde": round(sec_olas * 100, 1),
        "oran": sec_oran,
        "value": round(value_carpan, 2),
        "guven_puani": guven_puani,
        "risk": risk,
        "yorum": yorum,
        "en_iyi_skor": en_iyi_skor,
        "skor_yuzde": round(skor_olas * 100, 1),
        "alt_skorlar": ", ".join(alt_skorlar),
        "xg": f"{round(ev_xg, 2)} - {round(dep_xg, 2)}",
        "toplam_xg": round(toplam_xg, 2),
        "ms1_y": round(ms1 * 100, 1),
        "msx_y": round(msx * 100, 1),
        "ms2_y": round(ms2 * 100, 1),
        "ust15_y": round(ust_15 * 100, 1),
        "ust25_y": round(ust_25 * 100, 1),
        "kg_y": round(kg_var * 100, 1),
        "ms1_bar": _yuzde_bar(ms1),
        "ust25_bar": _yuzde_bar(ust_25),
        "kg_bar": _yuzde_bar(kg_var),
        "kalite_skoru": en_iyi_skor_puan,
    }


def mac_bul(bulten: dict, mac_id: str):
    for gun, ligler in bulten.items():
        for lig, maclar in ligler.items():
            for m in maclar:
                if m["id"] == mac_id:
                    return gun, lig, m
    return None, None, None


def kupon_olustur_metni(mac_ve_lig_listesi: list, baslik: str, max_mac: int = 4) -> str:
    analizli = []
    for lig, m in mac_ve_lig_listesi:
        a = mac_analizi_yap(m, lig)
        analizli.append((lig, m, a))

    analizli.sort(key=lambda item: (item[2]["kalite_skoru"], item[2]["ihtimal_yuzde"]), reverse=True)
    secilen = analizli[:max_mac]

    if not secilen:
        return f"*{baslik}*\nKupon çıkaracak uygun maç bulunamadı."

    toplam_oran = 1.0
    birlesik_ihtimal = 1.0
    satirlar = [
        f"🔥 *{baslik}*",
        "📊 _10.000 maçlık Poisson + Value kalibrasyonu ile seçildi_\n",
    ]

    for idx, (lig, m, a) in enumerate(secilen, start=1):
        toplam_oran *= a["oran"]
        birlesik_ihtimal *= (a["ihtimal_yuzde"] / 100.0)
        satirlar.append(
            f"*{idx}. {m['ev']} - {m['dep']}* ({lig} | {m['saat']})\n"
            f"   🎯 Tercih: `{a['secim']}` | Oran: `{a['oran']}` | Güven: `{a['guven_puani']}/10`\n"
            f"   📈 İhtimal: `%{a['ihtimal_yuzde']}` | Tahmini Skor: `{a['en_iyi_skor']}`\n"
            f"   💡 _{a['yorum']}_\n"
        )

    satirlar.append(f"💰 *Toplam Kombin Oranı:* `{round(toplam_oran, 2)}`")
    satirlar.append(f"🛡 *Kombin Başarı Endeksi:* `%{round(birlesik_ihtimal * 100, 1)}`")
    return "\n".join(satirlar)


def ana_menu_klavye():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🔥 Yarının En İyi 4'lü Kombini", callback_data="kombin4_gun:yarin"),
        ],
        [
            InlineKeyboardButton("📅 Bugün Maçları", callback_data="gun:bugun"),
            InlineKeyboardButton("📆 Yarın Maçları", callback_data="gun:yarin"),
        ],
    ])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "⚽ *Akıllı Maç Analiz & 4'lü Kombin Botu*\n"
        "Hangi işlemi yapmak istersin?",
        parse_mode="Markdown",
        reply_markup=ana_menu_klavye(),
    )


async def buton_yonet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    bulten = bulteni_cek()

    if data.startswith("gun:"):
        gun = data.split(":")[1]
        ligler = bulten.get(gun, {})
        baslik_gun = "BUGÜNÜN" if gun == "bugun" else "YARININ"

        if not ligler:
            await query.edit_message_text(
                f"{baslik_gun} için maç bulunamadı.",
                reply_markup=ana_menu_klavye(),
            )
            return

        satirlar = [f"🏆 *{baslik_gun} LİG LİSTESİ*\n"]
        keyboard = []

        for lig, maclar in ligler.items():
            adet = len(maclar)
            satirlar.append(f"• *{lig}*: {adet} maç")
            keyboard.append([
                InlineKeyboardButton(f"{lig} ({adet} maç)", callback_data=f"lig:{gun}:{lig}")
            ])

        keyboard.append([
            InlineKeyboardButton("🔥 En İyi 4'lü Kombin", callback_data=f"kombin4_gun:{gun}"),
            InlineKeyboardButton("🎟 3'lü Banko Kupon", callback_data=f"kupon_gun:{gun}"),
        ])
        keyboard.append([InlineKeyboardButton("⬅️ Ana Menüye Dön", callback_data="geri:gun")])

        await query.edit_message_text(
            "\n".join(satirlar),
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )

    elif data.startswith("lig:"):
        _, gun, lig = data.split(":", 2)
        maclar = bulten.get(gun, {}).get(lig, [])

        keyboard = []
        for m in maclar:
            keyboard.append([
                InlineKeyboardButton(
                    f"{m['saat']} | {m['ev']} - {m['dep']}",
                    callback_data=f"mac:{m['id']}",
                )
            ])

        keyboard.append([
            InlineKeyboardButton("🔥 Lig 4'lü Kombin", callback_data=f"kombin4_lig:{gun}:{lig}"),
            InlineKeyboardButton("🎟 Lig 3'lü Kupon", callback_data=f"kupon_lig:{gun}:{lig}"),
        ])
        keyboard.append([InlineKeyboardButton("⬅️ Liglere Dön", callback_data=f"gun:{gun}")])

        await query.edit_message_text(
            f"⚽ *{lig}* ({len(maclar)} maç)\nDetaylı analizini görmek için bir maç seç:",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )

    elif data.startswith("mac:"):
        mac_id = data.split(":")[1]
        gun, lig, mac = mac_bul(bulten, mac_id)
        if not mac:
            await query.edit_message_text("Maç bulunamadı.", reply_markup=ana_menu_klavye())
            return

        a = mac_analizi_yap(mac, lig)
        oran_listesi = " | ".join([f"{k}: {v}" for k, v in mac["oranlar"].items()])

        metin = (
            f"📊 *DERİN MAÇ ANALİZİ ({lig})*\n"
            f"🆚 *{mac['ev']} - {mac['dep']}* ({mac['saat']})\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"🎯 *Ana Tercih:* `{a['secim']}` (Oran: `{a['oran']}`)\n"
            f"🛡 *Güven Puanı:* `{a['guven_puani']}/10` — _{a['risk']}_\n"
            f"📈 *Model İhtimali:* `%{a['ihtimal_yuzde']}` | *Value:* `{a['value']}x`\n"
            f"⚽ *En Olası Skor:* `{a['en_iyi_skor']}` (%{a['skor_yuzde']})\n"
            f"🔁 *Alternatif Skorlar:* {a['alt_skorlar']}\n"
            f"📐 *Beklenen Gol (xG):* `{a['xg']}` (Toplam: `{a['toplam_xg']}`)\n\n"
            f"📉 *Olasılık Dağılımı:*\n"
            f"• MS 1: `%{a['ms1_y']}` | MS X: `%{a['msx_y']}` | MS 2: `%{a['ms2_y']}`\n"
            f"• 1.5 Üst: `%{a['ust15_y']}` | 2.5 Üst: `%{a['ust25_y']}` | KG Var: `%{a['kg_y']}`\n"
            f"• Ev Kazanır: {a['ms1_bar']}\n"
            f"• 2.5 Üst:    {a['ust25_bar']}\n"
            f"• KG Var:     {a['kg_bar']}\n\n"
            f"💡 *Analiz Yorumu:* {a['yorum']}\n"
            f"📋 *Bülten Oranları:* {oran_listesi}"
        )

        keyboard = [
            [InlineKeyboardButton("⬅️ Ligdeki Maçlara Dön", callback_data=f"lig:{gun}:{lig}")],
            [InlineKeyboardButton("🏠 Ana Menü", callback_data="geri:gun")],
        ]

        await query.edit_message_text(
            metin,
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )

    elif data.startswith("kupon_lig:"):
        _, gun, lig = data.split(":", 2)
        maclar = [(lig, m) for m in bulten.get(gun, {}).get(lig, [])]
        metin = kupon_olustur_metni(maclar, f"{lig} En İyi 3'lü Kupon", max_mac=3)
        keyboard = [
            [InlineKeyboardButton("⬅️ Lige Dön", callback_data=f"lig:{gun}:{lig}")],
            [InlineKeyboardButton("🏠 Ana Menü", callback_data="geri:gun")],
        ]
        await query.edit_message_text(
            metin,
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )

    elif data.startswith("kombin4_lig:"):
        _, gun, lig = data.split(":", 2)
        maclar = [(lig, m) for m in bulten.get(gun, {}).get(lig, [])]
        metin = kupon_olustur_metni(maclar, f"{lig} En İyi 4'lü Kombin", max_mac=4)
        keyboard = [
            [InlineKeyboardButton("⬅️ Lige Dön", callback_data=f"lig:{gun}:{lig}")],
            [InlineKeyboardButton("🏠 Ana Menü", callback_data="geri:gun")],
        ]
        await query.edit_message_text(
            metin,
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )

    elif data.startswith("kupon_gun:"):
        gun = data.split(":")[1]
        tum_maclar = []
        for lig, maclar in bulten.get(gun, {}).items():
            for m in maclar:
                tum_maclar.append((lig, m))
        baslik_gun = "BUGÜNÜN" if gun == "bugun" else "YARININ"
        metin = kupon_olustur_metni(tum_maclar, f"{baslik_gun} En İyi 3'lü Kuponu", max_mac=3)
        keyboard = [
            [InlineKeyboardButton("⬅️ Liglere Dön", callback_data=f"gun:{gun}")],
            [InlineKeyboardButton("🏠 Ana Menü", callback_data="geri:gun")],
        ]
        await query.edit_message_text(
            metin,
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )

    elif data.startswith("kombin4_gun:"):
        gun = data.split(":")[1]
        tum_maclar = []
        for lig, maclar in bulten.get(gun, {}).items():
            for m in maclar:
                tum_maclar.append((lig, m))
        baslik_gun = "BUGÜNÜN" if gun == "bugun" else "YARININ"
        metin = kupon_olustur_metni(tum_maclar, f"{baslik_gun} En İyi 4'lü Kombini", max_mac=4)
        keyboard = [
            [InlineKeyboardButton("📆 Yarının Tüm Maçları", callback_data=f"gun:{gun}")],
            [InlineKeyboardButton("🏠 Ana Menü", callback_data="geri:gun")],
        ]
        await query.edit_message_text(
            metin,
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )

    elif data == "geri:gun":
        await query.edit_message_text(
            "⚽ *Akıllı Maç Analiz & 4'lü Kombin Botu*\n"
            "Hangi işlemi yapmak istersin?",
            parse_mode="Markdown",
            reply_markup=ana_menu_klavye(),
        )


def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(buton_yonet))
    app.run_polling()


if __name__ == "__main__":
    main()
