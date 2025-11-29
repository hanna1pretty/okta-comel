# -*- coding: utf-8 -*-
import logging
import asyncio
import qrcode
import yt_dlp
import uuid
import io
import urllib.parse # Dipakai AI & Image
from urllib.parse import unquote # <--- WAJIB ADA (Dipakai Stripe Scraper)
import datetime
import pytz
import time
import random
import string
import json
import html
import re # Dipakai Regex Stripe & Auto Download
import os
import platform
import shutil
import psutil

# Library Tambahan (Pastikan sudah pip install)
import requests
import httpx
import aiosqlite
from faker import Faker
from gtts import gTTS
from deep_translator import GoogleTranslator

# Library Telegram
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputFile, KeyboardButton, ReplyKeyboardMarkup
from telegram.constants import ParseMode, ChatAction
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
from telegram.error import NetworkError, BadRequest, TimedOut

# ==========================================
# ⚙️ ULTRA GOD MODE CONFIGURATION
# ==========================================
TOKEN = "6127321003:AAF_g0PXIWwsh_8g4dXMNZhsk9A1Z-usC9Y"
WEATHER_API_KEY = "c2a64fe71e06c865654270e464852fea"
OWNER_ID = 1147719329
DB_NAME = "bot_ultra.db"
GUERRILLA_SESSIONS = {} 
QRIS_IMAGE = "https://i.ibb.co.com/5ggXCz6L/IMG-20251116-WA0003.jpg"

# API ENDPOINTS
BASE_URL = "https://api.openweathermap.org/data/2.5"
BMKG_URL = "https://data.bmkg.go.id/DataMKG/TEWS/autogempa.json"
ANIME_API = "https://api.jikan.moe/v4/anime"
COBALT_API = "https://co.wuk.sh/api/json"
BIN_API = "https://bins.antipublic.cc/bins"

TZ = pytz.timezone("Asia/Jakarta")
START_TIME = time.time()
logging.basicConfig(format='%(asctime)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

# ==========================================
# 🚀 NETWORK & DB ENGINE
# ==========================================
async def fetch_json(url, method="GET", payload=None, headers=None):
    async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
        try:
            if method == "GET": resp = await client.get(url, headers=headers)
            else: resp = await client.post(url, json=payload, headers=headers)
            return resp.json()
        except: return None

async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        # Tabel standar
        await db.execute('CREATE TABLE IF NOT EXISTS subscribers (user_id INTEGER PRIMARY KEY)')
        await db.execute('CREATE TABLE IF NOT EXISTS media_cache (url TEXT PRIMARY KEY, file_id TEXT, media_type TEXT, timestamp REAL)')
        await db.execute('CREATE TABLE IF NOT EXISTS premium_users (user_id INTEGER PRIMARY KEY)')
        
        # 👇 TABEL BARU: NOTIFIKASI SHOLAT 👇
        await db.execute('CREATE TABLE IF NOT EXISTS prayer_subs (chat_id INTEGER PRIMARY KEY, city TEXT)')
        
        await db.commit()

async def add_subscriber(user_id):
    async with aiosqlite.connect(DB_NAME) as db:
        try:
            await db.execute("INSERT INTO subscribers (user_id) VALUES (?)", (user_id,))
            await db.commit()
            return True
        except: return False

async def remove_subscriber(user_id):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM subscribers WHERE user_id=?", (user_id,))
        await db.commit()
        return True

async def get_subscribers():
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT user_id FROM subscribers") as cursor:
            rows = await cursor.fetchall()
            return [row[0] for row in rows]

async def get_cached_media(url):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM media_cache WHERE timestamp < ?", (time.time() - 604800,))
        await db.commit()
        async with db.execute("SELECT file_id, media_type FROM media_cache WHERE url=?", (url,)) as c:
            return await c.fetchone()

async def save_media_cache(url, file_id, media_type="video"):
    async with aiosqlite.connect(DB_NAME) as db:
        try:
            await db.execute("INSERT OR REPLACE INTO media_cache VALUES (?, ?, ?, ?)", (url, file_id, media_type, time.time()))
            await db.commit()
        except: pass

# ==========================================
# 🔢 CC GENERATOR LOGIC (SMART CUSTOM)
# ==========================================
def cc_gen(cc, mes='x', ano='x', cvv='x', amount=10):
    generated = []
    
    # Bersihkan input CC (hapus x dan spasi)
    clean_cc = cc.lower().replace('x', '').replace(' ', '')
    
    # Deteksi Panjang (Amex 15, Lain 16)
    length = 15 if clean_cc.startswith(('34', '37')) else 16
    
    for _ in range(amount):
        temp_cc = clean_cc
        
        # Jika input kepanjangan, potong
        if len(temp_cc) >= length: 
            temp_cc = temp_cc[:length-1]
        
        # Isi sisa digit dengan angka acak
        while len(temp_cc) < (length - 1):
            temp_cc += str(random.randint(0, 9))
        
        # Hitung Luhn Checksum
        digits = [int(x) for x in reversed(temp_cc)]
        total = 0
        for i, x in enumerate(digits):
            if i % 2 == 0:
                x *= 2
                if x > 9: x -= 9
            total += x
        check_digit = (total * 9) % 10
        final_cc = temp_cc + str(check_digit)
        
        # --- LOGIKA BULAN (Custom vs Random) ---
        if mes != 'x':
            gen_mes = mes.zfill(2) # Pastikan 2 digit (contoh: 1 jadi 01)
        else:
            gen_mes = f"{random.randint(1, 12):02d}"

        # --- LOGIKA TAHUN (Custom vs Random) ---
        curr_y = int(datetime.datetime.now().strftime('%Y'))
        if ano != 'x':
            # Jika user tulis 25 -> jadi 2025, jika 2025 -> tetap 2025
            gen_ano = "20" + ano if len(ano) == 2 else ano
        else:
            gen_ano = str(random.randint(curr_y + 1, curr_y + 6))
        
        # --- LOGIKA CVV (Custom vs Random) ---
        cvv_len = 4 if final_cc.startswith(('34', '37')) else 3
        if cvv != 'x':
            gen_cvv = cvv
        else:
            gen_cvv = ''.join([str(random.randint(0, 9)) for _ in range(cvv_len)])
        
        # Format Output: CC|MM|YYYY|CVV
        generated.append(f"{final_cc}|{gen_mes}|{gen_ano}|{gen_cvv}")
        
    return generated

# ==========================================
# 🛠️ HELPERS (SYSTEM & WEATHER - GOD MODE UI)
# ==========================================

# Helper untuk Progress Bar Visual (Contoh: [▰▰▰▱▱▱▱▱▱▱])
def make_bar(percent):
    filled = int(percent / 10)
    return "▰" * filled + "▱" * (10 - filled)

def get_sys_info():
    # Ambil Data System Real-time
    ram = psutil.virtual_memory()
    cpu = psutil.cpu_percent(interval=None)
    disk = shutil.disk_usage("/")
    
    # Hitung Uptime
    uptime_sec = int(time.time() - START_TIME)
    uptime = str(datetime.timedelta(seconds=uptime_sec))
    
    # Info OS & Python
    os_info = f"{platform.system()} {platform.release()}"
    py_ver = platform.python_version()

    return (
        f"🖥️ <b>SYSTEM DASHBOARD</b>\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"🐧 <b>OS:</b> <code>{os_info}</code>\n"
        f"🐍 <b>Python:</b> <code>v{py_ver}</code>\n"
        f"⏱️ <b>Uptime:</b> <code>{uptime}</code>\n\n"
        f"🧠 <b>RAM Usage:</b> {ram.percent}%\n"
        f"<code>[{make_bar(ram.percent)}]</code>\n"
        f"<i>({ram.used // (1024**3)}GB used of {ram.total // (1024**3)}GB)</i>\n\n"
        f"⚙️ <b>CPU Load:</b> {cpu}%\n"
        f"<code>[{make_bar(cpu)}]</code>\n\n"
        f"💾 <b>Disk Storage:</b>\n"
        f"<code>[{make_bar(disk.used / disk.total * 100)}]</code>\n"
        f"<i>({disk.used // (1024**3)}GB used of {disk.total // (1024**3)}GB)</i>"
    )

async def get_weather_data(query):
    # Support pencarian nama kota atau koordinat
    if "," in query and any(c.isdigit() for c in query):
        lat, lon = query.split(",")
        url = f"{BASE_URL}/weather?lat={lat}&lon={lon}&appid={WEATHER_API_KEY}&units=metric&lang=en"
    else:
        url = f"{BASE_URL}/weather?q={query}&appid={WEATHER_API_KEY}&units=metric&lang=en"
    return await fetch_json(url)

async def get_aqi(lat, lon):
    url = f"{BASE_URL}/air_pollution?lat={lat}&lon={lon}&appid={WEATHER_API_KEY}"
    data = await fetch_json(url)
    if data:
        aqi = data['list'][0]['main']['aqi']
        # Mapping AQI dengan Ikon & Status Keren
        labels = {
            1: "🟢 Good (Sehat)", 
            2: "🟡 Fair (Cukup)", 
            3: "🟠 Moderate (Sedang)", 
            4: "🔴 Poor (Buruk)", 
            5: "☠️ Hazardous (Bahaya)"
        }
        return labels.get(aqi, "❓ Unknown")
    return "❓ N/A"

def format_weather(data, aqi_status):
    w = data['weather'][0]
    main = data['main']
    wind = data['wind']
    sys = data['sys']
    
    city = data['name']
    country = sys['country']
    
    # Konversi Waktu Sunrise/Sunset dari Unix ke Jam Lokal
    # Note: timezone offset dari API (data['timezone'])
    sunrise = datetime.datetime.utcfromtimestamp(sys['sunrise'] + data['timezone']).strftime('%H:%M')
    sunset = datetime.datetime.utcfromtimestamp(sys['sunset'] + data['timezone']).strftime('%H:%M')
    
    # Ikon Dinamis Berdasarkan Kondisi
    cond = w['main'].lower()
    desc = w['description'].title()
    
    if "rain" in cond or "drizzle" in cond: icon = "🌧️"
    elif "thunder" in cond: icon = "⛈️"
    elif "snow" in cond: icon = "❄️"
    elif "clear" in cond: icon = "☀️"
    elif "cloud" in cond: icon = "☁️"
    elif "mist" in cond or "fog" in cond or "haze" in cond: icon = "🌫️"
    else: icon = "🌤️"

    text = (
        f"{icon} <b>WEATHER REPORT</b>\n"
        f"📍 <b>{city.upper()}, {country}</b>\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"📝 <b>Condition:</b> {desc}\n"
        f"🌡️ <b>Temp:</b> {main['temp']}°C\n"
        f"🥵 <b>Feels Like:</b> {main['feels_like']}°C\n"
        f"💧 <b>Humidity:</b> {main['humidity']}%\n"
        f"🌬️ <b>Wind Speed:</b> {wind['speed']} m/s\n"
        f"😷 <b>Air Quality:</b> {aqi_status}\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"👁️ <b>Visibility:</b> {data.get('visibility', 0)/1000} km\n"
        f"🌅 <b>Sunrise:</b> {sunrise} | 🌇 <b>Sunset:</b> {sunset}"
    )
    return text

def escape_md(text):
    return str(text).replace("_", "\\_").replace("*", "\\*").replace("`", "\\`") if text else "N/A"


# ==========================================
# 👋 START & HELP (GOD MODE - ENGLISH UI)
# ==========================================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    
    # Teks Sambutan Bahasa Inggris (God Mode Style)
    text = (
        f"🐈 <b>OKTACOMEL SYSTEM v11.0</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"👋 <b>Greetings, Master {html.escape(user.full_name)}!</b>\n\n"
        f"I am <b>Oktacomel</b>, your advanced AI assistant operating in <i>Ultra God Mode</i>. "
        f"I am authorized to execute high-level digital tasks, from Premium Tools to System Checking.\n\n"
        f"🚀 <b>System Status:</b> 🟢 Online & Fully Operational\n"
        f"👑 <b>Owner:</b> Okta\n\n"
        f"👇 <i>Access the mainframe via the menu below:</i>"
    )

    # Tombol Navigasi (Profile diganti REGISTER ACCESS)
    kb = [
        [InlineKeyboardButton("🚀 ACCESS MAIN MENU", callback_data="menu_main")],
        [InlineKeyboardButton("💎 PREMIUM UPGRADE", callback_data="menu_buy"),
         InlineKeyboardButton("📝 REGISTER ACCESS", callback_data="cmd_register")], # Tombol Baru
        [InlineKeyboardButton("🐈 OFFICIAL CHANNEL", url="https://t.me/hiduphjokowi")]
    ]
    
    try:
        await update.message.reply_photo(
            photo=QRIS_IMAGE, 
            caption=text,
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup(kb)
        )
    except:
        await update.message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "<b>🐈 SYSTEM HELP CENTER</b>\n\n"
        "Do not panic. The Oktacomel System is designed for efficiency.\n"
        "Click the button below to access all features."
    )
    kb = [[InlineKeyboardButton("🚀 OPEN MAIN MENU", callback_data="menu_main")]]
    await update.message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))



# ==========================================
# 🕹️ MENU COMMAND (FOTO TETAP ADA, TEKS BERUBAH)
# ==========================================
async def cmd_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Teks Header Baru untuk Menu
    text = (
        "<b>🐈 OKTACOMEL MENU SECTION</b>\n"
        "Silakan pilih tools canggih di bawah ini:"
    )
    
    # Grid Tombol (Lengkap)
    kb = [
        [InlineKeyboardButton("🛠️ Basic Tools", callback_data="menu_basic"),
         InlineKeyboardButton("📥 Downloaders", callback_data="menu_dl")],
         
        [InlineKeyboardButton("🤖 AI Tools", callback_data="menu_ai"),
         InlineKeyboardButton("🔍 Checker", callback_data="menu_check")],
         
        [InlineKeyboardButton("💳 CC Tools", callback_data="menu_cc"),
         InlineKeyboardButton("📋 Todo", callback_data="menu_todo")],
         
        [InlineKeyboardButton("📫 Temp Mail", callback_data="menu_mail"),
         InlineKeyboardButton("💎 PREMIUM", callback_data="menu_buy")],
         
        [InlineKeyboardButton("❌ Close", callback_data="cmd_close")]
    ]
    
    # --- 👇 LOGIKA PERBAIKANNYA DI SINI 👇 ---
    if update.callback_query:
        # Cek: Apakah pesan sebelumnya berupa FOTO (dari /start)?
        if update.callback_query.message.photo:
            # JIKA FOTO: Kita pakai 'edit_message_caption'
            # (Mengubah teks di bawah foto & tombolnya, Fotonya tetap aman)
            await update.callback_query.edit_message_caption(
                caption=text, 
                parse_mode=ParseMode.HTML, 
                reply_markup=InlineKeyboardMarkup(kb)
            )
        else:
            # JIKA TEKS BIASA (Misal dari tombol Back di menu lain):
            # Kita pakai 'edit_message_text' biasa
            await update.callback_query.edit_message_text(
                text, 
                parse_mode=ParseMode.HTML, 
                reply_markup=InlineKeyboardMarkup(kb)
            )
    else:
        # Kalau user ketik manual /cmd (Kirim pesan baru)
        await update.message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))

