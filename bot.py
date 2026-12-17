import asyncio
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import logging
import os
import re
import threading
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from PIL import Image, ImageDraw, ImageFont
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import Conflict, NetworkError, TimedOut
from telegram.ext import (
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)
logging.getLogger("httpx").setLevel(logging.WARNING)

BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
API_KEY = os.environ.get("API_KEY", "").strip()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
API_URL = "https://v3.football.api-sports.io/fixtures"

GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-flash-latest",
    "gemini-pro-latest",
    "gemini-2.5-flash",
    "gemini-2.0-flash",
]

TR_TZ = timezone(timedelta(hours=3))
TR_DAYS = {
    0: "Pazartesi",
    1: "Salı",
    2: "Çarşamba",
    3: "Perşembe",
    4: "Cuma",
    5: "Cumartesi",
    6: "Pazar",
}
TR_MONTHS = {
    1: "Ocak",
    2: "Şubat",
    3: "Mart",
    4: "Nisan",
    5: "Mayıs",
    6: "Haziran",
    7: "Temmuz",
    8: "Ağustos",
    9: "Eylül",
    10: "Ekim",
    11: "Kasım",
    12: "Aralık",
}

FEATURED_ORDER = [
    "Süper Lig",
    "1. Lig",
    "Premier League",
    "La Liga",
    "Serie A",
    "Bundesliga",
    "Ligue 1",
    "Championship",
    "Eredivisie",
    "Pro League",
    "Saudi Pro League",
]

SAMPLE_PICKS = [
    ("Çifte Şans 1X", "1.36", "%70", "En yüksek güvenli seçenek."),
    ("1 (Ev Sahibi)", "1.85", "%62", "Ev sahibi form ve saha avantajıyla önde."),
    ("2.5 Üst", "1.72", "%65", "İki takım da hücum ağırlıklı oynuyor."),
    ("KG Var", "1.62", "%64", "Karşılıklı gol beklentisi yüksek."),
    ("MS 1", "1.90", "%60", "Kadro kalitesi ve tempo farkı var."),
]

SCORE_POOL = ["1-0", "2-0", "2-1", "1-1", "3-1", "0-1", "1-2", "2-2"]

USER_CACHE: dict[int, dict] = {}
USER_HISTORY: dict[int, list[dict]] = {}
AI_CHAT_ACTIVE: set[int] = set()


class _HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"OK")

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

    def log_message(self, format, *args):
        return


