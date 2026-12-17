import asyncio
import io
import logging
import os
import sys
import threading
import time
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from zoneinfo import ZoneInfo

import requests
from PIL import Image, ImageDraw, ImageFont
from telegram import KeyboardButton, ReplyKeyboardMarkup, Update
from telegram.error import Conflict, NetworkError, RetryAfter, TelegramError
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

# ---------------------------------------------------------------------------
# Loglama Ayarları
# ---------------------------------------------------------------------------
logging.basicConfig(
    format="%(asctime)s - %(levelname)s - [%(name)s] - %(message)s",
    level=logging.INFO,
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("MATRIXX_bOT")

# ---------------------------------------------------------------------------
# Kimlik Bilgileri ve Ayarlar
# ---------------------------------------------------------------------------
BOT_TOKEN = (
    os.getenv("BOT_TOKEN") or "9230014332:AAHpCD1Xw3gznjKqQhc2BnjkenhumKRPBGI"
).strip()
API_KEY = (
    os.getenv("API_KEY") or "d19dc5dab247f5746c0947693a4378f2"
).strip()
GEMINI_API_KEY = (
    os.getenv("GEMINI_API_KEY") or "AQ.Ab8RN6IlepQabMICPQ7wqDm-3k7sT4ry65qf8QkwDEoIyM_fxA"
).strip()
PORT = int(os.getenv("PORT", "10000"))

TZ_ISTANBUL = ZoneInfo("Europe/Istanbul")
START_TIME = time.time()

# Buton Metinleri
BTN_BUGUN = "📅 Bugünün Maçları"
BTN_YARIN = "📅 Yarının Maçları"
BTN_AI = "🤖 Yapay Zeka Sohbet"
BTN_KOMBIN_BUGUN = "🔥 En İyi Banko 4'lü Kombin (Bugün)"
BTN_KOMBIN_YARIN = "🔥 En İyi Banko 4'lü Kombin (Yarın)"

MAIN_KEYBOARD = ReplyKeyboardMarkup(
    [
        [
            KeyboardButton(BTN_BUGUN),
            KeyboardButton(BTN_YARIN),
            KeyboardButton(BTN_AI),
        ],
        [KeyboardButton(BTN_KOMBIN_BUGUN)],
        [KeyboardButton(BTN_KOMBIN_YARIN)],
    ],
    resize_keyboard=True,
)


# ---------------------------------------------------------------------------
# Arka Plan HTTP Sunucusu (Port Canlı Tutma)
# ---------------------------------------------------------------------------
class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        uptime_sec = int(time.time() - START_TIME)
        body = f"OK | MATRİXX_bOT alive | uptime={uptime_sec}s".encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_HEAD(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()

    def log_message(self, format, *args):
        return


def keep_port_server_alive():
    while True:
        try:
            server = HTTPServer(("0.0.0.0", PORT), HealthHandler)
            logger.info("HTTP sunucusu aktif | 0.0.0.0:%s", PORT)
            server.serve_forever()
        except Exception as exc:
            logger.error("HTTP sunucu hatası: %s — 3 sn sonra yeniden açılıyor...", exc)
            time.sleep(3)


def start_background_services():
    threading.Thread(target=keep_port_server_alive, name="KeepAliveHTTP", daemon=True).start()


# ---------------------------------------------------------------------------
# Hoş Geldin Kartı Görseli Oluşturucu
# ---------------------------------------------------------------------------
def _load_font(size: int, bold: bool = False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def build_welcome_banner(user_name: str) -> bytes:
    """Ekran görüntüsündeki MATRİXX_bOT hoş geldin kartını PNG olarak üretir."""
    w, h = 900, 500
    img = Image.new("RGB", (w, h), "#040914")
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle([18, 18, w - 18, h - 18], radius=24, outline="#16325c", width=3)

    font_header = _load_font(20, bold=True)
    font_sub = _load_font(18, bold=False)
    font_greet = _load_font(26, bold=True)
    font_admin = _load_font(44, bold=True)
    font_box_title = _load_font(20, bold=True)
    font_box_desc = _load_font(21, bold=False)

    draw.text((48, 42), "MATRİXX_bOT", fill="#38bdf8", font=font_header)
    draw.text((710, 42), "@matrixxx_bot", fill="#64748b", font=font_sub)

    draw.rounded_rectangle(
        [48, 86, w - 48, 255],
        radius=16,
        fill="#052e16",
        outline="#22c55e",
        width=4,
    )
    draw.text((76, 108), "HOŞ GELDİN KANKA", fill="#4ade80", font=font_greet)

    clean_admin = (user_name or "admin MATRİX Qiw").strip()
    if not clean_admin.lower().startswith("admin"):
        clean_admin = f"admin {clean_admin}"
    draw.text((76, 162), clean_admin[:32], fill="#ffffff", font=font_admin)

    draw.rounded_rectangle(
        [48, 282, 436, 442],
        radius=16,
        fill="#071326",
        outline="#1e3a5f",
        width=2,
    )
    draw.text((68, 304), "MAÇ & ANALİZ", fill="#38bdf8", font=font_box_title)
    draw.text((68, 355), "Bugün · Yarın · Kombin", fill="#f8fafc", font=font_box_desc)

    draw.rounded_rectangle(
        [464, 282, w - 48, 442],
        radius=16,
        fill="#1f1605",
        outline="#78350f",
        width=2,
    )
    draw.text((484, 304), "YAPAY ZEKA", fill="#fbbf24", font=font_box_title)
    draw.text((484, 355), "Her Soruya Yanıt", fill="#f8fafc", font=font_box_desc)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# API-Football ve Gemini Yardımcıları
# ---------------------------------------------------------------------------
def _date_str(offset_days: int = 0) -> str:
    dt = datetime.now(TZ_ISTANBUL) + timedelta(days=offset_days)
    return dt.strftime("%Y-%m-%d")


def fetch_fixtures_by_date(date_str: str) -> tuple[list[dict], str | None]:
    if not API_KEY:
        return [], "API_KEY tanımlı değil."

    url = f"https://v3.football.api-sports.io/fixtures?date={date_str}"
    headers = {"x-apisports-key": API_KEY}

    try:
        resp = requests.get(url, headers=headers, timeout=25)
        resp.raise_for_status()
        data = resp.json()

        errors = data.get("errors")
        if errors:
            if isinstance(errors, dict) and errors.get("requests"):
                return (
                    [],
                    "⚠️ API hatası: {'requests': '"
                    + str(errors["requests"])
                    + "', Go to https://dashboard.api-football.com to upgrade your plan.}",
                )
            return [], f"⚠️ API hatası: {errors}"

        return data.get("response", []), None
    except Exception as exc:
        logger.error("API-Football hatası (%s): %s", date_str, exc)
        return [], f"⚠️ API hatası: {exc}"


def format_fixtures_list(fixtures: list[dict], title: str) -> str:
    if not fixtures:
        return f"📭 {title} için maç kaydı bulunamadı."

    lines = [f"⚽ {title} ({len(fixtures)} maç)\n"]
    for item in fixtures[:25]:
        league = item.get("league", {}).get("name", "Lig")
        country = item.get("league", {}).get("country", "")
        home = item.get("teams", {}).get("home", {}).get("name", "Ev")
        away = item.get("teams", {}).get("away", {}).get("name", "Deplasman")
        status_short = item.get("fixture", {}).get("status", {}).get("short", "")
        gh = item.get("goals", {}).get("home")
        ga = item.get("goals", {}).get("away")

        ts = item.get("fixture", {}).get("timestamp")
        saat_str = ""
        if ts:
            saat_str = datetime.fromtimestamp(ts, TZ_ISTANBUL).strftime("%H:%M")

        if gh is not None and ga is not None:
            durum = f"{gh}-{ga} ({status_short})"
        else:
            durum = saat_str or status_short

        lig_etiket = f"{country} - {league}".strip(" -")
        lines.append(f"• [{lig_etiket}] {home} vs {away} — {durum}")

    if len(fixtures) > 25:
        lines.append(f"\n...ve {len(fixtures) - 25} maç daha.")
    return "\n".join(lines)


def ask_gemini(prompt: str, system_instruction: str | None = None) -> str:
    if not GEMINI_API_KEY:
        return "GEMINI_API_KEY tanımlı değil."

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
    )
    payload: dict = {
        "contents": [{"parts": [{"text": prompt}]}],
    }
    if system_instruction:
        payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}

    last_err = None
    for attempt in range(1, 4):
        try:
            resp = requests.post(url, json=payload, timeout=35)
            resp.raise_for_status()
            data = resp.json()
            candidates = data.get("candidates", [])
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                texts = [p.get("text", "") for p in parts if "text" in p]
                joined = "\n".join(texts).strip()
                if joined:
                    return joined
            return "Gemini'den boş yanıt döndü."
        except Exception as exc:
            last_err = exc
            logger.warning("Gemini API deneme %s/3 hatası: %s", attempt, exc)
            time.sleep(attempt * 1.5)

    return f"⚠️ Yapay zeka yanıt veremedi: {last_err}"


def build_kombin_text(day_label: str, date_str: str) -> str:
    fixtures, err = fetch_fixtures_by_date(date_str)
    if err:
        return err

    if fixtures:
        sample_lines = []
        for item in fixtures[:35]:
            lig = item.get("league", {}).get("name", "Lig")
            home = item.get("teams", {}).get("home", {}).get("name", "Ev")
            away = item.get("teams", {}).get("away", {}).get("name", "Deplasman")
            sample_lines.append(f"- [{lig}] {home} vs {away}")
        mac_havuzu = "\n".join(sample_lines)
        prompt = (
            f"{day_label} ({date_str}) maç listesinden en mantıklı 4 maç seçerek "
            f"'En İyi 4'lü Kombin' önerisi hazırla. Her maç için lig, takımlar, öne çıkan "
            f"tercih (ör. MS 1 / KG Var / 1.5 Üst / 2.5 Üst) ve kısa analiz yaz. "
            f"Sonunda *(Unutma, tahminler her zaman risk içerir, kesin kazanç yoktur.)* notu ekle.\n\n"
            f"Maç Listesi:\n{mac_havuzu}"
        )
    else:
        prompt = (
            f"{day_label} ({date_str}) için API maç listesi boş döndü. Genel futbol bilgine "
            f"dayanarak 4 maçlık örnek analiz/kombin formatı sun ve maç tarihini/programını "
            f"mutlaka kontrol etmesi gerektiğini belirt. Sonunda *(Unutma, tahminler her zaman "
            f"risk içerir, kesin kazanç yoktur.)* notu ekle."
        )

    return ask_gemini(
        prompt,
        system_instruction="Sen samimi, anlaşılır ve analitik bir futbol asistanısın. Türkçe yanıt ver.",
    )


# ---------------------------------------------------------------------------
# Telegram Komut ve Mesaj İşleyicileri
# ---------------------------------------------------------------------------
async def send_long_message(update: Update, text: str, reply_markup=None):
    if not update.message:
        return
    clean = text if text else "Boş yanıt."
    for idx in range(0, len(clean), 4000):
        part = clean[idx : idx + 4000]
        mk = reply_markup if idx == 0 else None
        try:
            await update.message.reply_text(part, reply_markup=mk)
        except RetryAfter as exc:
            await asyncio.sleep(exc.retry_after + 1)
            await update.message.reply_text(part, reply_markup=mk)
        except TelegramError as exc:
            logger.error("Mesaj gönderme hatası: %s", exc)


async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return
    context.user_data["ai_mode"] = False
    user = update.effective_user
    display_name = (
        user.full_name
        if user and user.full_name
        else "admin MATRİX Qiw"
    )

    try:
        banner_bytes = await asyncio.to_thread(build_welcome_banner, display_name)
        await update.message.reply_photo(
            photo=io.BytesIO(banner_bytes),
            caption=(
                f"👑 {display_name}\n\n"
                "Selam kanka! Butonları seçebilirsin ya da doğrudan "
                "aklındaki her soruyu yazabilirsin; hepsine cevap veririm."
            ),
            reply_markup=MAIN_KEYBOARD,
        )
    except Exception as exc:
        logger.warning("Hoş geldin kartı gönderilemedi, metinle devam ediliyor: %s", exc)
        await update.message.reply_text(
            f"👑 {display_name}\n\n"
            "Selam kanka! Butonları seçebilirsin ya da doğrudan "
            "aklındaki her soruyu yazabilirsin; hepsine cevap veririm.",
            reply_markup=MAIN_KEYBOARD,
        )


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    text = update.message.text.strip()

    if text == BTN_BUGUN:
        context.user_data["ai_mode"] = False
        await update.message.reply_text("⏳ Maçlar getiriliyor...", reply_markup=MAIN_KEYBOARD)
        fixtures, err = await asyncio.to_thread(fetch_fixtures_by_date, _date_str(0))
        msg = err if err else format_fixtures_list(fixtures, f"Bugünün Maçları ({_date_str(0)})")
        await send_long_message(update, msg, reply_markup=MAIN_KEYBOARD)
        return

    if text == BTN_YARIN:
        context.user_data["ai_mode"] = False
        await update.message.reply_text("⏳ Maçlar getiriliyor...", reply_markup=MAIN_KEYBOARD)
        fixtures, err = await asyncio.to_thread(fetch_fixtures_by_date, _date_str(1))
        msg = err if err else format_fixtures_list(fixtures, f"Yarının Maçları ({_date_str(1)})")
        await send_long_message(update, msg, reply_markup=MAIN_KEYBOARD)
        return

    if text == BTN_AI:
        context.user_data["ai_mode"] = True
        await update.message.reply_text(
            "🤖 Yapay Zeka Sohbet Açıldı!\n"
            "Aklındaki soruyu, maç analizini veya istediğin konuyu yazabilirsin.",
            reply_markup=MAIN_KEYBOARD,
        )
        return

    if text == BTN_KOMBIN_BUGUN:
        context.user_data["ai_mode"] = False
        await update.message.reply_text(
            "🔥 Bugün için en iyi 4'lü kombin hazırlanıyor...",
            reply_markup=MAIN_KEYBOARD,
        )
        kombin_msg = await asyncio.to_thread(build_kombin_text, "Bugün", _date_str(0))
        await send_long_message(update, kombin_msg, reply_markup=MAIN_KEYBOARD)
        return

    if text == BTN_KOMBIN_YARIN:
        context.user_data["ai_mode"] = False
        await update.message.reply_text(
            "🔥 Yarın için en iyi 4'lü kombin hazırlanıyor...",
            reply_markup=MAIN_KEYBOARD,
        )
        kombin_msg = await asyncio.to_thread(build_kombin_text, "Yarın", _date_str(1))
        await send_long_message(update, kombin_msg, reply_markup=MAIN_KEYBOARD)
        return

    reply = await asyncio.to_thread(
        ask_gemini,
        text,
        "Sen MATRİXX_bOT yapay zeka asistanısın. Samimi, net ve yardımcı bir dille Türkçe cevap ver.",
    )
    await send_long_message(update, reply, reply_markup=MAIN_KEYBOARD)


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    err = context.error
    if isinstance(err, Conflict):
        logger.warning("Conflict hatası: %s", err)
    elif isinstance(err, RetryAfter):
        logger.warning("Rate limit (%ss): %s", err.retry_after, err)
    elif isinstance(err, NetworkError):
        logger.warning("Ağ hatası: %s", err)
    else:
        logger.error("İşlenmeyen hata: %s", err, exc_info=err)


# ---------------------------------------------------------------------------
# Kapanmaya Dayanıklı Ana Döngü (Her Turda Temiz Event Loop)
# ---------------------------------------------------------------------------
def run_bot_forever():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN bulunamadı!")

    start_background_services()

    delay = 3
    while True:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            logger.info("MATRİXX_bOT başlatılıyor...")
            app = (
                ApplicationBuilder()
                .token(BOT_TOKEN)
                .connect_timeout(30.0)
                .read_timeout(30.0)
                .write_timeout(30.0)
                .pool_timeout(30.0)
                .build()
            )

            app.add_handler(CommandHandler("start", start_cmd))
            app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
            app.add_error_handler(error_handler)

            logger.info("Polling başlatıldı — bot açık tutuluyor.")
            app.run_polling(
                drop_pending_updates=True,
                allowed_updates=Update.ALL_TYPES,
                stop_signals=None,
            )
            logger.warning("Polling durdu; %s sn sonra yeniden başlatılacak.", delay)
        except Conflict as exc:
            logger.warning("Başka bir örnek çalışıyor olabilir (%s); %s sn bekleniyor...", exc, delay)
        except KeyboardInterrupt:
            logger.info("Kullanıcı tarafından durduruldu.")
            break
        except Exception as exc:
            logger.error("Ana döngü hatası: %s — %s sn sonra yeniden açılıyor...", exc, delay, exc_info=exc)
        finally:
            try:
                if not loop.is_closed():
                    loop.close()
            except Exception:
                pass

        time.sleep(delay)
        delay = min(delay * 2, 30)


if __name__ == "__main__":
    run_bot_forever()