# ==========================================
# 💳 CC GEN & BIN (PREMIUM & OWNER ONLY)
# ==========================================
async def gen_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    # --- 🔒 LOGIKA CEK PREMIUM ---
    is_allowed = False
    
    # 1. Cek apakah dia Owner?
    if user_id == OWNER_ID:
        is_allowed = True
    else:
        # 2. Cek apakah dia Premium User di Database?
        async with aiosqlite.connect(DB_NAME) as db:
            async with db.execute("SELECT user_id FROM premium_users WHERE user_id = ?", (user_id,)) as cursor:
                if await cursor.fetchone():
                    is_allowed = True

    # Jika BUKAN Owner dan BUKAN Premium, tolak!
    if not is_allowed:
        text = (
            "Hey! The bot is temporarily available only for premium users, "
            "but don't worry—it’ll be open to everyone soon. I hope you understand. "
            "Thanks for your support and stay tuned!\n\n"
            "Use /buy command."
        )
        await update.message.reply_text(text, parse_mode=ParseMode.HTML)
        return
    # -----------------------------

    args = context.args
    if not args:
        await update.message.reply_text("⚠️ <b>Format:</b> <code>/gen 545454</code> or <code>/gen 545454|05|2025</code>", parse_mode=ParseMode.HTML)
        return

    input_data = args[0]
    
    # Cek apakah ada argumen jumlah (amount) di belakang
    amount = 10
    if len(args) > 1 and args[1].isdigit():
        amount = int(args[1])
        if amount > 5000: amount = 5000

    # --- NORMALISASI PEMISAH ---
    normalized_input = input_data.replace("/", "|").replace(":", "|").replace(" ", "|")
    splits = normalized_input.split("|")
    
    # Ambil data sesuai urutan
    cc = splits[0] if len(splits) > 0 else 'x'
    mes = splits[1] if len(splits) > 1 and splits[1].isdigit() else 'x'
    ano = splits[2] if len(splits) > 2 and splits[2].isdigit() else 'x'
    cvv = splits[3] if len(splits) > 3 and splits[3].isdigit() else 'x'

    # Ambil 6 digit pertama murni untuk cek BIN
    clean_bin = cc.lower().replace('x', '')[:6]

    if not clean_bin.isdigit() or len(clean_bin) < 6:
        return await update.message.reply_text("❌ BIN Invalid (Must contain at least 6 digits).")

    msg = await update.message.reply_text("⏳ <b>Generating...</b>", parse_mode=ParseMode.HTML)

    # 1. Fetch BIN Info
    try:
        r = await fetch_json(f"{BIN_API}/{clean_bin}")
        if r and 'brand' in r:
            info = f"{str(r.get('brand')).upper()} - {str(r.get('type')).upper()} - {str(r.get('level')).upper()}"
            bank = str(r.get('bank', 'UNKNOWN')).upper()
            country = f"{str(r.get('country_name')).upper()} {r.get('country_flag','')}"
        else:
            info, bank, country = "UNKNOWN", "UNKNOWN", "UNKNOWN"
    except: 
        info, bank, country = "ERROR", "ERROR", "ERROR"

    # 2. Generate Cards
    cards = cc_gen(cc, mes, ano, cvv, amount)

    # 3. Output Logic
    if amount <= 15:
        formatted_cards = "\n".join([f"<code>{c}</code>" for c in cards])
        txt = (
            f"<b>𝗕𝗜𝗡 ⇾</b> <code>{clean_bin}</code>\n"
            f"<b>𝗔𝗺𝗼𝘂𝗻𝘁 ⇾</b> {amount}\n\n"
            f"{formatted_cards}\n\n"
            f"<b>𝗜𝗻𝗳𝗼:</b> {info}\n"
            f"<b>𝐈𝐬𝐬𝐮𝐞𝐫:</b> {bank}\n"
            f"<b>𝗖𝗼𝘂𝗻𝘁𝗿𝘆:</b> {country}"
        )
        await msg.edit_text(txt, parse_mode=ParseMode.HTML)
    else:
        filename = f"CC_{clean_bin}_{amount}.txt"
        with open(filename, "w") as f:
            f.write(f"𝗕𝗜𝗡: {clean_bin} | Amount: {amount}\n")
            f.write(f"𝗜𝗻𝗳𝗼: {info} | {bank} | {country}\n")
            f.write("====================================\n")
            f.write("\n".join(cards))
        
        await update.message.reply_document(
            document=open(filename, "rb"),
            caption=f"✅ <b>Generated {amount} Cards</b>\nBIN: <code>{clean_bin}</code>\n{country}",
            parse_mode=ParseMode.HTML
        )
        await msg.delete()
        os.remove(filename)

# ==========================================
# 📥 DOWNLOADER ULTIMATE (STRICT URL VALIDATION)
# ==========================================
async def downloader_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # 1. CEK APAKAH ADA ARGUMEN
    if not context.args: 
        return await update.message.reply_text(
            "⚠️ <b>Format Salah!</b>\n\n"
            "Harap masukkan link setelah perintah.\n"
            "✅ <b>Contoh:</b> <code>/download https://tiktok.com/xxxx</code>", 
            parse_mode=ParseMode.HTML
        )
    
    url = context.args[0]
    
    # 2. CEK VALIDASI LINK (LOGIKA BARU)
    # Jika tidak diawali http atau https, langsung tolak!
    if not url.startswith(("http://", "https://", "www.")):
        return await update.message.reply_text(
            "❌ <b>Link Tidak Valid!</b>\n\n"
            "Sistem hanya menerima input berupa <b>Link / URL</b>.\n"
            "<i>(Harus diawali dengan http:// atau https://)</i>",
            parse_mode=ParseMode.HTML
        )

    # 3. CEK PLATFORM AUDIO (Skip Spotify/Apple)
    if "spotify" in url or "apple.com" in url:
        return await update.message.reply_text("❌ <b>Musik Streaming tidak didukung.</b>", parse_mode=ParseMode.HTML)

    # --- JIKA LOLOS VALIDASI, LANJUT PROSES ---
    await context.bot.send_chat_action(update.effective_chat.id, ChatAction.UPLOAD_VIDEO)
    msg = await update.message.reply_text("⏳ <b>Oktacomel sedang memproses...</b>", parse_mode=ParseMode.HTML)

    try:
        # ==========================================
        # BAGIAN TIKTOK (TikWM)
        # ==========================================
        if "tiktok.com" in url:
            r = requests.get(f"https://www.tikwm.com/api/?url={url}").json()
            if r and r.get('code') == 0:
                d = r['data']
                caption = (
                    f"🎥 <b>OKTACOMEL TIKTOK</b>\n"
                    f"━━━━━━━━━━━━━━━━━━\n"
                    f"👤 <b>Author:</b> {html.escape(d['author']['nickname'])}\n"
                    f"📝 <b>Desc:</b> {html.escape(d['title'][:100])}\n"
                    f"⚡ <i>Powered by Oktacomel</i>"
                )
                
                # Slide Foto TikTok
                if 'images' in d and d['images']:
                    await msg.delete()
                    for i, img in enumerate(d['images'][:10]): 
                        cap = caption if i == 0 else None
                        await update.message.reply_photo(img, caption=cap, parse_mode=ParseMode.HTML)
                else:
                    # Video TikTok
                    await update.message.reply_video(d['play'], caption=caption, parse_mode=ParseMode.HTML)
                    await msg.delete()
                
                # Musik TikTok
                if 'music' in d and d['music']:
                    try:
                        await update.message.reply_audio(d['music'], caption=f"🎵 {d['music_info']['title']}", parse_mode=ParseMode.HTML)
                    except: pass
                return 

        # ==========================================
        # BAGIAN UNIVERSAL (IG, YT, DLL) -> YT-DLP
        # ==========================================
        
        # --- PROXY ---
        MY_PROXY = "http://tes:tes@TITS.OOPS.WTF:6969" 
        
        temp_dir = f"downloads_{uuid.uuid4()}"
        
        ydl_opts = {
            'format': 'best[ext=mp4]/best', 
            'outtmpl': f'{temp_dir}/%(autonumber)s_%(id)s.%(ext)s',
            'quiet': True,
            'no_warnings': True,
            'noplaylist': False,
            'extract_flat': False,
            'max_filesize': 50 * 1024 * 1024,
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
        }
        
        if MY_PROXY and "http" in MY_PROXY:
            ydl_opts['proxy'] = MY_PROXY

        video_title = "Media Content"
        uploader = "Unknown"
        platform_name = "UNIVERSAL"
        platform_icon = "📁"

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            try:
                info = ydl.extract_info(url, download=True)
                video_title = info.get('title', 'Media')
                uploader = info.get('uploader', 'User')
                
                if "instagram" in url: platform_name, platform_icon = "INSTAGRAM", "📸"
                elif "youtube" in url or "youtu.be" in url: platform_name, platform_icon = "YOUTUBE", "📺"
                elif "pinterest" in url: platform_name, platform_icon = "PINTEREST", "📌"
                elif "twitter" in url: platform_name, platform_icon = "TWITTER", "🐦"
                elif any(x in url for x in ["pornhub", "xnxx"]): platform_name, platform_icon = "PRIVACY 🔞", "🔒"

            except Exception as e:
                err_msg = str(e)
                if "Login" in err_msg or "Private" in err_msg:
                    await msg.edit_text("❌ <b>Konten Private/Gembok.</b>", parse_mode=ParseMode.HTML)
                else:
                    await msg.edit_text(f"❌ <b>Gagal:</b> {err_msg[:100]}", parse_mode=ParseMode.HTML)
                return

        # Kirim File (Looping untuk Slide)
        if not os.path.exists(temp_dir):
            files = [f for f in os.listdir('.') if f.startswith(temp_dir)]
        else:
            files = [os.path.join(temp_dir, f) for f in os.listdir(temp_dir)]
            
        if not files:
             files = [f for f in os.listdir('.') if os.path.isfile(f) and temp_dir in f]

        if not files:
            await msg.edit_text("❌ Gagal menyimpan file.", parse_mode=ParseMode.HTML)
            return

        caption_base = (
            f"{platform_icon} <b>OKTACOMEL {platform_name}</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📝 <b>Title:</b> {html.escape(video_title[:80])}\n"
            f"👤 <b>By:</b> {html.escape(str(uploader))}\n"
            f"🔗 <a href='{url}'>Original Link</a>\n"
            f"⚡ <i>Powered by Oktacomel</i>"
        )

        sent_count = 0
        try:
            for f_path in files:
                ext = f_path.split('.')[-1].lower()
                cap = caption_base if sent_count == 0 else None
                
                if ext in ['jpg', 'jpeg', 'png', 'webp']:
                    await update.message.reply_photo(photo=open(f_path, 'rb'), caption=cap, parse_mode=ParseMode.HTML)
                elif ext in ['mp4', 'mkv', 'mov', 'webm']:
                    await update.message.reply_video(video=open(f_path, 'rb'), caption=cap, parse_mode=ParseMode.HTML)
                
                sent_count += 1
                os.remove(f_path)
            
            if os.path.exists(temp_dir): os.rmdir(temp_dir)
            await msg.delete()

        except Exception as e:
            await msg.edit_text(f"❌ Gagal Upload: {e}")
            for f in files: 
                if os.path.exists(f): os.remove(f)
            if os.path.exists(temp_dir): os.rmdir(temp_dir)

    except Exception as e:
        await msg.edit_text(f"❌ <b>System Error:</b> {str(e)}", parse_mode=ParseMode.HTML)

# ==========================================
# 👤 PROFILE (/ME) - WITH ICONS
# ==========================================
async def me_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    c = update.effective_chat
    p = await u.get_profile_photos(limit=1)
    
    # Tampilan Profile dengan Icon yang Cocok
    txt = (
        f"👤 <b>USER PROFILE</b>\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"📛 <b>Name:</b> {html.escape(u.full_name)}\n"
        f"😎 <b>Username:</b> @{u.username if u.username else 'None'}\n"
        f"🆔 <b>User ID:</b> <code>{u.id}</code>\n"
        f"🏠 <b>Chat ID:</b> <code>{c.id}</code>\n"
        f"📂 <b>Chat Type:</b> {c.type.title()}\n"
        f"🔗 <b>Link:</b> <a href='tg://user?id={u.id}'>Direct Link</a>\n"
        f"━━━━━━━━━━━━━━━━"
    )
    if p.total_count > 0: await update.message.reply_photo(p.photos[0][-1].file_id, caption=txt, parse_mode=ParseMode.HTML)
    else: await update.message.reply_text(txt, parse_mode=ParseMode.HTML)

# ==========================================
# 💎 PREMIUM & BUY (FULL TEXT + BACK BUTTON)
# ==========================================
async def buy_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Text Baru Lengkap dengan Format Rapi
    text = (
        "🌟 <b>Upgrade to Premium</b> 🌟\n"
        "Take your experience to the next level with our premium plans. Enjoy higher limits, priority support, and exclusive features!\n\n"
        
        "🏷 <b>Premium Plans:</b>\n"
        "- <code>$69.99</code> for <b>Basic Premium</b> ($0.0292/credit)\n"
        "  • Daily Limit: 80 credits/day\n"
        "  • Hourly Limit: 25 credits/hour\n"
        "  • Weekly Limit: 560 credits\n"
        "  • Monthly Limit: 2400 credits\n\n"
        
        "- <code>$149.99</code> for <b>Advanced Premium</b> ($0.0250/credit)\n"
        "  • Daily Limit: 200 credits/day\n"
        "  • Hourly Limit: 65 credits/hour\n"
        "  • Weekly Limit: 1400 credits\n"
        "  • Monthly Limit: 6000 credits\n\n"
        
        "- <code>$249.99</code> for <b>Pro Premium</b> ($0.0238/credit)\n"
        "  • Daily Limit: 350 credits/day\n"
        "  • Hourly Limit: 115 credits/hour\n"
        "  • Weekly Limit: 2450 credits\n"
        "  • Monthly Limit: 10500 credits\n\n"
        
        "- <code>$449.99</code> for <b>Enterprise Premium</b> ($0.0187/credit)\n"
        "  • Daily Limit: 800 credits/day\n"
        "  • Hourly Limit: 265 credits/hour\n"
        "  • Weekly Limit: 5600 credits\n"
        "  • Monthly Limit: 24000 credits\n\n"

        "🏷 <b>Credits Plans (Popular):</b>\n"
        "- <code>$4.99</code> for 100 credits + 2 bonus\n"
        "- <code>$19.99</code> for 500 credits + 10 bonus\n"
        "- <code>$39.99</code> for 1000 credits + 25 bonus\n"
        "- <code>$94.99</code> for 2500 credits + 50 bonus\n"
        "- <code>$179.99</code> for 5000 credits + 50 bonus\n"
        "- <code>$333.99</code> for 10000 credits + 100 bonus\n"
        "- <code>$739.99</code> for 25000 credits + 300 bonus\n\n"

        "✅ <b>After Payment:</b>\n"
        "Your premium plan will be automatically activated once the payment is confirmed.\n"
        "<i>All sales are final. No refunds.</i>\n\n"

        "🤝 Thank you for choosing to go premium! Your support helps us keep improving.\n"
        "📜 <a href='https://google.com'>Learn More About Plans</a>"
    )
    
    # Tombol Lengkap (+ Back Button)
    kb = [
        [InlineKeyboardButton("Pay via Crypto", callback_data="pay_crypto"),
         InlineKeyboardButton("Pay via QRIS", callback_data="pay_qris")],
        [InlineKeyboardButton("Contact Support", url="https://t.me/hiduphjokowi")],
        [InlineKeyboardButton("Plan Details", url="https://google.com")],
        
        # 👇 INI TOMBOL TAMBAHANNYA 👇
        [InlineKeyboardButton("🔙 Back to Menu", callback_data="menu_main")]
    ]
    
    # Gunakan edit jika dari callback, atau send jika command baru
    if update.callback_query:
        # Cek jika ada foto (dari /start), hapus dulu
        if update.callback_query.message.photo:
            await update.callback_query.message.delete()
            await context.bot.send_message(chat_id=update.effective_chat.id, text=text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb), disable_web_page_preview=True)
        else:
            await update.callback_query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb), disable_web_page_preview=True)
    else:
        await update.message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb), disable_web_page_preview=True)