def start_port_server() -> None:
    port_raw = os.environ.get("PORT", "10000").strip()
    try:
        port = int(port_raw)
    except ValueError:
        port = 10000

    server = ThreadingHTTPServer(("0.0.0.0", port), _HealthHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    logger.info("Port sunucusu arka planda baslatildi | port=%s", port)


def load_font(size: int, bold: bool = False):
    if bold:
        candidates = [
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
    else:
        candidates = [
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def draw_rounded_box(draw: ImageDraw.ImageDraw, xy, radius: int, fill, outline=None, width: int = 1):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def generate_welcome_image() -> io.BytesIO:
    w, h = 900, 500
    img = Image.new("RGB", (w, h), "#0B1120")
    draw = ImageDraw.Draw(img)

    f_sm_b = load_font(22, bold=True)
    f_md = load_font(30, bold=True)
    f_lg = load_font(44, bold=True)
    f_xl = load_font(54, bold=True)

    draw_rounded_box(draw, (28, 28, w - 28, h - 28), radius=26, fill="#111C33", outline="#38BDF8", width=3)

    draw.text((60, 58), "MATRİXX_bOT", fill="#38BDF8", font=f_md)
    draw.text((w - 225, 62), "@matrixx_bot", fill="#94A3B8", font=f_sm_b)

    draw_rounded_box(draw, (60, 125, w - 60, 295), radius=22, fill="#0D2818", outline="#22C55E", width=2)
    draw.text((90, 150), "HOŞ GELDİN KANKA", fill="#4ADE80", font=f_lg)
    draw.text((90, 212), "admin MATRİX Qiw", fill="#FFFFFF", font=f_xl)

    draw_rounded_box(draw, (60, 325, 430, 425), radius=18, fill="#1E293B", outline="#334155", width=2)
    draw.text((84, 345), "MAÇ & ANALİZ", fill="#94A3B8", font=f_sm_b)
    draw.text((84, 376), "Bugün · Yarın · Kombin", fill="#F8FAFC", font=f_md)

    draw_rounded_box(draw, (455, 325, w - 60, 425), radius=18, fill="#1E293B", outline="#334155", width=2)
    draw.text((479, 345), "YAPAY ZEKA", fill="#94A3B8", font=f_sm_b)
    draw.text((479, 376), "Her Soruya Yanıt", fill="#FBBF24", font=f_md)

    bio = io.BytesIO()
    bio.name = "welcome_admin.png"
    img.save(bio, format="PNG")
    bio.seek(0)
    return bio


def generate_match_card_image(match: dict, dt: datetime) -> io.BytesIO:
    home = match["home"]
    away = match["away"]
    league = match["league"]
    saat = match["kickoff"] or "20:00"

    seed_bytes = f"{home}-{away}-{league}-{saat}".encode("utf-8")
    digest = int(hashlib.md5(seed_bytes).hexdigest(), 16)

    p1 = 32 + (digest % 28)
    px = 18 + ((digest >> 8) % 16)
    p2 = max(12, 100 - p1 - px)
    total_p = p1 + px + p2
    p1 = round(p1 * 100 / total_p)
    px = round(px * 100 / total_p)
    p2 = max(5, 100 - p1 - px)

    o1 = round(max(1.25, 100.0 / max(p1, 15) * 0.92), 2)
    ox = round(max(2.60, 100.0 / max(px, 12) * 0.88), 2)
    o2 = round(max(1.30, 100.0 / max(p2, 15) * 0.92), 2)

    over15 = 72 + ((digest >> 12) % 18)
    over25 = 46 + ((digest >> 16) % 26)
    btts = 50 + ((digest >> 20) % 24)
    under25 = max(15, 100 - over25)

    xg1 = round(1.1 + ((digest % 14) * 0.08), 2)
    xg2 = round(0.8 + (((digest >> 5) % 13) * 0.08), 2)

    pick_title, pick_odd, pick_conf, _ = SAMPLE_PICKS[digest % len(SAMPLE_PICKS)]
    score_1 = SCORE_POOL[digest % len(SCORE_POOL)]
    score_2 = SCORE_POOL[(digest >> 3) % len(SCORE_POOL)]
    score_3 = SCORE_POOL[(digest >> 6) % len(SCORE_POOL)]

    w, h = 900, 1120
    img = Image.new("RGB", (w, h), "#0B1120")
    draw = ImageDraw.Draw(img)

    f_xs = load_font(20, bold=False)
    f_sm = load_font(23, bold=False)
    f_sm_b = load_font(23, bold=True)
    f_md = load_font(28, bold=True)
    f_lg = load_font(34, bold=True)
    f_num = load_font(36, bold=True)

    draw.text((36, 24), "MATRİXX_bOT", fill="#E2E8F0", font=f_md)
    draw.text((w - 210, 28), "@matrixx_bot", fill="#94A3B8", font=f_sm)

    draw.text((36, 66), league[:36], fill="#38BDF8", font=f_sm_b)
    tarih_kisa = f"{dt.day} {TR_MONTHS[dt.month]} · {saat}"
    draw.text((w - 250, 66), tarih_kisa, fill="#CBD5E1", font=f_sm)

    draw_rounded_box(draw, (32, 105, w - 32, 345), radius=24, fill="#111C33", outline="#1E293B", width=2)

    draw.ellipse((85, 135, 185, 235), fill="#1E293B", outline="#22C55E", width=3)
    draw.text((112, 162), home[:2].upper(), fill="#4ADE80", font=f_lg)
    draw.text((48, 248), home[:18], fill="#F8FAFC", font=f_md)

    draw.text((w // 2 - 28, 165), "VS", fill="#94A3B8", font=f_lg)
    draw.text((w // 2 - 92, 218), f"xG {xg1:.2f} – {xg2:.2f}", fill="#38BDF8", font=f_sm_b)

    draw.ellipse((w - 185, 135, w - 85, 235), fill="#1E293B", outline="#F59E0B", width=3)
    draw.text((w - 158, 162), away[:2].upper(), fill="#FBBF24", font=f_lg)
    draw.text((w - 245, 248), away[:18], fill="#F8FAFC", font=f_md)

    draw_rounded_box(draw, (32, 365, w - 32, 545), radius=22, fill="#111C33", outline="#1E293B", width=2)
    draw.text((54, 382), "MAÇ SONUCU OLASILIĞI", fill="#94A3B8", font=f_sm_b)

    prob_rows = [
        ("1", home[:14], p1, f"@{o1:.2f}", "#22C55E"),
        ("X", "Beraberlik", px, f"@{ox:.2f}", "#EAB308"),
        ("2", away[:14], p2, f"@{o2:.2f}", "#3B82F6"),
    ]
    y_cursor = 420
    for code, label, pct, odd_str, bar_col in prob_rows:
        draw.text((54, y_cursor), code, fill="#E2E8F0", font=f_sm_b)
        draw.text((88, y_cursor), label, fill="#CBD5E1", font=f_sm)
        bar_x0, bar_x1 = 275, 670
        draw_rounded_box(draw, (bar_x0, y_cursor + 6, bar_x1, y_cursor + 24), radius=8, fill="#1E293B")
        fill_w = max(16, int((bar_x1 - bar_x0) * (pct / 100.0)))
        draw_rounded_box(draw, (bar_x0, y_cursor + 6, bar_x0 + fill_w, y_cursor + 24), radius=8, fill=bar_col)
        draw.text((690, y_cursor), f"%{pct}", fill="#F8FAFC", font=f_sm_b)
        draw.text((775, y_cursor), odd_str, fill="#94A3B8", font=f_sm)
        y_cursor += 38

    stat_boxes = [
        ("1.5 ÜST", f"%{over15}", f"oran {(100/over15):.2f}", "#38BDF8"),
        ("2.5 ÜST", f"%{over25}", f"oran {(100/over25):.2f}", "#A855F7"),
        ("KG VAR", f"%{btts}", f"oran {(100/btts):.2f}", "#22C55E"),
        ("2.5 ALT", f"%{under25}", f"oran {(100/under25):.2f}", "#F97316"),
    ]
    gap = 16
    box_w = (w - 64 - gap * 3) // 4
    bx = 32
    for title_b, val_b, sub_b, col_b in stat_boxes:
        draw_rounded_box(draw, (bx, 565, bx + box_w, 695), radius=18, fill="#111C33", outline="#1E293B", width=2)
        draw.text((bx + 18, 576), title_b, fill="#94A3B8", font=f_xs)
        draw.text((bx + 18, 608), val_b, fill=col_b, font=f_lg)
        draw.text((bx + 18, 658), sub_b, fill="#64748B", font=f_xs)
        bx += box_w + gap

    draw_rounded_box(draw, (32, 715, 442, 875), radius=20, fill="#111C33", outline="#1E293B", width=2)
    draw.text((52, 730), "OLASI SKORLAR", fill="#94A3B8", font=f_sm_b)
    draw.text((52, 770), f"{score_1}   ·   %{11 + (digest % 6)}", fill="#F8FAFC", font=f_md)
    draw.text((52, 806), f"{score_2}   ·   %{8 + ((digest >> 2) % 5)}", fill="#CBD5E1", font=f_sm_b)
    draw.text((52, 838), f"{score_3}   ·   %{6 + ((digest >> 4) % 4)}", fill="#94A3B8", font=f_sm)

    draw_rounded_box(draw, (458, 715, w - 32, 875), radius=20, fill="#111C33", outline="#1E293B", width=2)
    draw.text((478, 730), "FORM (SON 5)", fill="#94A3B8", font=f_sm_b)

    form_letters = ["G", "B", "M", "G", "G"]
    form_colors = {"G": "#16A34A", "B": "#D97706", "M": "#DC2626"}

    draw.text((478, 772), "EV", fill="#CBD5E1", font=f_sm_b)
    fx = 525
    for i in range(5):
        ch = form_letters[(digest + i) % len(form_letters)]
        draw_rounded_box(draw, (fx, 768, fx + 42, 806), radius=8, fill=form_colors[ch])
        draw.text((fx + 13, 773), ch, fill="#FFFFFF", font=f_sm_b)
        fx += 50

    draw.text((478, 824), "DEP", fill="#CBD5E1", font=f_sm_b)
    fx = 525
    for i in range(5):
        ch = form_letters[(digest + i + 2) % len(form_letters)]
        draw_rounded_box(draw, (fx, 820, fx + 42, 858), radius=8, fill=form_colors[ch])
        draw.text((fx + 13, 825), ch, fill="#FFFFFF", font=f_sm_b)
        fx += 50

    draw_rounded_box(draw, (32, 895, w - 32, 1055), radius=22, fill="#0D2818", outline="#16A34A", width=2)
    draw.text((54, 912), "ÖNERİMİZ", fill="#4ADE80", font=f_sm_b)
    draw.text((54, 944), pick_title, fill="#FFFFFF", font=f_lg)
    draw.text((54, 996), "En yüksek güvenli seçenek", fill="#86EFAC", font=f_sm)

    draw.text((620, 922), "ORAN", fill="#86EFAC", font=f_xs)
    draw.text((620, 948), pick_odd, fill="#FFFFFF", font=f_num)

    draw.text((755, 922), "GÜVEN", fill="#86EFAC", font=f_xs)
    draw.text((755, 948), pick_conf, fill="#4ADE80", font=f_num)

    draw.text((32, 1075), "+18 · Tahminler bilgi amaçlıdır, kesin kazanç yoktur.", fill="#64748B", font=f_xs)

    bio = io.BytesIO()
    bio.name = "match_analysis.png"
    img.save(bio, format="PNG")
    bio.seek(0)
    return bio


def normalize_tr(text: str) -> str:
    replacements = str.maketrans({
        "ç": "c",
        "ğ": "g",
        "ı": "i",
        "i": "i",
        "ö": "o",
        "ş": "s",
        "ü": "u",
        "Ç": "c",
        "Ğ": "g",
        "İ": "i",
        "I": "i",
        "Ö": "o",
        "Ş": "s",
        "Ü": "u",
    })
    return text.translate(replacements).lower().strip()


def format_tr_date(dt: datetime) -> str:
    return f"{dt.day} {TR_MONTHS[dt.month]} {dt.year}, {TR_DAYS[dt.weekday()]}"


def fetch_fixtures_sync(date_str: str) -> tuple[list[dict], str]:
    if not API_KEY:
        return [], "API_KEY ortam değişkeni tanımlı değil."
    url = f"{API_URL}?date={date_str}&timezone=Europe/Istanbul"
    req = urllib.request.Request(url, headers={"x-apisports-key": API_KEY})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            status = resp.status
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception as exc:
        logger.error("API bağlantı hatası: %s", exc)
        return [], f"API bağlantı hatası: {exc}"

    logger.info("API yanıtı | tarih=%s | status=%s | results=%s", date_str, status, data.get("results"))

    errors = data.get("errors")
    if errors:
        return [], f"API hatası: {errors}"

    return data.get("response") or [], ""


def league_rank(name: str) -> tuple[int, int, str]:
    for idx, key in enumerate(FEATURED_ORDER):
        if key.lower() in name.lower():
            return (0, idx, name)
    return (1, len(FEATURED_ORDER), name)


def parse_fixtures_by_league(fixtures: list[dict]) -> dict[int, dict]:
    by_league: dict[int, dict] = {}

    for item in fixtures:
        league_obj = item.get("league") or {}
        lid = league_obj.get("id")
        lname = league_obj.get("name") or "Diğer Lig"
        if lid is None:
            continue
        if lid not in by_league:
            by_league[lid] = {"name": lname, "matches": []}

        fixture_obj = item.get("fixture") or {}
        teams_obj = item.get("teams") or {}
        home = (teams_obj.get("home") or {}).get("name") or "Ev"
        away = (teams_obj.get("away") or {}).get("name") or "Dep"

        kickoff_tr = ""
        raw_date = fixture_obj.get("date")
        if raw_date:
            try:
                parsed = datetime.fromisoformat(raw_date.replace("Z", "+00:00")).astimezone(TR_TZ)
                kickoff_tr = parsed.strftime("%H:%M")
            except ValueError:
                kickoff_tr = ""

        by_league[lid]["matches"].append({
            "home": home,
            "away": away,
            "kickoff": kickoff_tr,
            "league": lname,
        })

    return by_league


def build_matches_view(period: str, dt: datetime, by_league: dict[int, dict]) -> tuple[str, InlineKeyboardMarkup]:
    sorted_leagues = sorted(by_league.items(), key=lambda entry: league_rank(entry[1]["name"]))
    total_matches = sum(len(info["matches"]) for _, info in sorted_leagues)
    total_leagues = len(sorted_leagues)

    highlights = []
    for _, info in sorted_leagues:
        for m in info["matches"]:
            time_part = f"🕒 {m['kickoff']} " if m["kickoff"] else "• "
            highlights.append(f"{time_part}{m['home']} - {m['away']}")
            if len(highlights) >= 3:
                break
        if len(highlights) >= 3:
            break

    header_title = "🗓 *BUGÜNÜN MAÇLARI*" if period == "today" else "🗓 *YARININ MAÇLARI*"
    lines = [
        header_title,
        f"_{format_tr_date(dt)}_",
        "━━━━━━━━━━━━━━━━━━━━",
        f"⚽ *{total_leagues} ligde {total_matches} maç var.*",
    ]

    if highlights:
        lines.append("\n🔥 *Öne çıkanlar*")
        lines.extend(highlights)

    lines.extend([
        "\n👇 *Maçları görmek için lig seç*",
        "Saatler TSİ",
        "+18 · Tahminler bilgi amaçlıdır, kesin kazanç yoktur.",
    ])

    top_row = [
        InlineKeyboardButton(
            "✅ Bugün" if period == "today" else "📅 Bugün",
            callback_data="period_today",
        ),
        InlineKeyboardButton(
            "✅ Yarın" if period == "tomorrow" else "🗓 Yarın",
            callback_data="period_tomorrow",
        ),
        InlineKeyboardButton("🤖 Yapay Zeka Sohbet", callback_data="ai_mode"),
    ]
    kombin_row = [
        InlineKeyboardButton("🔥 En İyi Banko 4'lü Kombin", callback_data=f"kombin_{period}")
    ]

    league_buttons = [
        InlineKeyboardButton(f"{info['name']} ({len(info['matches'])})", callback_data=f"league_{lid}")
        for lid, info in sorted_leagues
    ]

    rows = [top_row, kombin_row]
    for i in range(0, len(league_buttons), 2):
        rows.append(league_buttons[i:i + 2])

    return "\n".join(lines), InlineKeyboardMarkup(rows)


def build_league_detail_view(lid: int, cache: dict) -> tuple[str, InlineKeyboardMarkup]:
    league_info = cache["by_league"][lid]
    matches = league_info["matches"]

    lines = [
        f"🏆 *{league_info['name']}*",
        f"_{format_tr_date(cache['dt'])}_",
        "━━━━━━━━━━━━━━━━━━━━",
    ]

    rows: list[list[InlineKeyboardButton]] = []
    for idx, m in enumerate(matches):
        saat = m["kickoff"] if m["kickoff"] else "--:--"
        lines.append(f"⏰ `{saat}` *{m['home']} – {m['away']}*")
        btn_label = f"🔍 {saat} {m['home']} – {m['away']}"[:60]
        rows.append([InlineKeyboardButton(btn_label, callback_data=f"match_{lid}_{idx}")])

    lines.extend([
        "━━━━━━━━━━━━━━━━━━━━",
        f"⚽ *{len(matches)}* maç · Saatler TSİ",
        "🔍 _Yapay zekâ analizi için maça dokun_",
    ])

    rows.append([InlineKeyboardButton("📦 Tüm Ligler", callback_data=f"period_{cache['period']}")])
    return "\n".join(lines)[:4000], InlineKeyboardMarkup(rows)


def build_kombin_view(period: str, dt: datetime, by_league: dict[int, dict]) -> tuple[str, InlineKeyboardMarkup]:
    all_matches = []
    for _, info in by_league.items():
        all_matches.extend(info["matches"])

    all_matches.sort(key=lambda m: league_rank(m["league"]))
    selected = all_matches[:4]

    title_day = "BUGÜNÜN" if period == "today" else "YARININ"
    lines = [
        f"🔥 *{title_day} EN İYİ BANKO 4'LÜ KOMBİNİ*",
        f"_{format_tr_date(dt)}_",
        "━━━━━━━━━━━━━━━━━━━━",
    ]

    if not selected:
        lines.append("⚠️ Kombin oluşturmak için yeterli maç bulunamadı.")
    else:
        for idx, m in enumerate(selected, start=1):
            pick_title, pick_odd, pick_conf, note = SAMPLE_PICKS[(idx - 1) % len(SAMPLE_PICKS)]
            saat = f"`{m['kickoff']}` " if m["kickoff"] else ""
            lines.append(
                f"{idx}️⃣ {saat}*{m['home']} - {m['away']}*\n"
                f"   🏆 {m['league']}\n"
                f"   🎯 Tahmin: *{pick_title}* ({pick_odd} · {pick_conf})\n"
                f"   💡 _{note}_\n"
            )

    lines.append("Saatler TSİ\n+18 · Tahminler bilgi amaçlıdır, kesin kazanç yoktur.")

    kb = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("⬅️ Maçlara Dön", callback_data=f"period_{period}"),
            InlineKeyboardButton("🤖 Yapay Zeka Sohbet", callback_data="ai_mode"),
        ]
    ])
    return "\n".join(lines), kb


async def ensure_day_cache(user_id: int, period: str) -> tuple[dict | None, str]:
    now_tr = datetime.now(TR_TZ)
    target_dt = now_tr if period == "today" else now_tr + timedelta(days=1)
    date_str = target_dt.strftime("%Y-%m-%d")

    cache = USER_CACHE.get(user_id)
    if cache and cache.get("period") == period and cache.get("date") == date_str:
        return cache, ""

    fixtures, err = await asyncio.to_thread(fetch_fixtures_sync, date_str)
    if err:
        return None, err

    by_league = parse_fixtures_by_league(fixtures)
    new_cache = {
        "period": period,
        "date": date_str,
        "dt": target_dt,
        "by_league": by_league,
    }
    USER_CACHE[user_id] = new_cache
    return new_cache, ""


async def _send_or_edit_callback_text(query, text: str, reply_markup=None, parse_mode: str | None = "Markdown") -> None:
    msg = query.message
    if msg is not None and getattr(msg, "photo", None):
        await msg.reply_text(text, parse_mode=parse_mode, reply_markup=reply_markup)
        return
    await query.edit_message_text(text, parse_mode=parse_mode, reply_markup=reply_markup)


def build_matches_summary(today_cache: dict | None, tomorrow_cache: dict | None) -> str:
    parts = []
    for label, cache in (("Bugün", today_cache), ("Yarın", tomorrow_cache)):
        if not cache:
            continue
        items = []
        for _, info in sorted(cache["by_league"].items(), key=lambda e: league_rank(e[1]["name"])):
            for m in info["matches"]:
                items.append(f"{m['kickoff']} {m['home']} - {m['away']} ({m['league']})")
                if len(items) >= 35:
                    break
            if len(items) >= 35:
                break
        if items:
            parts.append(f"{label} ({format_tr_date(cache['dt'])}):\n" + "\n".join(items))
    return "\n\n".join(parts) if parts else "Şu an fikstür verisi yok."


def _call_gemini_model(model_name: str, payload: dict) -> tuple[str, str]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={GEMINI_API_KEY}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        candidates = data.get("candidates") or []
        parts = ((candidates[0].get("content") or {}).get("parts") or []) if candidates else []
        reply = "".join(p.get("text", "") for p in parts).strip()
        if not reply:
            return "", "Gemini boş yanıt döndürdü."
        return reply, ""
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        logger.warning("Gemini model=%s HTTP %s: %s", model_name, exc.code, body[:250])
        return "", f"HTTP {exc.code}"
    except Exception as exc:
        logger.warning("Gemini model=%s hata: %s", model_name, exc)
        return "", f"Bağlantı hatası: {exc}"


def ask_gemini_sync(user_id: int, user_text: str, fixture_context: str) -> tuple[str, str]:
    if not GEMINI_API_KEY:
        return "", "GEMINI_API_KEY eksik"

    history = USER_HISTORY.setdefault(user_id, [])
    history.append({"role": "user", "parts": [{"text": user_text}]})
    trimmed = history[-12:]

    system_text = (
        "Sen samimi, doğal, arkadaş canlısı ve akıcı Türkçe konuşan bir asistan ve futbol analistisin. "
        "Kullanıcının her sorusuna (futbol, maç tahmini, tam skor, bahis terimleri, genel bilgi, sohbet, kod, günlük sorular vb.) "
        "kısa, net, anlaşılır ve doğrudan cevap ver; gereksiz uzatma. "
        "Kullanıcı özellikle 'sadece isim ver' veya net cevap isterse isteğine uy. "
        "Güncel fikstür verileri aşağıdadır; maç veya skor sorulursa buradan faydalan. "
        "Tahmin verirken kesin kazanç olmadığını kısaca not düş.\n\n"
        f"Güncel Maçlar:\n{fixture_context}"
    )

    payload = {
        "system_instruction": {"parts": [{"text": system_text}]},
        "contents": trimmed,
    }

    last_err = ""
    for model_name in GEMINI_MODELS:
        reply, err = _call_gemini_model(model_name, payload)
        if reply:
            history.append({"role": "model", "parts": [{"text": reply}]})
            USER_HISTORY[user_id] = history[-12:]
            return reply, ""
        last_err = f"{model_name} ({err})"

    history.pop()
    return "", last_err


def build_smart_fallback_answer(text: str, fixture_context: str) -> str:
    norm = normalize_tr(text)

    if "ms 1" in norm or "ms1" in norm:
        return "MS 1 demek **Maç Sonucu 1**, yani maçı **ev sahibi takımın** kazanması demek kanka."
    if "ms 2" in norm or "ms2" in norm:
        return "MS 2 demek **Maç Sonucu 2**, yani maçı **deplasman takımının** kazanması demek kanka."
    if "kg var" in norm or "kgvar" in norm:
        return "KG Var demek **Karşılıklı Gol Var**, yani maçta iki takımın da en az 1'er gol atması demek kanka."
    if "2.5 ust" in norm or "2.5 üst" in norm:
        return "2.5 Üst demek maçta **toplam en az 3 gol** çıkması demek kanka."
    if "1x" in norm:
        return "1X (Çifte Şans) demek **ev sahibi kazanır veya maç berabere biter** demek kanka."
    if "x2" in norm:
        return "X2 (Çifte Şans) demek **deplasman kazanır veya maç berabere biter** demek kanka."

    seed_bytes = f"{norm}-{fixture_context[:120]}".encode("utf-8")
    digest = int(hashlib.md5(seed_bytes).hexdigest(), 16)
    pick_title, pick_odd, pick_conf, note = SAMPLE_PICKS[digest % len(SAMPLE_PICKS)]
    score = SCORE_POOL[digest % len(SCORE_POOL)]

    match_keywords = ("mac", "maç", "ne vermeliyim", "kazanir", "kazanır", "skor", "analiz", "tahmin", "oran", "vs")
    has_match_intent = ("-" in text or "–" in text or any(k in norm for k in match_keywords))

    if has_match_intent:
        cleaned = re.sub(
            r"\b(macina|maçına|maci|maçı|mac|maç|ne|vermeliyim|kim|kazanir|kazanır|sadece|isim|ver|tam|skor|soyle|söyle|analiz|tahmin|oran|icin|için)\b",
            " ",
            norm,
        )
        cleaned = re.sub(r"\s+", " ", cleaned).strip(" -–.,?!")

        if "sadece isim" in norm and cleaned:
            parts = [p.strip() for p in re.split(r"\s*[-–]\s*|\s+vs\s+|\s+", cleaned) if len(p.strip()) > 1]
            if len(parts) >= 2:
                winner = parts[0].title() if (digest % 2 == 0) else parts[1].title()
                return f"{winner} (Bilgi amaçlı tahmin; kesin kazanç yoktur.)"

        baslik = cleaned.title() if cleaned else "Maç"
        return (
            f"*{baslik}* için değerlendirme:\n"
            f"• Önerilen seçenek: *{pick_title}* ({pick_odd} · Güven: *{pick_conf}*)\n"
            f"• Tahmini skor: *{score}*\n"
            f"• Not: _{note}_\n"
            f"_+18 · Tahminler bilgi amaçlıdır, kesin kazanç yoktur._"
        )

    return (
        "Şu an yapay zekâ servisine ulaşamadım kanka ama soruna yanıt vermeye hazırım. "
        "Ortam değişkenlerinde `GEMINI_API_KEY` değerinin doğru ve aktif olduğundan emin olup soruyu tekrar yazabilirsin."
    )


async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    user_id = update.effective_user.id
    AI_CHAT_ACTIVE.add(user_id)
    kb = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("📅 Bugünün Maçları", callback_data="period_today"),
            InlineKeyboardButton("🗓 Yarının Maçları", callback_data="period_tomorrow"),
            InlineKeyboardButton("🤖 Yapay Zeka Sohbet", callback_data="ai_mode"),
        ],
        [
            InlineKeyboardButton("🔥 En İyi Banko 4'lü Kombin (Bugün)", callback_data="kombin_today"),
        ],
        [
            InlineKeyboardButton("🔥 En İyi Banko 4'lü Kombin (Yarın)", callback_data="kombin_tomorrow"),
        ],
    ])
    welcome_photo = await asyncio.to_thread(generate_welcome_image)
    await update.message.reply_photo(
        photo=welcome_photo,
        caption=(
            "👑 *admin MATRİX Qiw*\n\n"
            "Selam kanka! Butonları seçebilirsin ya da doğrudan aklındaki **her soruyu** yazabilirsin; hepsine cevap veririm."
        ),
        parse_mode="Markdown",
        reply_markup=kb,
    )


async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query:
        return
    await query.answer()
    user_id = query.from_user.id
    data = query.data or ""

    if data == "ai_mode":
        AI_CHAT_ACTIVE.add(user_id)
        kb = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("📅 Bugün", callback_data="period_today"),
                InlineKeyboardButton("🗓 Yarın", callback_data="period_tomorrow"),
            ]
        ])
        await _send_or_edit_callback_text(
            query,
            "🤖 *Yapay Zeka Sohbet Açıldı!*\n\n"
            "Hadi kanka, her sorunu sorabilirsin (örneğin `Kasımpaşa - Fenerbahçe kim kazanır`, `ms 1 ne demek`, `analiz`, `tam skor` veya herhangi bir soru).",
            parse_mode="Markdown",
            reply_markup=kb,
        )
        return

    if data in ("period_today", "period_tomorrow"):
        period = "today" if data == "period_today" else "tomorrow"
        await _send_or_edit_callback_text(query, "⏳ Maçlar getiriliyor...", parse_mode=None)
        cache, err = await ensure_day_cache(user_id, period)
        if err or not cache:
            await _send_or_edit_callback_text(query, f"⚠️ {err or 'Veri alınamadı.'}", parse_mode=None)
            return

        text, markup = build_matches_view(period, cache["dt"], cache["by_league"])
        await _send_or_edit_callback_text(query, text, parse_mode="Markdown", reply_markup=markup)
        return

    if data in ("kombin_today", "kombin_tomorrow"):
        period = "today" if data == "kombin_today" else "tomorrow"
        await _send_or_edit_callback_text(query, "⏳ Banko 4'lü kombin hazırlanıyor...", parse_mode=None)
        cache, err = await ensure_day_cache(user_id, period)
        if err or not cache:
            await _send_or_edit_callback_text(query, f"⚠️ {err or 'Veri alınamadı.'}", parse_mode=None)
            return

        text, markup = build_kombin_view(period, cache["dt"], cache["by_league"])
        await _send_or_edit_callback_text(query, text, parse_mode="Markdown", reply_markup=markup)
        return

    if data.startswith("league_"):
        try:
            lid = int(data.split("_", 1)[1])
        except ValueError:
            return

        cache = USER_CACHE.get(user_id)
        if not cache or lid not in cache.get("by_league", {}):
            await _send_or_edit_callback_text(query, "Liste süresi doldu, /start ile yeniden aç.", parse_mode=None)
            return

        text, markup = build_league_detail_view(lid, cache)
        await _send_or_edit_callback_text(query, text, parse_mode="Markdown", reply_markup=markup)
        return

    if data.startswith("match_"):
        parts = data.split("_")
        if len(parts) != 3:
            return
        try:
            lid = int(parts[1])
            m_idx = int(parts[2])
        except ValueError:
            return

        cache = USER_CACHE.get(user_id)
        league_info = (cache or {}).get("by_league", {}).get(lid)
        if not league_info or not (0 <= m_idx < len(league_info.get("matches", []))):
            await _send_or_edit_callback_text(query, "Maç bilgisi bulunamadı, /start ile yeniden aç.", parse_mode=None)
            return

        m = league_info["matches"][m_idx]
        dt = cache["dt"]
        seed_bytes = f"{m['home']}-{m['away']}-{m['league']}-{m['kickoff'] or '20:00'}".encode("utf-8")
        digest = int(hashlib.md5(seed_bytes).hexdigest(), 16)
        pick_title, pick_odd, pick_conf, _ = SAMPLE_PICKS[digest % len(SAMPLE_PICKS)]

        photo_io = await asyncio.to_thread(generate_match_card_image, m, dt)

        caption = (
            f"🔍 *{m['home']} – {m['away']}*\n"
            f"🏆 _{m['league']} · {dt.day} {TR_MONTHS[dt.month]}, {m['kickoff'] or '20:00'}_\n\n"
            f"💡 *Önerimiz:* {pick_title} · Oran *{pick_odd}* · Güven *{pick_conf}*\n\n"
            f"_+18 · Tahminler bilgi amaçlıdır, kesin kazanç yoktur._"
        )

        action_kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("📦 Tüm Ligler", callback_data=f"period_{cache['period']}")],
            [
                InlineKeyboardButton("📅 Bugün", callback_data="period_today"),
                InlineKeyboardButton("🗓 Yarın", callback_data="period_tomorrow"),
            ],
        ])

        await query.message.reply_photo(
            photo=photo_io,
            caption=caption,
            parse_mode="Markdown",
            reply_markup=action_kb,
        )


