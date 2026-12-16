import asyncio
import http.server
import logging
import math
import os
import socketserver
import threading
import time
from datetime import datetime, timedelta
import requests
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ApplicationBuilder, CallbackQueryHandler, CommandHandler, ContextTypes

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.environ.get("BOT_TOKEN", "9230014332:AAGpGW5CfZhiQR9x3c38N4Xzf4g3mhCiH8U")
API_KEY = os.environ.get("API_KEY", "XA9j76v2vDVGBXDID3C7CYaQ9IRtckzxMPDjRkasUWpGfTpzyG1toE26YNiU")
BASE_URL = "https://v3.football.api-sports.io"

HEADERS = {
    "x-apisports-key": API_KEY,
}

# Boş bırakılırsa veya ALL_LEAGUES = True yapılırsa o gün API'deki TÜM ligler taranır.
# Belirli liglere sabitlemek istersen {203: "🇹🇷 Süper Lig", 39: "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Premier League"} şeklinde doldurabilirsin.
ALL_LEAGUES = True
LEAGUES = {
    203: "🇹🇷 Süper Lig",
    39: "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Premier League",
    140: "🇪🇸 La Liga",
    78: "🇩🇪 Bundesliga",
    135: "🇮🇹 Serie A",
    61: "🇫🇷 Ligue 1",
    2: "🏆 Şampiyonlar Ligi",
    3: "🥈 Avrupa Ligi",
}

CACHE = {}
CACHE_TTL = 900


def get_season_year() -> int:
    now = datetime.now()
    return now.year if now.month >= 7 else now.year - 1


def cached_get(endpoint: str, params: dict, ttl: int = CACHE_TTL) -> dict:
    key = (endpoint, tuple(sorted(params.items())))
    now = time.time()
    if key in CACHE and now - CACHE[key][0] < ttl:
        return CACHE[key][1]
    url = f"{BASE_URL}/{endpoint}"
    resp = requests.get(url, headers=HEADERS, params=params, timeout=25)
    resp.raise_for_status()
    data = resp.json()
    CACHE[key] = (now, data)
    return data


def poisson_prob(k: int, lam: float) -> float:
    return (math.exp(-lam) * (lam ** k)) / math.factorial(k)


def estimate_match_probs(home_gf: float, home_ga: float, away_gf: float, away_ga: float) -> dict:
    lam_home = max(0.25, min(4.5, (home_gf + away_ga) / 2.0))
    lam_away = max(0.2, min(4.0, (away_gf + home_ga) / 2.0))

    max_goals = 7
    p_home_win = 0.0
    p_draw = 0.0
    p_away_win = 0.0
    p_btts = 0.0
    p_over_25 = 0.0

    for h in range(max_goals + 1):
        ph = poisson_prob(h, lam_home)
        for a in range(max_goals + 1):
            pa = poisson_prob(a, lam_away)
            p = ph * pa
            if h > a:
                p_home_win += p
            elif h == a:
                p_draw += p
            else:
                p_away_win += p
            if h > 0 and a > 0:
                p_btts += p
            if h + a > 2:
                p_over_25 += p

    total = p_home_win + p_draw + p_away_win
    if total > 0:
        p_home_win /= total
        p_draw /= total
        p_away_win /= total

    return {
        "lam_home": lam_home,
        "lam_away": lam_away,
        "home": round(p_home_win * 100, 1),
        "draw": round(p_draw * 100, 1),
        "away": round(p_away_win * 100, 1),
        "btts": round(p_btts * 100, 1),
        "over25": round(p_over_25 * 100, 1),
    }


def get_team_averages(team_id: int, league_id: int, season: int) -> tuple[float, float]:
    try:
        data = cached_get("teams/statistics", {"team": team_id, "league": league_id, "season": season})
        resp = data.get("response", {})
        played = resp.get("fixtures", {}).get("played", {}).get("total", 0) or 0
        gf_total = resp.get("goals", {}).get("for", {}).get("total", {}).get("total", 0) or 0
        ga_total = resp.get("goals", {}).get("against", {}).get("total", {}).get("total", 0) or 0
        if played >= 3:
            return gf_total / played, ga_total / played
    except Exception as exc:
        logger.warning("İstatistik alınamadı (team=%s, league=%s, season=%s): %s", team_id, league_id, season, exc)
    return 1.35, 1.15