# ==========================================
# 🔍 IP & NETWORK (/IP) - SUPER DETAILED & ICON
# ==========================================
async def ip_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = " ".join(context.args) if context.args else ""
    if not q: 
        await update.message.reply_text("⚠️ Usage: <code>/ip domain</code>", parse_mode=ParseMode.HTML)
        return
    
    # Menggunakan parameter fields lengkap
    api_url = f"http://ip-api.com/json/{q}?fields=status,message,country,countryCode,region,regionName,city,zip,lat,lon,timezone,isp,org,as,mobile,proxy,hosting,query"
    
    r = await fetch_json(api_url)
    
    if r and r['status'] == 'success':
        lat, lon = r['lat'], r['lon']
        map_url = f"https://www.google.com/maps?q={lat},{lon}"
        
        # Deteksi Status dengan Icon yang Sesuai
        is_mobile = "✅ Yes" if r.get('mobile') else "❌ No"
        is_proxy = "🔴 DETECTED" if r.get('proxy') else "🟢 Clean"
        is_hosting = "🖥️ VPS/Cloud" if r.get('hosting') else "🏠 Residential"

        txt = (
            f"🔍 <b>IP INTELLIGENCE REPORT</b>\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"🎯 <b>Target:</b> <code>{r['query']}</code>\n"
            f"🏢 <b>ISP:</b> {r['isp']}\n"
            f"💼 <b>Org:</b> {r.get('org', 'N/A')}\n"
            f"🔢 <b>ASN:</b> {r.get('as', 'N/A')}\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"🌍 <b>LOCATION DETAIL</b>\n"
            f"🏳️ <b>Country:</b> {r['country']} ({r['countryCode']})\n"
            f"📍 <b>Region:</b> {r['regionName']} ({r['region']})\n"
            f"🏙️ <b>City:</b> {r['city']}\n"
            f"📮 <b>Zip Code:</b> {r['zip']}\n"
            f"⏰ <b>Timezone:</b> {r['timezone']}\n"
            f"🛰️ <b>Coords:</b> <code>{lat}, {lon}</code>\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"🛡️ <b>SECURITY ANALYSIS</b>\n"
            f"📱 <b>Mobile Data:</b> {is_mobile}\n"
            f"🕵️ <b>Proxy/VPN:</b> {is_proxy}\n"
            f"☁️ <b>Type:</b> {is_hosting}"
        )
        kb = [[InlineKeyboardButton("🗺️ Open Google Maps", url=map_url)]]
        await update.message.reply_text(txt, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))
    else: 
        await update.message.reply_text("❌ <b>Failed.</b> Invalid IP/Domain.", parse_mode=ParseMode.HTML)

# ==========================================
# 🌦️ WEATHER & GEMPA & BROADCAST (ICON UPDATE)
# ==========================================
async def cuaca_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args: 
        return await update.message.reply_text("⚠️ <b>Usage:</b> <code>/weather city</code>", parse_mode=ParseMode.HTML)
    
    city = " ".join(context.args)
    data = await get_weather_data(city)
    
    if data and data.get('cod') == 200:
        lat, lon = data['coord']['lat'], data['coord']['lon']
        map_url = f"https://www.google.com/maps?q={lat},{lon}"
        aqi = await get_aqi(lat, lon)
        
        # Mengambil teks dari helper format_weather
        txt = format_weather(data, aqi)
        
        kb = [
            [InlineKeyboardButton("🔄 Refresh Data", callback_data=f"weather_refresh|{city}")],
            [InlineKeyboardButton("🗺️ View on Map", url=map_url)]
        ]
        await update.message.reply_text(txt, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))
    else: 
        await update.message.reply_text("❌ <b>City Not Found.</b> Please check the spelling.", parse_mode=ParseMode.HTML)

async def gempa_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    r = await fetch_json(BMKG_URL)
    if r:
        d = r['Infogempa']['gempa']
        # Koordinat Peta
        map_url = f"https://www.google.com/maps/search/?api=1&query={d['Lintang']},{d['Bujur']}"
        
        txt = (
            f"🌋 <b>INFO GEMPA TERKINI</b>\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"📅 <b>Waktu:</b> {d['Tanggal']} | {d['Jam']}\n"
            f"💥 <b>Magnitude:</b> {d['Magnitude']} SR\n"
            f"🌊 <b>Kedalaman:</b> {d['Kedalaman']}\n"
            f"📍 <b>Lokasi:</b> {d['Wilayah']}\n"
            f"⚠️ <b>Status:</b> {d['Potensi']}\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"🏛️ <i>Sumber: BMKG Indonesia</i>"
        )
        
        kb = [[InlineKeyboardButton("🗺️ Cek Lokasi Peta", url=map_url)]]
        
        if 'Shakemap' in d:
            await update.message.reply_photo(f"https://data.bmkg.go.id/DataMKG/TEWS/{d['Shakemap']}", caption=txt, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))
        else:
            await update.message.reply_text(txt, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))
    else:
        await update.message.reply_text("❌ <b>Gagal mengambil data BMKG.</b>", parse_mode=ParseMode.HTML)