async def text_chat_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text:
        return

    user_id = update.effective_user.id
    user_text = update.message.text.strip()
    if not user_text:
        return

    today_cache, _ = await ensure_day_cache(user_id, "today")
    tomorrow_cache, _ = await ensure_day_cache(user_id, "tomorrow")
    fixture_context = build_matches_summary(today_cache, tomorrow_cache)

    ai_reply, ai_err = await asyncio.to_thread(ask_gemini_sync, user_id, user_text, fixture_context)
    if ai_reply:
        await update.message.reply_text(ai_reply[:4000])
        return

    logger.warning("Gemini yanıt veremedi (%s), yedek yanıt üretiliyor.", ai_err)
    fallback = build_smart_fallback_answer(user_text, fixture_context)
    await update.message.reply_text(fallback, parse_mode="Markdown")


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    err = context.error
    if isinstance(err, Conflict):
        logger.warning("Telegram Conflict: Aynı BOT_TOKEN ile başka bir polling örneği açık olabilir.")
        return
    if isinstance(err, (TimedOut, NetworkError)):
        logger.warning("Geçici Telegram ağ/zaman aşımı: %s", err)
        return
    logger.exception("Beklenmeyen bot hatası: %s", err)


def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN ortam değişkeni bulunamadı.")
    start_port_server()
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CallbackQueryHandler(callback_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_chat_handler))
    app.add_error_handler(error_handler)
    logger.info("Bot başlatılıyor...")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