def analyze_fixture(fixture_item: dict) -> dict | None:
    try:
        league_info = fixture_item.get("league", {})
        league_id = league_info.get("id")
        country_name = league_info.get("country", "")
        raw_league_name = league_info.get("name", "Lig")
        league_name = LEAGUES.get(league_id, f"{country_name} - {raw_league_name}".strip(" -"))
        season = league_info.get("season") or get_season_year()

        home_info = fixture_item.get("teams", {}).get("home", {})
        away_info = fixture_item.get("teams", {}).get("away", {})
        home_id = home_info.get("id")
        away_id = away_info.get("id")
        home_name = home_info.get("name", "Ev Sahibi")
        away_name = away_info.get("name", "Deplasman")

        date_str = fixture_item.get("fixture", {}).get("date", "")
        ko_time = date_str[11:16] if len(date_str) >= 16 else "--:--"

        h_gf, h_ga = get_team_averages(home_id, league_id, season)
        a_gf, a_ga = get_team_averages(away_id, league_id, season)
        probs = estimate_match_probs(h_gf, h_ga, a_gf, a_ga)

        candidates = [
            ("MS 1", probs["home"]),
            ("X", probs["draw"]),
            ("MS 2", probs["away"]),
            ("2.5 ÜST", probs["over25"]),
            ("KG VAR", probs["btts"]),
        ]
        best_pick, best_prob = max(candidates, key=lambda item: item[1])

        return {
            "league": league_name,
            "time": ko_time,
            "home": home_name,
            "away": away_name,
            "best_pick": best_pick,
            "best_prob": best_prob,
            "probs": probs,
        }
    except Exception as exc:
        logger.warning("Maç analiz hatası: %s", exc)
        return None


def fetch_analyzed_matches(target_date: str, limit: int = 20) -> list[dict]:
    results = []
    season = get_season_year()

    if ALL_LEAGUES or not LEAGUES:
        try:
            data = cached_get("fixtures", {"date": target_date})
            errors = data.get("errors")
            fixtures = data.get("response", [])
            logger.info(
                "API tüm ligler | tarih=%s | toplam_maç=%s | errors=%s",
                target_date,
                len(fixtures),
                errors,
            )
            for item in fixtures[:limit]:
                analyzed = analyze_fixture(item)
                if analyzed:
                    results.append(analyzed)
        except Exception as exc:
            logger.warning("Tüm ligler çekme hatası (%s): %s", target_date, exc)
    else:
        for league_id, league_name in LEAGUES.items():
            try:
                data = cached_get(
                    "fixtures",
                    {"date": target_date, "league": league_id, "season": season},
                )
                errors = data.get("errors")
                fixtures = data.get("response", [])
                logger.info(
                    "API lig yanıtı | lig=%s (%s) | tarih=%s | sezon=%s | maç_sayısı=%s | errors=%s",
                    league_name,
                    league_id,
                    target_date,
                    season,
                    len(fixtures),
                    errors,
                )
                for item in fixtures[:6]:
                    analyzed = analyze_fixture(item)
                    if analyzed:
                        results.append(analyzed)
            except Exception as exc:
                logger.warning("Lig çekme hatası (%s): %s", league_id, exc)

    results.sort(key=lambda x: x["best_prob"], reverse=True)
    return results


def get_scope_label() -> str:
    if ALL_LEAGUES or not LEAGUES:
        return "Tüm Ligler"
    return ", ".join(LEAGUES.values())


def build_main_keyboard() -> InlineKeyboardMarkup:
    keyboard = [
        [InlineKeyboardButton("🔥 Yarının En İyi 4'lü Kombini", callback_data="combo_tomorrow")],
        [InlineKeyboardButton("📅 Bugünün Maç Analizleri", callback_data="today_matches")],
        [InlineKeyboardButton("⚽ 2.5 Üst & KG VAR Seçenekleri", callback_data="goals_picks")],
    ]
    return InlineKeyboardMarkup(keyboard)


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = (
        "⚽ *Futbol İstatistik & Olasılık Analiz Botu*\n\n"
        f"Kapsam: *{get_scope_label()}*\n"
        "Poisson dağılım modeli ve takım istatistikleriyle maç olasılıklarını hesaplar.\n"
        "_Not: Çıktılar istatistiksel olasılık tahminidir, kesin sonuç garantisi vermez._"
    )
    await update.message.reply_text(text, reply_markup=build_main_keyboard(), parse_mode="Markdown")