async def subscribe(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await add_subscriber(update.effective_user.id): 
        await update.message.reply_text("✅ <b>Subscribed!</b>\nYou will receive daily morning updates.", parse_mode=ParseMode.HTML)
    else: 
        await update.message.reply_text("ℹ️ <b>Already Subscribed.</b>", parse_mode=ParseMode.HTML)

async def unsubscribe(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await remove_subscriber(update.effective_user.id): 
        await update.message.reply_text("🔕 <b>Unsubscribed.</b> See you next time!", parse_mode=ParseMode.HTML)
    else: 
        await update.message.reply_text("ℹ️ <b>You are not subscribed.</b>", parse_mode=ParseMode.HTML)

async def broadcast_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != OWNER_ID: return
    
    if not context.args:
        await update.message.reply_text("⚠️ Usage: <code>/broadcast message</code>", parse_mode=ParseMode.HTML)
        return

    msg = " ".join(context.args)
    users = await get_subscribers()
    count = 0
    
    # Info sedang mengirim
    status_msg = await update.message.reply_text("⏳ <b>Sending Broadcast...</b>", parse_mode=ParseMode.HTML)

    for uid in users:
        try: 
            await context.bot.send_message(uid, f"📢 <b>SYSTEM BROADCAST</b>\n━━━━━━━━━━━━━━━━\n\n{msg}", parse_mode=ParseMode.HTML)
            count += 1
        except: 
            await remove_subscriber(uid)
            
    await status_msg.edit_text(f"✅ <b>Broadcast Done!</b>\nSent to {count} active users.", parse_mode=ParseMode.HTML)

async def morning_broadcast(context: ContextTypes.DEFAULT_TYPE):
    data = await get_weather_data("Jakarta")
    if not data: return
    
    text = "🌅 <b>GOOD MORNING!</b>\nHere is your daily update:\n\n" + format_weather(data, "Unknown")
    
    users = await get_subscribers()
    for uid in users:
        try: await context.bot.send_message(uid, text, parse_mode=ParseMode.HTML)
        except: await remove_subscriber(uid)

# ==========================================
# 🔎 SEARCH, PING, QR (PREMIUM UI)
# ==========================================

async def search_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # 1. Cek Input
    if not context.args: 
        await update.message.reply_text("⚠️ <b>Usage:</b> <code>/search Naruto</code>", parse_mode=ParseMode.HTML)
        return
    
    q = " ".join(context.args)
    await context.bot.send_chat_action(update.effective_chat.id, ChatAction.TYPING)
    
    try:
        # 2. Request API
        r = await fetch_json(f"{ANIME_API}?q={q}&limit=1&sfw=true")
        
        if r and r.get('data'):
            d = r['data'][0]
            
            # 3. Rapikan Data Genre
            genres_list = d.get('genres', [])
            genres = ", ".join([g['name'] for g in genres_list[:3]]) if genres_list else "N/A"
            
            # 4. Rapikan Sinopsis (Potong jika kepanjangan)
            raw_synopsis = d.get('synopsis', 'No synopsis available.')
            if raw_synopsis and len(raw_synopsis) > 400:
                raw_synopsis = raw_synopsis[:400] + "..."
            
            # Bersihkan teks sinopsis agar aman di HTML
            clean_synopsis = html.escape(str(raw_synopsis))

            # 5. Susun Pesan (Hati-hati di f-string sini)
            txt = (
                f"🎬 <b>{html.escape(d['title'])}</b>\n"
                f"━━━━━━━━━━━━━━━━\n"
                f"⭐ <b>Score:</b> {d.get('score', 'N/A')} / 10\n"
                f"📺 <b>Type:</b> {d.get('type', '?')} ({d.get('episodes', '?')} Eps)\n"
                f"📅 <b>Status:</b> {d.get('status', 'Unknown')}\n"
                f"🎭 <b>Genre:</b> {genres}\n"
                f"━━━━━━━━━━━━━━━━\n"
                f"📝 <b>Synopsis:</b>\n"
                f"<i>{clean_synopsis}</i>"
            )
            
            # 6. Tombol Link
            kb = [[InlineKeyboardButton("View on MyAnimeList", url=d['url'])]]
            
            # 7. Kirim Gambar
            img_url = d['images']['jpg'].get('large_image_url') or d['images']['jpg'].get('image_url')

            await update.message.reply_photo(
                photo=img_url, 
                caption=txt, 
                parse_mode=ParseMode.HTML, 
                reply_markup=InlineKeyboardMarkup(kb)
            )
        else:
            await update.message.reply_text("❌ <b>Anime not found.</b> Try another keyword.", parse_mode=ParseMode.HTML)
            
    except Exception as e:
        await update.message.reply_text(f"⚠️ Error: {e}")

# ==========================================
# 🖥️ PING / SYSTEM CHECK (FIXED FOR VPS)
# ==========================================
async def ping_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Catat waktu awal
    s = time.time()
    
    # Pesan Loading
    msg = await update.message.reply_text("⏳ <b>Oktacomel sedang mengecek server...</b>", parse_mode=ParseMode.HTML)
    
    try:
        # --- MENGAMBIL DATA SYSTEM ---
        
        # 1. Hitung Ping
        end = time.time()
        ping_ms = (end - s) * 1000
        
        # 2. Data Hardware
        ram = psutil.virtual_memory()
        cpu = psutil.cpu_percent(interval=0.1)
        disk = shutil.disk_usage("/")
        
        # FIX: Cek Frekuensi CPU (Banyak VPS yang menyembunyikan ini)
        freq = psutil.cpu_freq()
        if freq:
            cpu_freq = f"{freq.current:.0f}Mhz"
        else:
            cpu_freq = "N/A (VPS Hidden)"

        # 3. Info Software
        os_name = f"{platform.system()} {platform.release()}"
        py_ver = sys.version.split()[0]
        
        # 4. Hitung Uptime
        # Pastikan variabel START_TIME sudah ada di paling atas file (START_TIME = time.time())
        try:
            uptime_sec = int(time.time() - START_TIME)
            uptime = str(datetime.timedelta(seconds=uptime_sec))
        except:
            uptime = "Unknown"

        # Fungsi Membuat Bar Cantik
        def make_bar(percent, length=10):
            filled = int(percent / (100/length))
            filled = min(length, max(0, filled)) 
            return "▓" * filled + "░" * (length - filled)

        # --- MENYUSUN TAMPILAN DASHBOARD ---
        txt = (
            f"🤖 <b>OKTACOMEL DASHBOARD</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"💻 <b>System:</b> <code>{os_name}</code>\n"
            f"🐍 <b>Python:</b> <code>v{py_ver}</code>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n\n"
            
            f"🧠 <b>RAM Usage:</b>\n"
            f"<code>[{make_bar(ram.percent)}]</code> <b>{ram.percent}%</b>\n"
            f"└ <i>Used: {ram.used // (1024**2)}MB / Free: {ram.available // (1024**2)}MB</i>\n\n"
            
            f"⚙️ <b>CPU Load:</b>\n"
            f"<code>[{make_bar(cpu)}]</code> <b>{cpu}%</b>\n"
            f"└ <i>Frequency: {cpu_freq}</i>\n\n"
            
            f"💾 <b>Disk Storage:</b>\n"
            f"<code>[{make_bar(disk.used / disk.total * 100)}]</code>\n"
            f"└ <i>{disk.used // (1024**3)}GB used of {disk.total // (1024**3)}GB</i>\n\n"
            
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"📶 <b>Ping:</b> <code>{ping_ms:.2f} ms</code>\n"
            f"⏱️ <b>Uptime:</b> <code>{uptime}</code>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"🛡️ <i>Server maintained by Oktacomel</i>"
        )
        
        await msg.edit_text(txt, parse_mode=ParseMode.HTML)

    except Exception as e:
        # Ini penting! Kalau error, bot akan bilang errornya dimana
        await msg.edit_text(f"❌ <b>Error Dashboard:</b> {str(e)}", parse_mode=ParseMode.HTML)

# ==========================================
# 💳 QR COMMAND (DUAL MODE: PAYMENT & GENERATOR)
# ==========================================
async def qr_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # 1. KASUS PAYMENT (Jika user hanya ketik /qr tanpa teks tambahan)
    if not context.args:
        caption = (
            f"💳 <b>QRIS PAYMENT</b>\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"🏧 <b>NMID:</b> ID1024325861937\n"
            f"👤 <b>Name:</b> IKIKSTORE\n\n"
            f"<i>Scan this QR code to proceed payment.</i>"
        )
        # Pastikan variabel QRIS_IMAGE sudah didefinisikan di bagian atas script
        await update.message.reply_photo(QRIS_IMAGE, caption=caption, parse_mode=ParseMode.HTML)
        return

    # KASUS 2: Ketik /qr text (Buat QR Code Baru)
    text_data = " ".join(context.args)
    qr = qrcode.make(text_data)
    b = io.BytesIO()
    qr.save(b, 'PNG')
    b.seek(0)
    
    await update.message.reply_photo(b, caption=f"✅ <b>QR Code Generated:</b>\n<code>{html.escape(text_data)}</code>", parse_mode=ParseMode.HTML)

# ==========================================
# 🔍 BIN LOOKUP (CUSTOM API + CLEAN MONO)
# ==========================================
async def bin_lookup_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Cek input
    if not context.args: 
        return await update.message.reply_text("⚠️ <b>Usage:</b> <code>/bin 454321</code>", parse_mode=ParseMode.HTML)
    
    bin_code = context.args[0].replace(" ", "")[:6]
    
    if not bin_code.isdigit():
        return await update.message.reply_text("❌ <b>Error:</b> Input must be numbers.", parse_mode=ParseMode.HTML)

    msg = await update.message.reply_text("⏳ <b>Checking...</b>", parse_mode=ParseMode.HTML)
    
    try:
        # === MENGGUNAKAN API KAMU (BIN_API) ===
        # Pastikan variabel BIN_API sudah ada di config atas
        r = await fetch_json(f"{BIN_API}/{bin_code}")
    except:
        r = None
    
    if r and ('brand' in r or 'scheme' in r):
        # Parsing Data
        brand = str(r.get('brand') or r.get('scheme', 'Unknown')).upper()
        type_c = str(r.get('type', 'Unknown')).upper()
        level = str(r.get('level') or r.get('card_category', 'Unknown')).upper()
        
        bank_raw = r.get('bank')
        bank = str(bank_raw.get('name') if isinstance(bank_raw, dict) else bank_raw or 'UNKNOWN').upper()
        
        country_raw = r.get('country')
        country = str(country_raw.get('name') if isinstance(country_raw, dict) else country_raw or 'UNKNOWN').upper()
        flag = country_raw.get('emoji', '') if isinstance(country_raw, dict) else ''

        # === TAMPILAN SESUAI REQUEST (BOLD ⇾ MONO) ===
        txt = (
            f"<b>𝗕𝗜𝗡 𝗟𝗼𝗼𝗸𝘂𝗽 𝗥𝗲𝘀𝘂𝗹𝘁</b> 🔍\n\n"
            f"<b>𝗕𝗜𝗡</b> ⇾ <code>{bin_code}</code>\n"
            f"<b>𝗜𝗻𝗳𝗼</b> ⇾ <code>{brand} - {type_c} - {level}</code>\n"
            f"<b>𝐈𝐬𝐬𝐮𝐞𝐫</b> ⇾ <code>{bank}</code>\n"
            f"<b>𝐂𝐨𝐮𝐧𝐭𝐫𝐲</b> ⇾ <code>{country} {flag}</code>"
        )
        await msg.edit_text(txt, parse_mode=ParseMode.HTML)
        
    else:
        # Tampilan Gagal
        txt = (
            f"<b>𝗕𝗜𝗡 Lookup Result</b> 🔍\n\n"
            f"<b>𝗕𝗜𝗡</b> ⇾ <code>{bin_code}</code>\n"
            f"<b>Status</b> ⇾ <code>NOT FOUND / DEAD ❌</code>"
        )
        await msg.edit_text(txt, parse_mode=ParseMode.HTML)

# ==========================================
# 🔍 CHECKER TOOLS (SK, GATEWAY, IBAN, BIN)
# ==========================================

# 1. STRIPE KEY CHECKER (REAL API HIT)
async def sk_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    user = update.effective_user
    
    if not args:
        return await update.message.reply_text("⚠️ Usage: <code>/sk sk_live_xxxx</code>", parse_mode=ParseMode.HTML)
    
    sk_key = args[0]
    
    # Validasi Prefix
    if not sk_key.startswith("sk_live_") and not sk_key.startswith("sk_test_"):
        return await update.message.reply_text("❌ <b>Invalid Key Format.</b> Must start with sk_live_ or sk_test_", parse_mode=ParseMode.HTML)

    msg = await update.message.reply_text("⏳ <b>Checking Stripe Key...</b>", parse_mode=ParseMode.HTML)
    
    # Hit Stripe API
    headers = {"Authorization": f"Bearer {sk_key}"}
    
    try:
        # Cek Akun
        async with httpx.AsyncClient() as client:
            # 1. Get Account Details
            r_acc = await client.get("https://api.stripe.com/v1/account", headers=headers)
            acc_data = r_acc.json()
            
            current_time = datetime.datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")

            if r_acc.status_code == 200:
                # 2. Get Balance (Jika Live)
                r_bal = await client.get("https://api.stripe.com/v1/balance", headers=headers)
                bal_data = r_bal.json()
                
                # Parsing Data
                currency = acc_data.get('default_currency', 'USD').upper()
                country = acc_data.get('country', 'US').upper()
                
                # Saldo
                avail = 0
                pending = 0
                if 'available' in bal_data:
                    avail = bal_data['available'][0]['amount'] / 100
                if 'pending' in bal_data:
                    pending = bal_data['pending'][0]['amount'] / 100

                # Format Sukses (Persis Request)
                live_txt = (
                    f"✅ <b>Stripe Key Live</b>\n"
                    f"━━━━━━━━━━━━━━━━\n"
                    f"<b>Limit:</b> 1/100\n"
                    f"<b>Key:</b> <code>{sk_key[:15]}...</code>\n"
                    f"<b>Pk:</b> <code>HIDDEN_FOR_SECURITY</code>\n"
                    f"<b>Currency:</b> {currency.upper()}\n"
                    f"<b>Available Balance:</b> {avail} {currency}\n"
                    f"<b>Pending Balance:</b> {pending} {currency}\n"
                    f"<b>Response:</b> ✅ Authenticated\n"
                    f"<b>Country:</b> {country}\n"
                    f"━━━━━━━━━━━━━━━━\n"
                    f"<b>Time:</b> {current_time}\n"
                    f"<b>Checked By:</b> @{user.username}"
                )
                await msg.edit_text(live_txt, parse_mode=ParseMode.HTML)
            
            else:
                # Format Mati (Versi Kita)
                dead_txt = (
                    f"❌ <b>Stripe Key Dead</b>\n"
                    f"━━━━━━━━━━━━━━━━\n"
                    f"<b>Key:</b> <code>{sk_key[:15]}...</code>\n"
                    f"<b>Response:</b> ❌ {acc_data.get('error', {}).get('message', 'Invalid Key')}\n"
                    f"━━━━━━━━━━━━━━━━\n"
                    f"<b>Checked By:</b> @{user.username}"
                )
                await msg.edit_text(dead_txt, parse_mode=ParseMode.HTML)

    except Exception as e:
        await msg.edit_text(f"⚠️ <b>Error:</b> {str(e)}", parse_mode=ParseMode.HTML)

# ==========================================
# 👤 FAKE IDENTITY GENERATOR (NO BUTTON)
# ==========================================
async def fake_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    code = context.args[0].lower() if context.args else 'us'
    
    # MAPPING LENGKAP (30+ NEGARA)
    locales = {
        'id': 'id_ID', 'sg': 'en_SG', 'jp': 'ja_JP', 'kr': 'ko_KR', 
        'cn': 'zh_CN', 'tw': 'zh_TW', 'th': 'th_TH', 'vn': 'vi_VN',
        'ph': 'fil_PH', 'in': 'en_IN', 'au': 'en_AU', 'nz': 'en_NZ',
        'my': 'ms_MY', 'us': 'en_US', 'ca': 'en_CA', 'br': 'pt_BR', 
        'mx': 'es_MX', 'ar': 'es_AR', 'co': 'es_CO', 'uk': 'en_GB', 
        'fr': 'fr_FR', 'de': 'de_DE', 'it': 'it_IT', 'es': 'es_ES', 
        'nl': 'nl_NL', 'ru': 'ru_RU', 'ua': 'uk_UA', 'pl': 'pl_PL', 
        'tr': 'tr_TR', 'se': 'sv_SE', 'no': 'no_NO', 'sa': 'ar_SA', 
        'ir': 'fa_IR', 'za': 'en_ZA', 'ng': 'en_NG'
    }
    
    country_names = {
        'id': 'Indonesia 🇮🇩', 'sg': 'Singapore 🇸🇬', 'jp': 'Japan 🇯🇵', 'kr': 'South Korea 🇰🇷',
        'cn': 'China 🇨🇳', 'tw': 'Taiwan 🇹🇼', 'th': 'Thailand 🇹🇭', 'vn': 'Vietnam 🇻🇳',
        'ph': 'Philippines 🇵🇭', 'in': 'India 🇮🇳', 'au': 'Australia 🇦🇺', 'nz': 'New Zealand 🇳🇿',
        'my': 'Malaysia 🇲🇾', 'us': 'United States 🇺🇸', 'ca': 'Canada 🇨🇦', 'br': 'Brazil 🇧🇷',
        'mx': 'Mexico 🇲🇽', 'ar': 'Argentina 🇦🇷', 'co': 'Colombia 🇨🇴', 'uk': 'United Kingdom 🇬🇧',
        'fr': 'France 🇫🇷', 'de': 'Germany 🇩🇪', 'it': 'Italy 🇮🇹', 'es': 'Spain 🇪🇸',
        'nl': 'Netherlands 🇳🇱', 'ru': 'Russia 🇷🇺', 'ua': 'Ukraine 🇺🇦', 'pl': 'Poland 🇵🇱',
        'tr': 'Turkey 🇹🇷', 'se': 'Sweden 🇸🇪', 'no': 'Norway 🇳🇴', 'sa': 'Saudi Arabia 🇸🇦',
        'ir': 'Iran 🇮🇷', 'za': 'South Africa 🇿🇦', 'ng': 'Nigeria 🇳🇬'
    }

    if code not in locales:
        return await update.message.reply_text(f"⚠️ <b>Country Not Found</b>\nUsage: <code>/fake sg</code>", parse_mode=ParseMode.HTML)

    await context.bot.send_chat_action(update.effective_chat.id, ChatAction.TYPING)

    try:
        fake = Faker(locales[code])
        
        name = fake.name()
        address = fake.street_address()
        city = fake.city()
        try: state = fake.state()
        except: state = fake.administrative_unit()
        zipcode = fake.postcode()
        phone = fake.phone_number()
        
        username_mail = name.lower().replace(" ", "").replace(".", "") + str(random.randint(10,99))
        temp_mail_display = f"{username_mail}@teleworm.us"
        country_disp = country_names.get(code, code.upper())

        txt = (
            f"📍 <b>{country_disp} Address Generator</b>\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"𝗙𝘂𝗹𝗹 𝗡𝗮𝗺𝗲: <code>{name}</code>\n"
            f"𝗦𝘁𝗿𝗲𝗲𝘁 𝗔𝗱𝗱𝗿𝗲𝘀𝘀: <code>{address}</code>\n"
            f"𝗖𝗶𝘁𝗶𝘆/𝗧𝗼𝘄𝗻/𝗩𝗶𝗹𝗹𝗮𝗴𝗲: <code>{city}</code>\n"
            f"𝗦𝘁𝗮𝘁𝗲/𝗣𝗿𝗼𝘃𝗶𝗻𝗰𝗲/𝗥𝗲𝗴𝗶𝗼𝗻: <code>{state}</code>\n"
            f"𝗣𝗼𝘀𝘁𝗮𝗹 𝗖𝗼𝗱𝗲: <code>{zipcode}</code>\n"
            f"𝗣𝗵𝗼𝗻𝗲 𝗡𝘂𝗺𝗯𝗲𝗿: <code>{phone}</code>\n"
            f"𝗖𝗼𝘂𝗻𝘁𝗿𝘆: {country_disp}\n"
            f"𝗧𝗲𝗺𝗽𝗼𝗿𝗮𝗿𝘆 𝗘𝗺𝗮𝗶𝗹: {temp_mail_display} (<a href='https://1secmail.com/'>Open link</a>)"
        )

        # Kirim Pesan TANPA Tombol
        await update.message.reply_text(txt, parse_mode=ParseMode.HTML, disable_web_page_preview=True)

    except Exception as e:
        await update.message.reply_text(f"❌ Error: {e}")

# ==========================================
# 🌸 ANIME & WAIFU SYSTEM (AUTO DETECT)
# ==========================================
async def anime_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # 1. Ambil perintah apa yang diketik user (contoh: /blowjob atau /waifu)
    command = update.message.text.split()[0].replace('/', '').lower()
    
    # 2. Mapping Konfigurasi (Menentukan mana SFW dan mana NSFW)
    # Format: "command": ("tipe", "kategori_api")
    mapping = {
        # --- KATEGORI SFW (AMAN) ---
        'waifu': ('sfw', 'waifu'),
        'neko': ('sfw', 'neko'),
        'shinobu': ('sfw', 'shinobu'),
        'megumin': ('sfw', 'megumin'),
        'bully': ('sfw', 'bully'),
        'cuddle': ('sfw', 'cuddle'),
        'cry': ('sfw', 'cry'),
        'hug': ('sfw', 'hug'),
        'awoo': ('sfw', 'awoo'),
        'kiss': ('sfw', 'kiss'),
        'lick': ('sfw', 'lick'),
        
        # --- KATEGORI NSFW (DEWASA) ---
        'blowjob': ('nsfw', 'blowjob'),
        'trap': ('nsfw', 'trap'),
        'nwaifu': ('nsfw', 'waifu'), # nwaifu = nsfw waifu
        'nneko': ('nsfw', 'neko')    # nneko = nsfw neko
    }

    # Cek apakah command ada di mapping
    if command not in mapping:
        await update.message.reply_text("⚠️ Command tidak dikenali.", parse_mode=ParseMode.HTML)
        return

    # Ambil tipe dan kategorinya
    mode, category = mapping[command]
    
    # Buat URL API
    url = f"https://api.waifu.pics/{mode}/{category}"
    
    # Kirim status "Upload Photo" biar kelihatan loading
    await context.bot.send_chat_action(update.effective_chat.id, ChatAction.UPLOAD_PHOTO)
    
    try:
        # Request ke API
        data = await fetch_json(url)
        
        if data and 'url' in data:
            img_url = data['url']
            
            # Caption Cantik
            caption = f"🔞 <b>{category.upper()}</b>" if mode == "nsfw" else f"🌸 <b>{category.upper()}</b>"
            
            # Cek apakah GIF atau Gambar biasa
            if img_url.endswith(".gif"):
                await update.message.reply_animation(img_url, caption=caption, parse_mode=ParseMode.HTML)
            else:
                await update.message.reply_photo(img_url, caption=caption, parse_mode=ParseMode.HTML)
        else:
            await update.message.reply_text("❌ <b>Error:</b> API Server Busy / Image Not Found.", parse_mode=ParseMode.HTML)
            
    except Exception as e:
        await update.message.reply_text(f"⚠️ <b>System Error:</b> {e}", parse_mode=ParseMode.HTML)

# ==========================================
# 🎨 AI IMAGE GENERATOR (SMART MODEL + CLEAN STYLE)
# ==========================================
async def img_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # 1. Cek Input
    if not context.args:
        await update.message.reply_text("⚠️ <b>Usage:</b> <code>/img kucing terbang</code>", parse_mode=ParseMode.HTML)
        return

    prompt = " ".join(context.args)
    
    # Kirim status "Upload Photo"
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action=ChatAction.UPLOAD_PHOTO)
    msg = await update.message.reply_text("🎨 <b>Sedang melukis...</b>", parse_mode=ParseMode.HTML)

    try:
        # 2. LOGIKA SMART MODEL
        # Kalau user minta anime, ganti model biar hasilnya jejepangan
        if "anime" in prompt.lower() or "waifu" in prompt.lower():
            model = "midjourney" # Model ini lebih bagus buat art/anime
            style_name = "Anime/Art 2D"
        else:
            model = "flux" # Model ini paling bagus buat foto realistis
            style_name = "Flux Realism"

        # 3. Proses URL
        encoded_prompt = urllib.parse.quote(prompt)
        seed = random.randint(1, 999999)
        
        # Tambahkan parameter &enhance=true biar gambar lebih detail
        img_url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=1024&height=1024&seed={seed}&nologo=true&model={model}&enhance=true"

        # 4. TAMPILAN CLEAN MONO (Tanpa Garis)
        caption = (
            f"<b>AI Image Generator</b> 🎨\n\n"
            f"<b>Prompt</b> ⇾ <code>{html.escape(prompt)}</code>\n"
            f"<b>Model</b> ⇾ <code>{style_name}</code>\n"
            f"<b>Status</b> ⇾ <code>Generated ✅</code>\n\n"
            f"🤖 <i>Powered by Oktacomel</i>"
        )

        await update.message.reply_photo(img_url, caption=caption, parse_mode=ParseMode.HTML)
        await msg.delete()

    except Exception as e:
        await msg.edit_text(f"❌ <b>Error:</b> {str(e)}", parse_mode=ParseMode.HTML)

# ==========================================
# 🗣️ TEXT TO SPEECH GOOGLE (/tts)
# ==========================================
async def tts_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) < 2:
        await update.message.reply_text("⚠️ <b>Usage:</b> <code>/tts id Halo dunia</code>\nKode bahasa: id, en, ja, ko, ar", parse_mode=ParseMode.HTML)
        return

    lang = context.args[0] # Kode bahasa (id, en, dll)
    text = " ".join(context.args[1:])
    
    await context.bot.send_chat_action(update.effective_chat.id, ChatAction.UPLOAD_VOICE)

    try:
        # Generate Suara
        tts = gTTS(text=text, lang=lang)
        filename = f"voice_{update.effective_user.id}.mp3"
        tts.save(filename)
        
        # Kirim File
        await update.message.reply_audio(filename, title="Okta TTS", performer="Google Voice")
        
        # Hapus File Sampah
        os.remove(filename)
        
    except ValueError:
        await update.message.reply_text("❌ Bahasa tidak didukung. Coba: id, en, ja.", parse_mode=ParseMode.HTML)
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {e}", parse_mode=ParseMode.HTML)

# ==========================================
# 🌐 TRANSLATE COMMAND (100+ LANGUAGES)
# ==========================================
async def tr_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # 1. Cek Format Input
    if len(context.args) < 2:
        await update.message.reply_text(
            "⚠️ <b>Usage:</b> <code>/tr [kode] [teks]</code>\n\n"
            "<b>Contoh Populer:</b>\n"
            "• <code>/tr id Good Morning</code> (Ke Indo)\n"
            "• <code>/tr en Aku cinta kamu</code> (Ke Inggris)\n"
            "• <code>/tr ar Selamat Pagi</code> (Ke Arab)\n"
            "• <code>/tr ja Terima kasih</code> (Ke Jepang)", 
            parse_mode=ParseMode.HTML
        )
        return

    target_lang = context.args[0].lower() # Kode bahasa
    text_to_tr = " ".join(context.args[1:]) # Teksnya
    
    await context.bot.send_chat_action(update.effective_chat.id, ChatAction.TYPING)

    try:
        # 2. Proses Translate (Otomatis deteksi bahasa asal)
        translator = GoogleTranslator(source='auto', target=target_lang)
        translated = translator.translate(text_to_tr)
        
        # 3. Tampilan Hasil (Rapi)
        res = (
            f"🌐 <b>TRANSLATE RESULT</b> ({target_lang.upper()})\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"🔤 <b>Asli:</b> <i>{html.escape(text_to_tr)}</i>\n"
            f"🔠 <b>Hasil:</b> <code>{html.escape(translated)}</code>\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"🤖 <i>Powered by Google Translate</i>"
        )
        await update.message.reply_text(res, parse_mode=ParseMode.HTML)

    except Exception as e:
        error_msg = str(e)
        
        # Jika Error (Biasanya karena salah kode bahasa)
        # Kita kasih daftar kode negara yang LENGKAP di sini
        if "supported" in error_msg.lower() or "invalid" in error_msg.lower():
            await update.message.reply_text(
                f"❌ <b>Kode Bahasa '{target_lang}' Tidak Dikenal!</b>\n\n"
                "Gunakan kode 2 huruf (ISO 639-1). Contoh:\n"
                "🇮🇩 Indo: <code>id</code>\n"
                "🇺🇸 Inggris: <code>en</code>\n"
                "🇸🇦 Arab: <code>ar</code>\n"
                "🇯🇵 Jepang: <code>ja</code>\n"
                "🇰🇷 Korea: <code>ko</code>\n"
                "🇨🇳 China: <code>zh-CN</code>\n"
                "🇷🇺 Rusia: <code>ru</code>\n"
                "🇪🇸 Spanyol: <code>es</code>\n"
                "🇫🇷 Perancis: <code>fr</code>\n"
                "🇩🇪 Jerman: <code>de</code>\n"
                "🇹🇭 Thailand: <code>th</code>\n"
                "🇲🇾 Malaysia: <code>ms</code>\n\n"
                "<i>Dan masih banyak lagi!</i>",
                parse_mode=ParseMode.HTML
            )
        else:
            await update.message.reply_text(f"❌ <b>System Error:</b> {error_msg}", parse_mode=ParseMode.HTML)

# ==========================================
# 💱 CURRENCY CONVERTER (USDT <-> IDR)
# ==========================================
async def convert_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # 1. Cek Input User (Harus 3 kata: Jumlah - Dari - Ke)
    if len(context.args) < 3:
        await update.message.reply_text(
            "⚠️ <b>Cara Pakai:</b> <code>/convert [Jumlah] [Dari] [Ke]</code>\n\n"
            "<b>Contoh:</b>\n"
            "• <code>/convert 10 USDT IDR</code>\n"
            "• <code>/convert 100 USD IDR</code>\n"
            "• <code>/convert 1 BTC USD</code>",
            parse_mode=ParseMode.HTML
        )
        return

    # 2. Parsing Data
    try:
        amount = float(context.args[0]) # Jumlah (misal: 10)
        base_curr = context.args[1].upper() # Dari (misal: USDT)
        target_curr = context.args[2].upper()   # Ke (misal: IDR)
    except ValueError:
        await update.message.reply_text("❌ <b>Error:</b> Jumlah harus berupa angka (contoh: 10 atau 10.5).", parse_mode=ParseMode.HTML)
        return

    # Loading Message
    msg = await update.message.reply_text(f"💱 <b>Menghitung {base_curr} ke {target_curr}...</b>", parse_mode=ParseMode.HTML)

    try:
        # 3. Request ke API Coinbase (Gratis & Akurat untuk USDT)
        url = f"https://api.coinbase.com/v2/exchange-rates?currency={base_curr}"
        
        # Gunakan requests (sesuai library yang kamu punya)
        r = requests.get(url)
        data = r.json()

        # 4. Validasi Response
        if 'data' not in data:
            await msg.edit_text(f"❌ Mata uang <b>{base_curr}</b> tidak ditemukan.", parse_mode=ParseMode.HTML)
            return

        rates = data['data']['rates']
        
        if target_curr not in rates:
            await msg.edit_text(f"❌ Tidak bisa konversi ke <b>{target_curr}</b>.", parse_mode=ParseMode.HTML)
            return

        # 5. Hitung Hasil
        rate_value = float(rates[target_curr])
        result_value = amount * rate_value

        # Format Angka (Pemisah ribuan: 15,000.00)
        formatted_result = f"{result_value:,.2f}" 
        formatted_rate = f"{rate_value:,.2f}"

        # 6. Tampilan Hasil (Branding Oktacomel)
        txt = (
            f"💱 <b>OKTACOMEL CONVERTER</b>\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"💸 <b>Input:</b> {amount} {base_curr}\n"
            f"💰 <b>Hasil:</b> {formatted_result} {target_curr}\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"📈 <b>Rate:</b> 1 {base_curr} = {formatted_rate} {target_curr}\n"
            f"🤖 <i>Live Data by Coinbase</i>"
        )
        
        await msg.edit_text(txt, parse_mode=ParseMode.HTML)

    except Exception as e:
        await msg.edit_text(f"❌ <b>System Error:</b> {str(e)}", parse_mode=ParseMode.HTML)

# ==========================================
# 🪙 CRYPTO PRICE (BRANDED OKTACOMEL)
# ==========================================
async def crypto_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("⚠️ <b>Usage:</b> <code>/crypto btc</code>", parse_mode=ParseMode.HTML)
        return
    
    symbol = context.args[0].upper()
    pair = f"{symbol}USDT"
    
    # Gunakan API Binance Ticker 24hr
    url = f"https://api.binance.com/api/v3/ticker/24hr?symbol={pair}"
    
    msg = await update.message.reply_text(f"⏳ <b>Analyzing {symbol} market...</b>", parse_mode=ParseMode.HTML)
    
    try:
        d = await fetch_json(url)
        
        if d and 'symbol' in d:
            # --- AMBIL DATA ---
            last_price = float(d['lastPrice'])
            ask_price = float(d['askPrice'])
            bid_price = float(d['bidPrice'])
            high_24h = float(d['highPrice'])
            low_24h = float(d['lowPrice'])
            change_p = float(d['priceChangePercent'])
            vol = float(d['quoteVolume'])
            
            # --- LOGIKA TREN ---
            if change_p >= 5.0:
                trend = "🚀 BULLISH (Strong Buy)"
                emoji = "🟢"
            elif 0.5 <= change_p < 5.0:
                trend = "📈 UPTREND (Buy)"
                emoji = "🟢"
            elif -5.0 < change_p <= -0.5:
                trend = "📉 DOWNTREND (Sell)"
                emoji = "🔴"
            elif change_p <= -5.0:
                trend = "🩸 BEARISH (Strong Sell)"
                emoji = "🔴"
            else:
                trend = "⚖️ SIDEWAYS (Wait)"
                emoji = "🟡"

            def fmt(num): return f"{num:,.2f}" if num > 1 else f"{num:,.6f}"

            # --- TAMPILAN BRANDED OKTACOMEL ---
            txt = (
                f"🪙 <b>MARKET SNAPSHOT: {symbol}/USDT</b>\n"
                f"━━━━━━━━━━━━━━━━━━━━\n"
                f"💰 <b>Price:</b> <code>${fmt(last_price)}</code>\n"
                f"📊 <b>Trend:</b> {emoji} {trend}\n"
                f"📉 <b>Change 24h:</b> {change_p}%\n\n"
                
                f"🛒 <b>ORDER BOOK INFO:</b>\n"
                f"• <b>Buy Zone (Ask):</b> ${fmt(ask_price)}\n"
                f"• <b>Sell Zone (Bid):</b> ${fmt(bid_price)}\n\n"
                
                f"📊 <b>24H STATISTICS:</b>\n"
                f"• High: ${fmt(high_24h)}\n"
                f"• Low:  ${fmt(low_24h)}\n"
                f"• Vol:  ${vol:,.0f} USDT\n"
                f"━━━━━━━━━━━━━━━━━━━━\n"
                f"🐈 <i>Data Realtime by Oktacomel</i>" 
            )
            await msg.edit_text(txt, parse_mode=ParseMode.HTML)
        else:
            await msg.edit_text("❌ Koin tidak ditemukan.")
            
    except Exception as e:
        await msg.edit_text(f"❌ Error: {e}")

# ==========================================
# 📈 STOCK / SAHAM (PRO VERSION)
# ==========================================
async def stock_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text(
            "⚠️ <b>Usage:</b> <code>/sha BBCA</code> (Indo) or <code>/sha AAPL</code> (US)\n"
            "<i>Tips: Otomatis deteksi saham Indo (.JK)</i>", 
            parse_mode=ParseMode.HTML
        )
        return
    
    ticker = context.args[0].upper()
    
    # Auto-detect Indo Stocks (4 Huruf tanpa titik -> .JK)
    if len(ticker) == 4 and "." not in ticker and not ticker.isdigit():
        ticker = f"{ticker}.JK"
    
    msg = await update.message.reply_text(f"⏳ <b>Analyzing {ticker} market...</b>", parse_mode=ParseMode.HTML)
    
    # API Yahoo Finance
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?interval=1d&range=1d"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/110.0.0.0 Safari/537.36"}

    try:
        d = await fetch_json(url, headers=headers)
        
        if d and d['chart']['result']:
            meta = d['chart']['result'][0]['meta']
            
            # --- AMBIL DATA ---
            price = meta['regularMarketPrice']
            prev_close = meta['chartPreviousClose']
            open_price = meta.get('regularMarketOpen', 0)
            day_high = meta.get('regularMarketDayHigh', 0)
            day_low = meta.get('regularMarketDayLow', 0)
            vol = meta.get('regularMarketVolume', 0)
            currency = meta.get('currency', 'IDR')
            
            # --- HITUNG PERUBAHAN ---
            change = price - prev_close
            change_p = (change / prev_close) * 100
            
            # --- LOGIKA TREN (SIGNAL) ---
            if change_p >= 2.0:
                trend = "🚀 BULLISH (Strong Buy)"
                emoji = "🟢"
            elif 0.0 < change_p < 2.0:
                trend = "📈 UPTREND (Buy)"
                emoji = "🟢"
            elif -2.0 < change_p <= 0.0:
                trend = "📉 DOWNTREND (Sell)"
                emoji = "🔴"
            elif change_p <= -2.0:
                trend = "🩸 BEARISH (Strong Sell)"
                emoji = "🔴"
            else:
                trend = "⚖️ SIDEWAYS (Wait)"
                emoji = "🟡"

            # Format Volume (Jutaan/Milyar)
            def fmt_vol(num):
                if num > 1_000_000_000: return f"{num/1_000_000_000:.2f}B"
                if num > 1_000_000: return f"{num/1_000_000:.2f}M"
                return f"{num:,.0f}"

            # --- TAMPILAN KEREN ---
            txt = (
                f"📈 <b>STOCK MARKET: {ticker}</b>\n"
                f"━━━━━━━━━━━━━━━━━━━━\n"
                f"💵 <b>Price:</b> <code>{currency} {price:,.2f}</code>\n"
                f"📊 <b>Trend:</b> {emoji} {trend}\n"
                f"📉 <b>Change:</b> {change:,.2f} ({change_p:.2f}%)\n\n"
                
                f"📊 <b>DAILY STATS:</b>\n"
                f"• Open: {price:,.2f}\n"
                f"• High: {day_high:,.2f}\n"
                f"• Low:  {day_low:,.2f}\n"
                f"• Vol:  {fmt_vol(vol)}\n"
                f"━━━━━━━━━━━━━━━━━━━━\n"
                f"🐈 <i>Data Realtime by Oktacomel</i>"
            )
            await msg.edit_text(txt, parse_mode=ParseMode.HTML)
        else:
            await msg.edit_text("❌ Saham tidak ditemukan. Cek kode emitennya.")
            
    except Exception as e:
        await msg.edit_text(f"❌ Error: {e}")

# ==========================================
# 👑 ADMIN: ADD PREMIUM USER
# ==========================================
async def addprem_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Hanya Owner yang bisa pakai command ini
    if update.effective_user.id != OWNER_ID: return

    if not context.args:
        await update.message.reply_text("Format: `/addprem user_id`", parse_mode=ParseMode.HTML)
        return

    try:
        target_id = int(context.args[0])
        async with aiosqlite.connect(DB_NAME) as db:
            await db.execute("INSERT OR IGNORE INTO premium_users (user_id) VALUES (?)", (target_id,))
            await db.commit()
        await update.message.reply_text(f"✅ User <code>{target_id}</code> is now <b>PREMIUM</b>.", parse_mode=ParseMode.HTML)
    except ValueError:
        await update.message.reply_text("❌ ID harus angka.")

# ==========================================
# 🧠 ARTIFICIAL INTELLIGENCE (CLEAN STYLE)
# ==========================================
async def ai_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # 1. Cek Input
    if not context.args:
        await update.message.reply_text(
            "⚠️ <b>Usage:</b> <code>/ai pertanyaan</code>\n"
            "<i>Contoh: /ai Siapa presiden indonesia sekarang?</i>", 
            parse_mode=ParseMode.HTML
        )
        return

    query = " ".join(context.args)
    
    # Kirim status Typing
    await context.bot.send_chat_action(update.effective_chat.id, ChatAction.TYPING)

    # 2. Config API You.com
    YOU_API_KEY = "ydc-sk-bed2817fb30a0e5d-dRsTHImbdhWGQFPX648byV9OwYrE75I2-c5fae62b"
    url = "https://api.ydc-index.io/rag"
    
    headers = {"X-API-Key": YOU_API_KEY}
    params = {"query": query, "use_snippets": True}

    try:
        # 3. Request ke You.com
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.get(url, headers=headers, params=params)
            data = response.json()
            
            if 'answer' in data:
                result_text = data['answer']
            else:
                result_text = "Maaf, tidak ada data."

        # 4. FORMATTING KODE (Smart Code Block)
        parts = result_text.split("```")
        formatted_text = ""

        for i, part in enumerate(parts):
            if i % 2 == 0:
                formatted_text += html.escape(part)
            else:
                code_content = html.escape(part)
                if "\n" in code_content:
                    first_line, rest = code_content.split("\n", 1)
                    if len(first_line) < 15: 
                        code_content = rest
                    else:
                        code_content = code_content
                
                # Bungkus Kotak Koding
                formatted_text += f"<pre>{code_content.strip()}</pre>"

        # 5. TAMPILAN BERSIH (NO GARIS)
        reply = (
            f"<b>OKTACOMEL SMART AI</b> 🧠\n\n"
            f"{formatted_text}\n\n"
            f"🤖 <i>Powered by Oktacomel</i>"
        )
        
        await update.message.reply_text(reply, parse_mode=ParseMode.HTML)

    except Exception as e:
        await update.message.reply_text(f"❌ <b>AI Error:</b> {str(e)}", parse_mode=ParseMode.HTML)