async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    action = query.data
    scope_text = get_scope_label()

    if action == "combo_tomorrow":
        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        await query.edit_message_text(f"⏳ *{tomorrow}* için ({scope_text}) maçlar analiz ediliyor...", parse_mode="Markdown")
        matches = fetch_analyzed_matches(tomorrow, limit=24)
        if not matches:
            await query.edit_message_text(
                f"ℹ️ *{tomorrow}* tarihinde ({scope_text}) analiz edilecek maç bulunamadı.",
                reply_markup=build_main_keyboard(),
                parse_mode="Markdown",
            )
            return
        top4 = matches[:4]
        lines = [f"🔥 *Yarının En İyi 4'lü Seçimi ({tomorrow})*\n"]
        for idx, m in enumerate(top4, 1):
            lines.append(
                f"{idx}. *{m['home']} - {m['away']}* ({m['time']} | {m['league']})\n"
                f"   Tahmin: *{m['best_pick']}* (%{m['best_prob']})"
            )
        await query.edit_message_text("\n".join(lines), reply_markup=build_main_keyboard(), parse_mode="Markdown")

    elif action == "today_matches":
        today = datetime.now().strftime("%Y-%m-%d")
        await query.edit_message_text(f"⏳ *{today}* ({scope_text}) maçları taranıyor...", parse_mode="Markdown")
        matches = fetch_analyzed_matches(today, limit=24)
        if not matches:
            await query.edit_message_text(
                f"ℹ️ *{today}* tarihinde ({scope_text}) maç bulunamadı.",
                reply_markup=build_main_keyboard(),
                parse_mode="Markdown",
            )
            return
        lines = [f"📅 *Bugünün Öne Çıkan Analizleri ({today})*\n"]
        for m in matches[:8]:
            p = m["probs"]
            lines.append(
                f"• *{m['home']} - {m['away']}* ({m['time']} | {m['league']})\n"
                f"  1: %{p['home']} | X: %{p['draw']} | 2: %{p['away']} → *{m['best_pick']}*"
            )
        await query.edit_message_text("\n".join(lines), reply_markup=build_main_keyboard(), parse_mode="Markdown")

    elif action == "goals_picks":
        today = datetime.now().strftime("%Y-%m-%d")
        await query.edit_message_text("⏳ Gol ve KG VAR olasılıkları hesaplanıyor...", parse_mode="Markdown")
        matches = fetch_analyzed_matches(today, limit=24)
        if not matches:
            await query.edit_message_text(
                f"ℹ️ *{today}* ({scope_text}) için gol istatistiği bulunamadı.",
                reply_markup=build_main_keyboard(),
                parse_mode="Markdown",
            )
            return
        ranked = sorted(matches, key=lambda x: max(x["probs"]["over25"], x["probs"]["btts"]), reverse=True)[:6]
        lines = ["⚽ *2.5 Üst & KG VAR Olasılıkları*\n"]
        for m in ranked:
            p = m["probs"]
            lines.append(
                f"• *{m['home']} - {m['away']}* ({m['time']} | {m['league']})\n"
                f"  2.5 Üst: *%{p['over25']}* | KG VAR: *%{p['btts']}*"
            )
        await query.edit_message_text("\n".join(lines), reply_markup=build_main_keyboard(), parse_mode="Markdown")


class HealthHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"OK")

    def log_message(self, format, *args):
        return


def start_health_server() -> None:
    port = int(os.environ.get("PORT", "10000"))
    server = socketserver.TCPServer(("0.0.0.0", port), HealthHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    logger.info("HTTP sağlık sunucusu %s portunda başlatıldı.", port)


def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN ortam değişkeni tanımlı değil.")
    start_health_server()
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CallbackQueryHandler(button_callback))
    logger.info("Bot polling başlatılıyor...")
    app.run_polling()


if __name__ == "__main__":
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    main()