# ==========================================
# 🔥 DATABASE TRUTH OR DARE (ULTIMATE SPICY MIX)
# ==========================================
LIST_TRUTH = [
    # --- LEVEL AMAN / FUN ---
    "Siapa mantan yang paling susah kamu lupain?",
    "Hal paling memalukan apa yang pernah kamu lakuin di depan umum?",
    "Kapan terakhir kali kamu ngompol?",
    "Siapa orang di grup ini yang pengen kamu jadiin pacar?",
    "Apa kebohongan terbesar yang pernah kamu bilang ke orang tua?",
    "What is your biggest fear?",
    "Pernah stalk sosmed mantan gak? Kapan terakhir?",
    "Who is your celebrity crush?",
    "Kalau besok kiamat, siapa orang terakhir yang mau kamu hubungi?",
    "Pernah naksir pacar teman sendiri gak? Jujur!",
    "Apa aib masa kecil yang gak pernah kamu lupain?",
    "Sebutkan 3 hal yang bikin kamu ilfeel sama lawan jenis.",
    "Siapa member grup ini yang paling ganteng/cantik menurutmu?",
    "Pernah gak mandi berapa hari paling lama?",
    
    # --- LEVEL PEDAS / 18+ / 21+ ---
    "Pernah kirim pap (foto) naked/seksi ke siapa aja?",
    "Apa fantasi terliar kamu yang belum kesampaian?",
    "What's your favorite position?",
    "Pernah ciuman sama sesama jenis? (Jujur!)",
    "Sebutkan 1 bagian tubuh lawan jenis yang paling bikin kamu sange!",
    "Pernah 'main' di tempat umum gak? Dimana?",
    "What turns you on the most?",
    "Pernah selingkuh atau jadi selingkuhan? Ceritain!",
    "Ukuran itu penting gak menurut kamu?",
    "Pernah one night stand (ONS)?",
    "Siapa orang di kontak HP kamu yang pengen banget kamu ajak 'tidur'?",
    "Have you ever sent a nude? To whom?",
    "Pernah nonton bokep bareng temen? Siapa?",
    "Apa warna celana dalam yang kamu pakai sekarang?",
    "Do you prefer lights on or lights off?",
    "Pernah 'main' sambil direkam video gak?",
    "Bagian tubuh mana dari kamu yang paling sensitif kalau disentuh?",
    "Suka yang kasar (rough) atau lembut (soft)?",
    "Pernah mimpi basah mikirin teman sendiri? Siapa?",
    "Have you ever faked an orgasm?",
    "Pernah ketahuan lagi nonton bokep atau masturbasi gak?",
    "Sebutkan tempat paling aneh yang pernah kamu pakai buat 'main'!",
    "Suka dirty talk gak pas lagi main?",
    "Pernah punya FWB (Friends with Benefits)?",
    "Kalau bisa milih member grup ini buat one night stand, pilih siapa?",
    "Pernah 'main' bertiga (threesome) atau pengen nyoba?",
    "Do you like giving or receiving oral more?",
    "Pernah nyoba mainan dewasa (sex toys)?",
    "Apa hal ter-nakal yang pernah kamu lakuin di sekolah/kampus/kantor?",
    "Berapa ronde rekor terkuat kamu?"
]

LIST_DARE = [
    # --- LEVEL AMAN / FUN ---
    "Kirim screenshot chat terakhir sama doi/pacar.",
    "Telpon mantan sekarang, bilang 'Aku kangen'. (Speaker on)",
    "Ganti foto profil WA/Tele jadi foto aib kamu selama 1 jam.",
    "Chat random contact di HP kamu, bilang 'Aku hamil anak kamu' atau 'Tanggung jawab!'.",
    "Nyanyi lagu potong bebek angsa tapi huruf vokal diganti 'O'. (VN)",
    "Send a voice note singing your favorite song.",
    "Kirim selfie muka jelek (ugly face) sekarang!",
    "Chat orang tua kamu bilang 'Aku mau nikah besok'.",
    "Prank call teman kamu, pura-pura pinjam duit 10 juta.",
    "Ketik nama kamu pakai hidung, kirim hasilnya kesini.",
    "Screenshot history YouTube terakhir kamu.",
    
    # --- LEVEL PEDAS / 18+ / 21+ ---
    "Desah (moan) di voice note sekarang, durasi minimal 5 detik!",
    "Kirim foto paha (thigh pic) sekarang di grup! (No face gapapa)",
    "Chat mantan kamu: 'Badan kamu makin bagus deh', kirim ss kesini.",
    "Cium layar HP kamu sambil di-videoin orang lain/mirror selfie.",
    "Tulis nama member grup ini di bagian tubuh kamu (dada/paha), foto & kirim.",
    "VN bilang 'Ahhh sakit mas...' dengan nada mendesah.",
    "Kirim foto gaya paling seksi yang kamu punya di galeri.",
    "Goyangkan pantat (twerking) divideoin 5 detik, kirim kesini (boleh blur muka).",
    "Chat crush kamu bilang: 'I want you inside me' atau 'I want you so bad'.",
    "Kirim foto bibir kamu pose nyium (duck face) seksi.",
    "Jilat barang di dekatmu (botol/pulpen) dengan gaya menggoda, kirim videonya.",
    "Foto leher/tulang selangka (collarbone) kamu, kirim sini.",
    "VN suara kamu lagi mendesah sebut nama Admin grup ini.",
    "Kirim foto perut/abs kamu (boleh angkat baju dikit).",
    "Chat pacar/mantan: 'Lagi pengen nih, kerumah yuk', ss balasannya.",
    "Cari foto paling seksi di IG/Twitter, jadikan PP Telegram selama 30 menit.",
    "Pegang bagian sensitif kamu (dari luar baju) sambil mirror selfie.",
    "Buat status WA/Story: 'Lagi sange banget nih, butuh bantuan', tahan 10 menit.",
    "VN bilang: 'Daddy, I've been a bad girl/boy' dengan suara menggoda.",
    "Foto kaki (feet) kamu pose cantik/ganteng.",
    "Pilih satu member grup, chat pribadi bilang fantasi jorok kamu tentang dia.",
    "Buka kancing baju teratas kamu, foto dan kirim sini."
]


# ==========================================
# 🔥 TRUTH OR DARE COMMAND (FUNCTIONS)
# ==========================================

# 1. Menu Utama /tod
async def tod_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Menu Pilihan
    keyboard = [
        [
            InlineKeyboardButton("🧠 TRUTH (JUJUR)", callback_data='tod_truth'),
            InlineKeyboardButton("🔥 DARE (TANTANGAN)", callback_data='tod_dare')
        ],
        [InlineKeyboardButton("❌ Tutup", callback_data='tod_close')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    txt = (
        f"<b>OKTACOMEL ToD</b> 🎲\n\n"
        f"Siap malu? Siap jujur? Atau siap sange?\n"
        f"Pilih nasibmu sekarang!\n\n"
        f"⚠️ <i>Warning: Konten Dewasa/Keras!</i>"
    )
    
    if update.message:
        await update.message.reply_text(txt, reply_markup=reply_markup, parse_mode=ParseMode.HTML)
    else:
        await update.callback_query.message.edit_text(txt, reply_markup=reply_markup, parse_mode=ParseMode.HTML)

# 2. Handler Tombol (Truth/Dare/Close)
async def tod_button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    data = query.data
    
    if data == 'tod_close':
        await query.message.delete()
        return

    # Logika Random Pick
    if data == 'tod_truth':
        theme = "<b>TRUTH TIME!</b> 🧠"
        question = random.choice(LIST_TRUTH)
    elif data == 'tod_dare':
        theme = "<b>DARE TIME!</b> 🔥"
        question = random.choice(LIST_DARE)
    else:
        return

    # Tombol Next
    keyboard = [
        [InlineKeyboardButton("🔄 Spin Lagi", callback_data='tod_again')],
        [InlineKeyboardButton("❌ Tutup", callback_data='tod_close')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    res = (
        f"{theme}\n\n"
        f"<code>{html.escape(question)}</code>\n\n"
        f"🤖 <i>Harus dilakuin! Jangan cemen!</i>"
    )
    
    await query.message.edit_text(res, reply_markup=reply_markup, parse_mode=ParseMode.HTML)

# 3. Handler Tombol Spin Lagi (INI YANG TADI HILANG)
async def tod_again_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Balik ke menu awal
    await tod_command(update, context)

# ==========================================
# 💳 CC CHECKER (SIMULATION WITH REAL BIN)
# ==========================================
async def chk_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Cek Input
    if not context.args:
        await update.message.reply_text("⚠️ <b>Usage:</b> <code>/chk cc|mm|yy|cvv</code>", parse_mode=ParseMode.HTML)
        return

    input_data = context.args[0]
    
    # Animasi Loading
    msg = await update.message.reply_text("<b>[↯] Waiting for Result...</b>", parse_mode=ParseMode.HTML)
    
    start_time = time.time()
    
    # 1. Parsing Data Kartu (CC|MM|YY|CVV)
    # Ganti semua pemisah jadi | biar gampang
    clean_input = input_data.replace("/", "|").replace(":", "|").replace(" ", "|")
    splits = clean_input.split("|")
    
    if len(splits) < 4:
        # Jika user cuma masukin CC doang, kita kasih dummy data biar gak error
        cc = splits[0]
        mes, ano, cvv = "xx", "xxxx", "xxx"
    else:
        cc = splits[0]
        mes = splits[1]
        ano = splits[2]
        cvv = splits[3]

    # Ambil 6 digit BIN
    bin_code = cc[:6]
    
    # 2. Cek BIN Asli (Pakai API yang sudah ada di botmu)
    try:
        r = await fetch_json(f"{BIN_API}/{bin_code}")
        if r and 'brand' in r:
            scheme = str(r.get('scheme', 'UNKNOWN')).upper()
            type_c = str(r.get('type', 'UNKNOWN')).upper()
            level = str(r.get('level', 'UNKNOWN')).upper()
            bank = str(r.get('bank', 'UNKNOWN')).upper()
            country = str(r.get('country_name', 'UNKNOWN')).upper()
            flag = r.get('country_flag', '')
        else:
            scheme, type_c, level, bank, country, flag = "UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN", ""
    except:
        scheme, type_c, level, bank, country, flag = "UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN", ""

    # 3. Simulasi Gateway Response (Disini logika 'Bohongan'-nya)
    # Kita buat seolah-olah dia ngecek ke Braintree
    await asyncio.sleep(random.uniform(2, 5)) # Delay biar kayak lagi mikir (2-5 detik)
    
    # Daftar kemungkinan respon (Bisa kamu tambah)
    responses = [
        ("Declined ❌", "RISK: Retry this BIN later."),
        ("Declined ❌", "Insufficient Funds"),
        ("Declined ❌", "Do Not Honor"),
        ("Approved ✅", "CVV LIVE"), # Kecilkan kemungkinan approved biar real
        ("Approved ✅", "Charged $10")
    ]
    
    # Random pilih status (80% Declined, 20% Approved - biar realistis)
    # Ubah logic ini kalau mau selalu approved (tapi jadi gak seru)
    is_live = random.choices([True, False], weights=[10, 90])[0] 
    
    if is_live:
        status_header = "𝐀𝐩𝐩𝐫𝐨𝐯𝐞𝐝 ✅"
        gw_resp = "Charged Success"
    else:
        status_header = "𝐃𝐞𝐜𝐥𝐢𝐧𝐞𝐝 ❌"
        gw_resp = random.choice(responses)[1]

    # Hitung waktu
    end_time = time.time()
    taken = round(end_time - start_time, 2)

    # 4. Susun Pesan (Sesuai Request Font & Style)
    result_text = (
        f"{status_header}\n\n"
        f"𝗖𝗮𝗿𝗱: <code>{cc}|{mes}|{ano}|{cvv}</code>\n\n"
        f"𝐆𝐚𝐭𝐞𝐰𝐚𝐲: Braintree Premium\n"
        f"𝐑𝐞𝐬𝐩𝐨𝐧𝐬𝐞: {gw_resp}\n\n"
        f"𝗜𝗻𝗳𝗼: {scheme} - {type_c} - {level}\n"
        f"𝐈𝐬𝐬𝐮𝐞𝐫: {bank}\n"
        f"𝐂𝐨𝐮𝐧𝐭𝐫𝐲: {country} {flag}\n\n"
        f"𝗧𝗶𝗺𝗲: {taken} 𝐬𝐞𝐜𝐨𝐧𝐝𝐬"
    )
    
    await msg.edit_text(result_text, parse_mode=ParseMode.HTML)


# ==========================================
# 🔢 BIN EXTRAPOLATION (/extrap)
# ==========================================
async def extrap_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    if not args:
        await update.message.reply_text("⚠️ <b>Usage:</b> <code>/extrap 454321</code> or <code>/extrap 454321|05|2026</code>", parse_mode=ParseMode.HTML)
        return

    input_data = args[0]
    
    # Default jumlah generate extrap (standar 5 - 10)
    amount = 5
    if len(args) > 1 and args[1].isdigit():
        amount = int(args[1])
        if amount > 20: amount = 20 # Limit biar gak spam

    msg = await update.message.reply_text("⏳ <b>Extrapolating...</b>", parse_mode=ParseMode.HTML)

    # --- 1. NORMALISASI INPUT (CUSTOM SUPPORT) ---
    # Ganti semua pemisah (/ : spasi) menjadi | agar mudah diproses
    normalized_input = input_data.replace("/", "|").replace(":", "|").replace(" ", "|")
    splits = normalized_input.split("|")
    
    # Ambil data sesuai urutan (Support Custom Format)
    cc = splits[0] if len(splits) > 0 else 'x'
    mes = splits[1] if len(splits) > 1 and splits[1].isdigit() else 'x'
    ano = splits[2] if len(splits) > 2 and splits[2].isdigit() else 'x'
    cvv = splits[3] if len(splits) > 3 and splits[3].isdigit() else 'x'

    # Ambil 6 digit BIN untuk lookup info
    clean_bin = cc.lower().replace('x', '')[:6]

    if not clean_bin.isdigit() or len(clean_bin) < 6:
        await msg.edit_text("❌ BIN Invalid.")
        return

    # --- 2. FETCH BIN INFO ---
    try:
        r = await fetch_json(f"{BIN_API}/{clean_bin}")
        if r and 'brand' in r:
            # Format Info: BRAND - TYPE - LEVEL
            info_str = f"{str(r.get('brand')).upper()} - {str(r.get('type')).upper()} - {str(r.get('level')).upper()}"
            bank = str(r.get('bank', 'UNKNOWN')).upper()
            country = f"{str(r.get('country_name')).upper()} {r.get('country_flag','')}"
        else:
            info_str, bank, country = "UNKNOWN", "UNKNOWN", "UNKNOWN"
    except: 
        info_str, bank, country = "ERROR", "ERROR", "ERROR"

    # --- 3. GENERATE CARDS (Pakai fungsi cc_gen yg sudah ada) ---
    # Kita generate agak banyak dulu, nanti ambil sesuai amount
    generated_list = cc_gen(cc, mes, ano, cvv, amount)

    # --- 4. FORMATTING OUTPUT (SESUAI REQUEST) ---
    result_body = ""
    for card in generated_list:
        # Format cc_gen biasanya: CC|MM|YYYY|CVV
        # Kita pecah biar tampilannya sesuai request
        c_split = card.split("|")
        c_num = c_split[0]
        c_date_cvv = f"{c_split[1]}|{c_split[2]}|{c_split[3]}"
        
        # Susun tampilan per kartu
        result_body += f"<code>{c_num}</code>\n<code>{c_date_cvv}</code>\n\n"

    # Teks Akhir
    final_text = (
        f"<b>𝗕𝗜𝗡  →</b> <code>{clean_bin}</code>\n"
        f"<b>𝗔𝗺𝗼𝘂𝗻𝘁 →</b> {amount}\n\n"
        f"{result_body}"
        f"<b>Generation Type:</b> Luhn-Based BIN Extrapolation\n"
        f"<b>𝗜𝗻𝗳𝗼:</b> {info_str}\n"
        f"<b>𝐈𝐬𝐬𝐮𝐞𝐫:</b> {bank}\n"
        f"<b>𝗖𝗼𝘂𝗻𝘁𝗿𝘆:</b> {country}"
    )

    await msg.edit_text(final_text, parse_mode=ParseMode.HTML)

# ==========================================
# 🛡️ PROXY CHECKER (ENGLISH VERSION)
# ==========================================
async def proxy_check_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # 1. Parsing Input
    proxies_to_check = []

    if context.args:
        proxies_to_check = context.args
    elif update.message.reply_to_message and update.message.reply_to_message.text:
        # Get from replied message
        raw_text = update.message.reply_to_message.text
        proxies_to_check = raw_text.replace("\n", " ").split()
    else:
        await update.message.reply_text(
            "⚠️ <b>Usage:</b>\n"
            "1. <code>/proxy ip:port</code> (Single)\n"
            "2. <code>/proxy ip:port ip:port</code> (Multiple)\n"
            "3. Or <b>Reply</b> to a list of proxies with <code>/proxy</code>\n\n"
            "<i>Max 10 proxies per check.</i>",
            parse_mode=ParseMode.HTML
        )
        return

    # 2. Limit Max 10 Proxies
    if len(proxies_to_check) > 10:
        await update.message.reply_text("❌ <b>Limit Reached:</b> Max 10 proxies allowed per check.", parse_mode=ParseMode.HTML)
        return

    # Loading Message
    msg = await update.message.reply_text(f"⏳ <b>Checking {len(proxies_to_check)} Proxies...</b>", parse_mode=ParseMode.HTML)

    # 3. Async Check Function
    async def check_single_proxy(proxy_str):
        # Ensure http:// prefix
        if not proxy_str.startswith("http"):
            proxy_url = f"http://{proxy_str}"
        else:
            proxy_url = proxy_str
        
        # Clean display format
        display_proxy = proxy_str.split("@")[-1] if "@" in proxy_str else proxy_str
        
        try:
            start_time = time.time()
            async with httpx.AsyncClient(proxies=proxy_url, timeout=10) as client:
                # Test connection to Google/Httpbin
                resp = await client.get("http://httpbin.org/ip")
                
                if resp.status_code == 200:
                    latency = int((time.time() - start_time) * 1000)
                    origin_ip = resp.json().get('origin', 'Hidden')
                    return True, display_proxy, latency, origin_ip
                else:
                    return False, display_proxy, 0, "Error"
        except:
            return False, display_proxy, 0, "Dead"

    # 4. Run Parallel Checks
    tasks = [check_single_proxy(p) for p in proxies_to_check]
    results = await asyncio.gather(*tasks)

    # 5. Build Report
    report_lines = []
    live_count = 0
    
    for is_live, proxy, ping, ip in results:
        if is_live:
            live_count += 1
            status = f"✅ <b>LIVE</b> | 📶 {ping}ms"
            detail = f"   └ <i>IP: {ip}</i>"
        else:
            status = "❌ <b>DEAD</b>"
            detail = "   └ <i>Connection Timeout</i>"
            
        report_lines.append(f"🔌 <code>{proxy}</code>\n{status}\n{detail}")

    final_text = (
        f"🛡️ <b>OKTACOMEL PROXY CHECKER</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📊 <b>Total:</b> {len(proxies_to_check)} | 🟢 <b>Live:</b> {live_count}\n"
        f"━━━━━━━━━━━━━━━━━━\n\n"
        + "\n\n".join(report_lines) +
        f"\n\n🤖 <i>Powered by Oktacomel System</i>"
    )

    await msg.edit_text(final_text, parse_mode=ParseMode.HTML)

# ==========================================
# 📰 LATEST NEWS (CLEAN MONO STYLE)
# ==========================================
async def news_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Cek Input User
    if not context.args:
        # Default kalau cuma ketik /news -> Cari berita Indonesia
        query = "Berita Terkini Indonesia"
        display_query = "LATEST INDONESIA"
    else:
        query = " ".join(context.args)
        display_query = query.upper()

    # Loading
    await context.bot.send_chat_action(update.effective_chat.id, ChatAction.TYPING)
    
    # --- CONFIG API BARU ---
    YOU_API_KEY = "ydc-sk-8c343df5061908c9-Y33G0BM6MK4cNesKNNtDCYIUgLrS9weV-1e1af4ba"
    url = "https://api.ydc-index.io/news"
    
    headers = {"X-API-Key": YOU_API_KEY}
    # count=3 biar pas, gak kepanjangan di chat
    params = {"q": query, "count": 3} 

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(url, headers=headers, params=params)
            data = response.json()

        if 'news' in data and len(data['news']) > 0:
            news_items = []
            
            for item in data['news']:
                title = item.get('title', 'No Title')
                source = item.get('source', 'Internet')
                # Tanggal berita (biasanya format panjang, kita ambil simpel aja)
                date_raw = item.get('published_date', 'Today')
                link = item.get('url', '#')
                
                # Format Per Item (Clean Mono)
                item_txt = (
                    f"<b>{html.escape(title)}</b>\n"
                    f"Source ⇾ <code>{html.escape(source)}</code>\n"
                    f"Link ⇾ <a href='{link}'>Read Article</a>\n"
                )
                news_items.append(item_txt)

            # Gabungkan Hasil
            body = "\n".join(news_items)
            
            reply = (
                f"<b>NEWS SEARCH</b> 📰\n\n"
                f"<b>Topic</b> ⇾ <code>{html.escape(display_query)}</code>\n\n"
                f"{body}\n"
                f"🤖 <i>Powered by Oktacomel</i>"
            )
            
            # disable_web_page_preview=True biar chat gak penuh gambar thumbnail berita
            await update.message.reply_text(reply, parse_mode=ParseMode.HTML, disable_web_page_preview=True)
            
        else:
            await update.message.reply_text("❌ <b>News Not Found.</b>", parse_mode=ParseMode.HTML)

    except Exception as e:
        await update.message.reply_text(f"❌ <b>Error:</b> {str(e)}", parse_mode=ParseMode.HTML)

# ==========================================
# 💳 STRIPE CHECKOUT SCRAPER (/s)
# ==========================================
async def scrape_stripe_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # 1. Cek Input
    if not context.args:
        await update.message.reply_text("⚠️ <b>Usage:</b> <code>/s https://checkout.stripe.com/xxx</code>", parse_mode=ParseMode.HTML)
        return

    url = context.args[0]
    
    # Validasi URL Stripe
    if "checkout.stripe.com" not in url:
        await update.message.reply_text("❌ <b>Error:</b> Link harus dari <code>checkout.stripe.com</code>", parse_mode=ParseMode.HTML)
        return

    # Hitung waktu proses
    start_time = time.time()
    msg = await update.message.reply_text("⏳ <b>Extracting Stripe Data...</b>", parse_mode=ParseMode.HTML)

    try:
        # 2. Request ke Stripe
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8"
        }
        
        # Ambil Source Code Halaman
        r = requests.get(url, headers=headers, timeout=10)
        content = r.text

        # 3. Ekstraksi Data Pakai Regex
        
        # A. Ambil Session ID
        session_id_match = re.search(r'(cs_(live|test)_[a-zA-Z0-9]+)', url)
        session_id = session_id_match.group(1) if session_id_match else "Not Found"

        # B. Ambil Publishable Key (PK)
        pk_match = re.search(r'(pk_(live|test)_[a-zA-Z0-9]+)', content)
        pk_key = pk_match.group(1) if pk_match else "Not Found"

        # C. Ambil Email
        email_match = re.search(r'([a-zA-Z0-9._-]+@[a-zA-Z0-9._-]+\.[a-zA-Z0-9_-]+)', unquote(url))
        email = email_match.group(1) if email_match else "Not Specified"

        # D. Ambil Amount & Currency
        amount_match = re.search(r'"amount":(\d+)', content)
        currency_match = re.search(r'"currency":"(\w+)"', content)
        
        if amount_match:
            raw_amt = int(amount_match.group(1))
            if raw_amt == 0:
                amount = "0.00 (Auth/Trial)"
            else:
                amount = f"{raw_amt / 100:.2f}"
        else:
            amount = "Unknown"

        currency = currency_match.group(1).upper() if currency_match else "USD"

        # 4. Hitung Waktu & Format Pesan
        process_time = f"{time.time() - start_time:.2f}"
        
        # Branding & Style ala CardSavvy (Bold Sans Unicode)
        txt = (
            f"<b>OKTACOMEL GATE</b> 🔍\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"💳 𝗦𝗲𝘀𝘀𝗶𝗼𝗻 ⇾ <code>{session_id}</code>\n\n"
            f"🔑 𝗞𝗲𝘆 ⇾ <code>{pk_key}</code>\n\n"
            f"📧 𝗘𝗺𝗮𝗶𝗹 ⇾ <code>{email}</code>\n"
            f"🌐 𝗦𝗶𝘁𝗲 ⇾ <code>checkout.stripe.com</code>\n"
            f"💰 𝗔𝗺𝗼𝘂𝗻𝘁 ⇾ <code>{amount} {currency}</code>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"⏱ <b>Time:</b> {process_time}s\n"
            f"🤖 <i>Powered by Oktacomel</i>"
        )

        await msg.edit_text(txt, parse_mode=ParseMode.HTML)

    except Exception as e:
        await msg.edit_text(f"❌ <b>Extraction Failed:</b> {str(e)}", parse_mode=ParseMode.HTML)

# ==========================================
# 🕌 JADWAL SHOLAT MANUAL (FIXED)
# ==========================================
async def sholat_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Default kota
    raw_city = "Jakarta"
    
    # Jika user ketik kota
    if context.args:
        raw_city = " ".join(context.args)
    
    # 1. FIX SPASI: Ubah "Jakarta Selatan" jadi "Jakarta%20Selatan" biar API kebaca
    city_encoded = urllib.parse.quote(raw_city)
        
    url = f"https://api.aladhan.com/v1/timingsByCity?city={city_encoded}&country=Indonesia&method=11"
    
    # 2. FIX BLOKIR: Pura-pura jadi Browser Chrome
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    }
    
    try:
        r = await fetch_json(url, headers=headers)
        
        # Cek apakah sukses (Code 200)
        if r and r.get('code') == 200:
            t = r['data']['timings']
            meta = r['data']['meta']
            
            txt = (
                f"🕌 <b>JADWAL SHOLAT</b>\n"
                f"📍 <b>Kota:</b> {raw_city.upper()}\n"
                f"📅 <b>Tanggal:</b> {meta['date']['readable']}\n"
                f"━━━━━━━━━━━━━━━━\n"
                f"🌌 <b>Subuh:</b> {t['Fajr']}\n"
                f"🌅 <b>Terbit:</b> {t['Sunrise']}\n"
                f"🌞 <b>Dzuhur:</b> {t['Dhuhr']}\n"
                f"🌤️ <b>Ashar:</b> {t['Asr']}\n"
                f"🌇 <b>Maghrib:</b> {t['Maghrib']}\n"
                f"🌃 <b>Isya:</b> {t['Isha']}"
            )
            await update.message.reply_text(txt, parse_mode=ParseMode.HTML)
        else:
            await update.message.reply_text(f"❌ Kota <b>{raw_city}</b> tidak ditemukan. Coba ejaan lain (misal: 'Jakarta' atau 'Surabaya').", parse_mode=ParseMode.HTML)
            
    except Exception as e:
        # Tampilkan error aslinya biar kita tau kenapa
        await update.message.reply_text(f"❌ <b>Error System:</b> {str(e)}", parse_mode=ParseMode.HTML)

# 2. Command Daftar (/setsholat)
async def setsholat_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("⚠️ <b>Usage:</b> <code>/setsholat NamaKota</code>", parse_mode=ParseMode.HTML)
        return

    city = " ".join(context.args)
    chat_id = update.effective_chat.id
    
    # Cek Kota
    url = f"https://api.aladhan.com/v1/timingsByCity?city={city}&country=Indonesia&method=11"
    r = await fetch_json(url)
    
    if not r or r['code'] != 200:
        await update.message.reply_text(f"❌ Kota <b>{city}</b> tidak ditemukan.", parse_mode=ParseMode.HTML)
        return

    # Simpan Database
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("INSERT OR REPLACE INTO prayer_subs (chat_id, city) VALUES (?, ?)", (chat_id, city))
        await db.commit()

    await update.message.reply_text(f"✅ Notifikasi sholat aktif untuk: <b>{city.upper()}</b>", parse_mode=ParseMode.HTML)
    
    # Jalankan penjadwal untuk hari ini
    await schedule_prayers_for_user(context, chat_id, city)

# 3. Command Stop (/stopsholat)
async def stopsholat_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM prayer_subs WHERE chat_id=?", (chat_id,))
        await db.commit()
    await update.message.reply_text("🔕 Notifikasi sholat dimatikan.", parse_mode=ParseMode.HTML)

# 4. Fungsi Kirim Pesan (Sistem Pengingat & Adzan)
async def send_adzan(context: ContextTypes.DEFAULT_TYPE):
    job = context.job
    data = job.data
    
    waktu = data['waktu'].upper()
    city = data['city']
    jam = data['jam'] 
    tipe = data.get('tipe', 'adzan') 

    if tipe == 'reminder':
        # Pesan 5 Menit Sebelum
        text = (
            f"⏳ <b>5 Menit</b>\n"
            f"lagi akan masuk waktu sholat <b>{waktu}</b>\n"
            f"untuk wilayah {city} dan sekitarnya."
        )
    else:
        # Pesan Pas Waktu Sholat
        text = (
            f"⏰ <b>{jam}</b>\n"
            f"Saat ini telah masuk waktu sholat <b>{waktu}</b>\n"
            f"untuk wilayah {city} dan sekitarnya.\n\n"
            f"<i>Selamat menunaikan sholat {waktu}.</i>"
        )

    try: await context.bot.send_message(data['chat_id'], text, parse_mode=ParseMode.HTML)
    except: pass

# 5. Logic Penjadwal (Pasang 2 Alarm: Reminder & Adzan)
async def schedule_prayers_for_user(context, chat_id, city):
    url = f"https://api.aladhan.com/v1/timingsByCity?city={city}&country=Indonesia&method=11"
    r = await fetch_json(url)
    if not r or r['code'] != 200: return

    timings = r['data']['timings']
    now = datetime.datetime.now(TZ)
    
    target_prayers = {'Fajr':'Subuh', 'Dhuhr':'Dzuhur', 'Asr':'Ashar', 'Maghrib':'Maghrib', 'Isha':'Isya'}

    for p_api, p_name in target_prayers.items():
        time_str = timings[p_api] # Contoh "18:52"
        ph, pm = map(int, time_str.split(':'))
        
        # Waktu Adzan (Pas)
        pt_adzan = now.replace(hour=ph, minute=pm, second=0, microsecond=0)
        
        # Waktu Reminder (5 Menit Sebelum)
        pt_remind = pt_adzan - datetime.timedelta(minutes=5)

        # Pasang Alarm Reminder (Jika belum lewat)
        delta_remind = (pt_remind - now).total_seconds()
        if delta_remind > 0:
            context.job_queue.run_once(
                send_adzan, 
                delta_remind, 
                data={'chat_id': chat_id, 'waktu': p_name, 'city': city, 'jam': time_str, 'tipe': 'reminder'},
                name=f"{chat_id}_{p_name}_rem"
            )

        # Pasang Alarm Adzan (Jika belum lewat)
        delta_adzan = (pt_adzan - now).total_seconds()
        if delta_adzan > 0:
            context.job_queue.run_once(
                send_adzan, 
                delta_adzan, 
                data={'chat_id': chat_id, 'waktu': p_name, 'city': city, 'jam': time_str, 'tipe': 'adzan'},
                name=f"{chat_id}_{p_name}_adz"
            )

# 6. Daily Refresh (Jalan Tiap Pagi)
async def daily_prayer_scheduler(context: ContextTypes.DEFAULT_TYPE):
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT chat_id, city FROM prayer_subs") as cursor:
            rows = await cursor.fetchall()
            for row in rows:
                await schedule_prayers_for_user(context, row[0], row[1])

# ==========================================
# 🔄 CALLBACK ROUTER (NO MAIL - CLEAN)
# ==========================================
async def menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    d = q.data

    # --- 1. LOGIKA PAYMENT (QRIS) ---
    if d in ["pay_crypto", "pay_qris"]:
        if d == "pay_qris":
            QRIS_IMAGE = "https://i.ibb.co.com/5ggXCz6L/IMG-20251116-WA0003.jpg"
            caption = "💳 <b>SCAN TO PAY</b>\nSilakan scan QRIS di atas untuk pembayaran."
            try:
                await context.bot.send_photo(chat_id=q.message.chat_id, photo=QRIS_IMAGE, caption=caption, parse_mode=ParseMode.HTML)
                await q.answer()
            except:
                await q.answer("⚠️ Gambar QRIS error.", show_alert=True)
        else:
            await q.answer("⚠️ Payment Gateway is under maintenance.", show_alert=True)
        return

    # --- (BAGIAN MAIL SUDAH DIHAPUS) ---

    # --- 3. LOGIKA WEATHER REFRESH ---
    if d.startswith("weather_refresh"):
        _, city = d.split("|")
        data = await get_weather_data(city)
        if data and data.get('cod') == 200:
            lat, lon = data['coord']['lat'], data['coord']['lon']
            aqi = await get_aqi(lat, lon)
            txt = format_weather(data, aqi)
            kb = [[InlineKeyboardButton("Refresh Data", callback_data=f"weather_refresh|{city}")],
                  [InlineKeyboardButton("View on Map", url=f"https://www.google.com/maps?q={lat},{lon}")]]
            try: await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))
            except: await q.answer("Updated.")
        return

    # ==========================================
    # 🧭 MENU NAVIGATION & REGISTER (UPDATED)
    # ==========================================
    
    btn_back = [[InlineKeyboardButton("🔙 Back to Menu", callback_data="menu_main")]]

    # ✅ 1. LOGIKA REGISTER (STRUK HASIL) - INI YANG BARU
    if d == "cmd_register":
        # Simpan ke database
        is_new = await add_subscriber(update.effective_user.id)
        reg_date = datetime.datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")
        status = "✅ VERIFIED MEMBER" if is_new else "⚠️ ALREADY REGISTERED"
        
        text = (
            f"🔐 <b>REGISTRATION SUCCESSFUL</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"👤 <b>Name:</b> {html.escape(update.effective_user.full_name)}\n"
            f"🆔 <b>User ID:</b> <code>{update.effective_user.id}</code>\n"
            f"📅 <b>Date:</b> {reg_date}\n"
            f"🔰 <b>Status:</b> {status}\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"<i>Welcome to the Oktacomel Family! You have been granted access.</i>"
        )
        # Tombol lanjut ke menu utama
        kb = [[InlineKeyboardButton("🚀 GO TO DASHBOARD", callback_data="menu_main")]]
        await q.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))
        return

    # ✅ 2. LOGIKA MENU UTAMA (Panggil Fungsi cmd_command)
    if d == "menu_main" or d == "cmd_main": 
        await cmd_command(update, context)
        return

    # 🛠️ BASIC TOOLS
    elif d == "menu_basic":
        txt = (
            "🛠️ <b>BASIC TOOLS</b>\n"
            "━━━━━━━━━━━━━━━━\n"
            "• <code>/ping</code> — Cek status server VPS\n"
            "• <code>/me</code> — Info Profil & ID\n"
            "• <code>/qr text</code> — Buat QR Code\n"
            "• <code>/broadcast msg</code> — Broadcast (Owner)"
        )
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(btn_back))

    # 🤖 AI TOOLS
    elif d == "menu_ai":
        txt = (
            "🤖 <b>AI & UTILITY TOOLS</b>\n"
            "━━━━━━━━━━━━━━━━\n"
            "• <code>/img prompt</code> — Buat Gambar AI\n"
            "• <code>/tts id teks</code> — Text to Speech (Google)\n"
            "• <code>/tr id teks</code> — Translate Bahasa\n"
            "• <code>/convert 10 USD IDR</code> — Kurs Mata Uang"
        )
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(btn_back))

    # 🔍 CHECKER TOOLS
    elif d == "menu_check":
        txt = (
            "🔍 <b>CHECKER SUITE</b>\n"
            "━━━━━━━━━━━━━━━━\n"
            "• <code>/sk sk_live_xxx</code> — Stripe Key Checker\n"
            "• <code>/bin 454545</code> — BIN Lookup Info\n"
            "• <code>/gateway link</code> — Cek Payment Gateway Web\n"
            "• <code>/iban code</code> — Validasi IBAN\n"
            "• <code>/ip domain</code> — Cek Detail IP/Host"
        )
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(btn_back))

    # 📥 DOWNLOADER
    elif d == "menu_dl":
        txt = (
            "📥 <b>ALL MEDIA DOWNLOADER</b>\n"
            "━━━━━━━━━━━━━━━━\n"
            "<b>Usage:</b> <code>/download link</code>\n\n"
            "<b>Supports:</b>\n"
            "• TikTok (Slide/Video/Audio)\n"
            "• Instagram (Reels/Carousel)\n"
            "• YouTube (Shorts/Video)\n"
            "• Spotify/SoundCloud (Auto MP3)\n"
            "• Twitter (X) & Facebook"
        )
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(btn_back))

    # 💳 CC TOOLS
    elif d == "menu_cc":
        txt = (
            "💳 <b>CC GENERATOR</b>\n"
            "━━━━━━━━━━━━━━━━\n"
            "• <code>/gen 545454</code> — Generate 10 Kartu\n"
            "• <code>/gen 545454 100</code> — Generate File (Mass)\n"
            "• <code>/gen 545454|05|26|xxx</code> — Custom Format"
        )
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(btn_back))

    # 🌦 WEATHER
    elif d == "menu_weather":
        txt = (
            "🌦 <b>WEATHER & EARTH</b>\n"
            "━━━━━━━━━━━━━━━━\n"
            "• <code>/weather city</code> — Cek Cuaca\n"
            "• <code>/gempa</code> — Info Gempa BMKG\n"
            "• <code>/subscribe</code> — Langganan Info Pagi"
        )
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(btn_back))

    # 🎵 MUSIC MENU
    elif d == "menu_music":
        txt = (
            "🎵 <b>MUSIC (LAST.FM)</b>\n"
            "━━━━━━━━━━━━━━━━\n"
            "• <code>/link username</code> — Sambungkan Akun\n"
            "• <code>/now</code> — Cek Lagu Diputar\n"
            "• <code>/unlink</code> — Hapus Akun"
        )
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(btn_back))

# ✅ 3. PREMIUM (FULL TEXT + SMART EDIT)
    elif d == "menu_buy":
        text = (
            "🌟 <b>Upgrade to Premium</b> 🌟\n"
            "Take your experience to the next level with our premium plans. Enjoy higher limits, priority support, and exclusive features!\n\n"
            
            "🏷 <b>Premium Plans:</b>\n"
            "- <code>$69.99</code> for <b>Basic Premium</b> ($0.0292/credit)\n"
            "  • Daily Limit: 80 credits/day\n"
            "  • Hourly Limit: 25 credits/hour\n"
            "  • Weekly Limit: 560 credits\n"
            "  • Monthly Limit: 2400 credits\n\n"
            
            "- <code>$149.99</code> for <b>Advanced Premium</b> ($0.0250/credit)\n"
            "  • Daily Limit: 200 credits/day\n"
            "  • Hourly Limit: 65 credits/hour\n"
            "  • Weekly Limit: 1400 credits\n"
            "  • Monthly Limit: 6000 credits\n\n"
            
            "- <code>$249.99</code> for <b>Pro Premium</b> ($0.0238/credit)\n"
            "  • Daily Limit: 350 credits/day\n"
            "  • Hourly Limit: 115 credits/hour\n"
            "  • Weekly Limit: 2450 credits\n"
            "  • Monthly Limit: 10500 credits\n\n"
            
            "- <code>$449.99</code> for <b>Enterprise Premium</b> ($0.0187/credit)\n"
            "  • Daily Limit: 800 credits/day\n"
            "  • Hourly Limit: 265 credits/hour\n"
            "  • Weekly Limit: 5600 credits\n"
            "  • Monthly Limit: 24000 credits\n\n"

            "🏷 <b>Credits Plans (Popular):</b>\n"
            "- <code>$4.99</code> for 100 credits + 2 bonus\n"
            "- <code>$19.99</code> for 500 credits + 10 bonus\n"
            "- <code>$39.99</code> for 1000 credits + 25 bonus\n"
            "- <code>$94.99</code> for 2500 credits + 50 bonus\n"
            "- <code>$179.99</code> for 5000 credits + 50 bonus\n"
            "- <code>$333.99</code> for 10000 credits + 100 bonus\n"
            "- <code>$739.99</code> for 25000 credits + 300 bonus\n\n"

            "✅ <b>After Payment:</b>\n"
            "Your premium plan will be automatically activated once the payment is confirmed. No need to contact support.\n"
            "<i>All sales are final. No refunds.</i>\n\n"

            "🤝 Thank you for choosing to go premium! Your support helps us keep improving.\n"
            "📜 <a href='https://google.com'>Learn More About Plans</a>"
        )
        
        kb = [
            [InlineKeyboardButton("Pay via Crypto", callback_data="pay_crypto"),
             InlineKeyboardButton("Pay via QRIS", callback_data="pay_qris")],
            [InlineKeyboardButton("Contact Support", url="https://t.me/hiduphjokowi")],
            [InlineKeyboardButton("🔙 Back to Menu", callback_data="menu_main")]
        ]
        
        # PENTING: Pakai smart_edit biar gak error kalau diklik dari Start (yang ada fotonya)
        await smart_edit(text, kb)

    # LAINNYA
    elif d == "menu_mail":
        await mail_command(update, context)
    elif d == "menu_todo":
        await q.answer("⚠️ Feature coming soon!", show_alert=True)
    elif d == "buy_info":
        await buy_command(update, context)
    elif d == "cmd_account":
        # Karena profil sudah jadi Register, ini bisa diarahkan ke me_command atau Register juga
        await me_command(update, context)
    elif d == "cmd_about":
        info = get_sys_info()
        txt = f"ℹ️ <b>SYSTEM INFO</b>\n━━━━━━━━━━━━━━━━\n{info}\n🤖 <b>Ver:</b> 11.0 Ultra"
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(btn_back))
    elif d == "cmd_close": 
        await q.delete_message()

def main():
    print("🚀 ULTRA GOD MODE v12.0 STARTED...")
    
    # 1. Inisialisasi Database
    loop = asyncio.get_event_loop()
    loop.run_until_complete(init_db())
    
    # 2. Build Bot
    app = Application.builder().token(TOKEN).build()
    
    # ==========================================
    # 🎮 DAFTAR COMMAND HANDLER
    # ==========================================
    
    # --- Basic & Menu ---
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("cmd", cmd_command))
    app.add_handler(CommandHandler("me", me_command))
    app.add_handler(CommandHandler("ping", ping_command))
    
    # --- Tools & AI ---
    app.add_handler(CommandHandler("ai", ai_command))
    app.add_handler(CommandHandler("ask", ai_command))
    app.add_handler(CommandHandler("img", img_command))
    app.add_handler(CommandHandler("tts", tts_command))
    app.add_handler(CommandHandler("tr", tr_command))
    app.add_handler(CommandHandler("convert", convert_command))
    app.add_handler(CommandHandler("qr", qr_command))
    app.add_handler(CommandHandler("ip", ip_command))
    app.add_handler(CommandHandler("search", search_command))
    app.add_handler(CommandHandler("news", news_command))
    app.add_handler(CommandHandler("berita", news_command))
    
    # --- Downloader ---
    app.add_handler(CommandHandler("download", downloader_command))
    
    # --- Checker & Carding (Premium Gate) ---
    app.add_handler(CommandHandler("gen", gen_command))
    app.add_handler(CommandHandler("chk", chk_command))
    app.add_handler(CommandHandler("extrap", extrap_command))
    app.add_handler(CommandHandler("bin", bin_lookup_command))
    app.add_handler(CommandHandler("sk", sk_command))
    app.add_handler(CommandHandler("fake", fake_command))
    app.add_handler(CommandHandler("proxy", proxy_check_command))
    app.add_handler(CommandHandler("s", scrape_stripe_command))
    app.add_handler(CommandHandler("stripe", scrape_stripe_command))
    
    # --- Finance ---
    app.add_handler(CommandHandler("crypto", crypto_command))
    app.add_handler(CommandHandler("sha", stock_command))
    app.add_handler(CommandHandler("buy", buy_command))
    
    # --- Admin ---
    app.add_handler(CommandHandler("addprem", addprem_command))
    app.add_handler(CommandHandler("broadcast", broadcast_command))
    app.add_handler(CommandHandler("subscribe", subscribe))
    app.add_handler(CommandHandler("unsubscribe", unsubscribe))
    
    # --- Anime (SFW & NSFW) ---
    app.add_handler(CommandHandler("waifu", anime_command))
    app.add_handler(CommandHandler("neko", anime_command))
    app.add_handler(CommandHandler("shinobu", anime_command))
    app.add_handler(CommandHandler("nwaifu", anime_command)) # NSFW
    app.add_handler(CommandHandler("nneko", anime_command))  # NSFW
    app.add_handler(CommandHandler("trap", anime_command))   # NSFW
    app.add_handler(CommandHandler("blowjob", anime_command))# NSFW
    
    # --- TRUTH OR DARE (ToD) ---
    # Sudah dirapikan sejajar
    app.add_handler(CommandHandler("tod", tod_command))
    app.add_handler(CallbackQueryHandler(tod_button_handler, pattern='^tod_truth$|^tod_dare$|^tod_close$'))
    app.add_handler(CallbackQueryHandler(tod_again_handler, pattern='^tod_again$'))

    # --- 🕌 FITUR SHOLAT & CUACA (AUTO ADZAN) ---
    app.add_handler(CommandHandler("weather", cuaca_command))
    app.add_handler(CommandHandler("cuaca", cuaca_command))
    app.add_handler(CommandHandler("gempa", gempa_command))
    
    # Command Sholat Manual & Otomatis
    app.add_handler(CommandHandler("sholat", sholat_command))       # Cek manual
    app.add_handler(CommandHandler("setsholat", setsholat_command)) # Daftar Notif Otomatis
    app.add_handler(CommandHandler("stopsholat", stopsholat_command)) # Stop Notif

    # --- Callback Menu Utama ---
    app.add_handler(CallbackQueryHandler(menu_callback))
    
    # ==========================================
    # ⏰ JOB QUEUE (PENJADWAL OTOMATIS)
    # ==========================================
    if app.job_queue:
        # 1. Broadcast Pagi (Jam 06:00 WIB)
        app.job_queue.run_daily(morning_broadcast, time=datetime.time(hour=6, minute=0, tzinfo=TZ))
        
        # 2. Refresh Jadwal Sholat (Jalan tiap jam 01:00 Pagi WIB)
        app.job_queue.run_daily(daily_prayer_scheduler, time=datetime.time(hour=1, minute=0, tzinfo=TZ))
        
        # 3. Trigger Manual saat Bot Baru Nyala
        app.job_queue.run_once(daily_prayer_scheduler, when=10)

    print("✅ SYSTEM ONLINE (FULL FEATURES + AUTO ADZAN)")
    app.run_polling()

if __name__ == '__main__':
    main()