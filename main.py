import telebot
from telebot import types
import sqlite3
import logging
import time
import os
from datetime import datetime

# ====================== CONFIG ======================
TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID"))

MANDATORY_CHANNELS = ["@Toxicadminn", "@botadminshere"]

SHOW_CHANNELS = [
    "https://t.me/+TnSI6VzdXrljODBl",
    "https://t.me/+i0I4NcIrlgtkNmVl",
    "https://t.me/+_NAK2uWhh9QxZDY1",
    "https://t.me/Toxicadminn",
    "https://t.me/botadminshere"
]

# ====================== LOGGING ======================
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# ====================== DATABASE ======================
conn = sqlite3.connect('filebot.db', check_same_thread=False)
c = conn.cursor()

c.execute('''CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    points INTEGER DEFAULT 0,
    referrer INTEGER,
    referrals_count INTEGER DEFAULT 0,
    joined_date TEXT
)''')

c.execute('''CREATE TABLE IF NOT EXISTS files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    file_id TEXT,
    link TEXT,
    tutorial_link TEXT NOT NULL,
    points INTEGER NOT NULL
)''')
conn.commit()

# ====================== BOT ======================
bot = telebot.TeleBot(TOKEN, parse_mode='HTML')

# In-memory states
upload_pending = {}
admin_action = {}
delete_pending = {}
rate_limit = {}

# ====================== UTILS ======================
def is_rate_limited(user_id: int) -> bool:
    now = time.time()
    if user_id in rate_limit and now - rate_limit[user_id] < 2:
        return True
    rate_limit[user_id] = now
    return False

def check_user_joined_all(user_id: int) -> bool:
    for channel in MANDATORY_CHANNELS:
        try:
            member = bot.get_chat_member(channel, user_id)
            if member.status not in ['member', 'administrator', 'creator']:
                return False
        except Exception:
            return False
    return True

# ====================== KEYBOARDS ======================
def admin_menu():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(types.InlineKeyboardButton("📤 Upload File", callback_data="admin_upload"))
    markup.add(types.InlineKeyboardButton("🗑️ Delete File", callback_data="admin_delete"))
    markup.add(types.InlineKeyboardButton("📢 Broadcast", callback_data="admin_broadcast"))
    markup.add(types.InlineKeyboardButton("➕ Add Points", callback_data="admin_addpoints"))
    markup.add(types.InlineKeyboardButton("➖ Remove Points", callback_data="admin_removepoints"))
    markup.add(types.InlineKeyboardButton("📊 Statistics", callback_data="admin_stats"))
    markup.add(types.InlineKeyboardButton("👥 Referral Leaderboard", callback_data="admin_refstats"))
    markup.add(types.InlineKeyboardButton("📋 List Files", callback_data="admin_listfiles"))
    return markup

def file_action_menu(file_id: int):
    """2x2 grid layout as requested"""
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(types.InlineKeyboardButton("🎥 Watch Tutorial", callback_data=f"tutorial_{file_id}"))
    markup.add(types.InlineKeyboardButton("📥 Download File", callback_data=f"download_{file_id}"))
    return markup

# ====================== FORCE JOIN ======================
def send_force_join(chat_id):
    markup = types.InlineKeyboardMarkup(row_width=1)
    for link in SHOW_CHANNELS:
        text = "🔗 Join Private Channel" if "+" in link else f"➤ {link.split('/')[-1]}"
        markup.add(types.InlineKeyboardButton(text, url=link))
    markup.add(types.InlineKeyboardButton("✅ I HAVE JOINED ALL", callback_data="check_join"))

    bot.send_message(chat_id, """<b>🌟 PREMIUM ACCESS REQUIRED 🌟</b>
━━━━━━━━━━━━━━━━━━━━━━
You must join <b>ALL</b> channels to access the Premium File Store.""", 
                     reply_markup=markup, disable_web_page_preview=True)

# ====================== PREMIUM MENU ======================
def send_premium_menu(user_id):
    c.execute("SELECT points FROM users WHERE user_id=?", (user_id,))
    points = c.fetchone()[0] if c.fetchone() else 0

    c.execute("SELECT id, name FROM files ORDER BY id DESC")
    files = c.fetchall()

    markup = types.InlineKeyboardMarkup(row_width=1)
    for fid, name in files:
        markup.add(types.InlineKeyboardButton(f"🔥 {name}", callback_data=f"file_{fid}"))

    markup.add(types.InlineKeyboardButton("💎 Refer & Earn 3 Points", callback_data="refer"))
    markup.add(types.InlineKeyboardButton("📊 My Balance", callback_data="mypoints"))

    bot.send_message(user_id, f"""<b>✨ PREMIUM FILE STORE ✨</b>
💎 Balance: <code>{points}</code> Points
📥 Select a file:""", reply_markup=markup)

# ====================== START ======================
@bot.message_handler(commands=['start'])
def start(message):
    if is_rate_limited(message.from_user.id):
        return

    user_id = message.from_user.id
    username = message.from_user.username or message.from_user.first_name
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not check_user_joined_all(user_id):
        send_force_join(message.chat.id)
        return

    # Referral
    ref = None
    if len(message.text.split()) > 1 and message.text.split()[1].startswith("ref"):
        try:
            ref = int(message.text.split()[1][3:])
        except:
            pass

    c.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
    if c.fetchone() is None:
        c.execute("INSERT INTO users (user_id, username, points, referrer, referrals_count, joined_date) VALUES (?, ?, 0, ?, 0, ?)",
                  (user_id, username, ref, now))
        conn.commit()
        if ref and ref != user_id:
            c.execute("UPDATE users SET points = points + 3, referrals_count = referrals_count + 1 WHERE user_id=?", (ref,))
            conn.commit()
    else:
        c.execute("UPDATE users SET username=? WHERE user_id=?", (username, user_id))
        conn.commit()

    send_premium_menu(user_id)

# ====================== ADMIN ======================
@bot.message_handler(commands=['admin'])
def admin_panel(message):
    if message.from_user.id != ADMIN_ID:
        return
    bot.send_message(message.chat.id, "<b>🔱 ADMIN CONTROL PANEL 🔱</b>", reply_markup=admin_menu())

# ====================== UPLOAD FLOW ======================
@bot.message_handler(commands=['upload'])
def start_upload(message):
    if message.from_user.id != ADMIN_ID:
        return
    bot.send_message(message.chat.id, "📤 Send Document / Video / APK or Direct Link")

@bot.message_handler(content_types=['document', 'video'])
def handle_file(message):
    if message.from_user.id != ADMIN_ID:
        return
    file_id = message.document.file_id if message.document else message.video.file_id
    upload_pending[ADMIN_ID] = {'type': 'file', 'file_id': file_id, 'step': 'name'}
    bot.reply_to(message, "✅ File received!\n\nSend file name:")

@bot.message_handler(func=lambda m: m.from_user.id == ADMIN_ID and m.text and m.text.startswith(('http://', 'https://')))
def handle_link(message):
    upload_pending[ADMIN_ID] = {'type': 'link', 'link': message.text.strip(), 'step': 'name'}
    bot.reply_to(message, "✅ Link received!\n\nSend file name:")

@bot.message_handler(func=lambda m: m.from_user.id == ADMIN_ID and ADMIN_ID in upload_pending)
def handle_upload_steps(message):
    data = upload_pending[ADMIN_ID]
    text = message.text.strip()

    if data['step'] == 'name':
        data['name'] = text
        data['step'] = 'points'
        bot.reply_to(message, "✅ Name saved!\n\nSend points required:")

    elif data['step'] == 'points':
        try:
            pts = int(text)
            if pts <= 0:
                raise ValueError
            data['points'] = pts
            data['step'] = 'tutorial'
            bot.reply_to(message, "✅ Points saved!\n\nSend YouTube Tutorial Link:")
        except:
            bot.reply_to(message, "❌ Please send a positive number!")

    elif data['step'] == 'tutorial':
        if not text.startswith("https://"):
            bot.reply_to(message, "❌ Send valid YouTube link!")
            return
        data['tutorial'] = text

        # Save to database
        if data['type'] == 'file':
            c.execute("INSERT INTO files (name, file_id, link, tutorial_link, points) VALUES (?, ?, ?, ?, ?)",
                      (data['name'], data['file_id'], None, data['tutorial'], data['points']))
        else:
            c.execute("INSERT INTO files (name, file_id, link, tutorial_link, points) VALUES (?, ?, ?, ?, ?)",
                      (data['name'], None, data['link'], data['tutorial'], data['points']))
        conn.commit()

        bot.reply_to(message, f"🎉 <b>File Added!</b>\n📁 {data['name']}")
        del upload_pending[ADMIN_ID]

# ====================== CALLBACK HANDLER ======================
@bot.callback_query_handler(func=lambda call: True)
def callback_handler(call):
    user_id = call.from_user.id

    # Force Join
    if call.data == "check_join":
        if check_user_joined_all(user_id):
            bot.delete_message(call.message.chat.id, call.message.message_id)
            bot.answer_callback_query(call.id, "✅ Premium Access Unlocked!", show_alert=True)
            send_premium_menu(user_id)
        else:
            bot.answer_callback_query(call.id, "❌ Join ALL channels first!", show_alert=True)
        return

    if not check_user_joined_all(user_id) and user_id != ADMIN_ID:
        bot.answer_callback_query(call.id, "Join channels first!", show_alert=True)
        return

    # User selects file → shows Tutorial + Download
    if call.data.startswith("file_"):
        fid = int(call.data.split("_")[1])
        c.execute("SELECT name, tutorial_link, points FROM files WHERE id=?", (fid,))
        row = c.fetchone()
        if not row:
            return
        name, tutorial, req = row

        c.execute("SELECT points FROM users WHERE user_id=?", (user_id,))
        user_points = c.fetchone()[0] if c.fetchone() else 0

        markup = file_action_menu(fid)
        bot.send_message(user_id, f"""<b>📁 {name}</b>

🎥 Tutorial: Free
📥 Download: <b>{req}</b> Points
💰 Your Balance: <b>{user_points}</b>""", reply_markup=markup, disable_web_page_preview=True)

    # Tutorial button (free)
    elif call.data.startswith("tutorial_"):
        fid = int(call.data.split("_")[1])
        c.execute("SELECT tutorial_link FROM files WHERE id=?", (fid,))
        link = c.fetchone()[0]
        bot.send_message(user_id, f"<b>🎥 Watch Tutorial</b>\n{link}", disable_web_page_preview=True)
        bot.answer_callback_query(call.id, "Tutorial opened!")

    # Download button
    elif call.data.startswith("download_"):
        fid = int(call.data.split("_")[1])
        c.execute("SELECT file_id, link, name, points FROM files WHERE id=?", (fid,))
        data = c.fetchone()
        if not data:
            return
        file_id_db, link_db, name, req = data

        c.execute("SELECT points FROM users WHERE user_id=?", (user_id,))
        user_points = c.fetchone()[0] if c.fetchone() else 0

        if user_points < req:
            bot.answer_callback_query(call.id, f"❌ Need {req} Points!", show_alert=True)
            return

        new_points = user_points - req
        c.execute("UPDATE users SET points=? WHERE user_id=?", (new_points, user_id))
        conn.commit()

        if link_db:
            bot.send_message(user_id, f"""<b>✅ DOWNLOAD SUCCESSFUL</b>
📁 {name}
🔗 {link_db}""", disable_web_page_preview=True)
        else:
            bot.send_document(user_id, file_id_db, caption=f"""<b>✅ DOWNLOAD SUCCESSFUL</b>
📁 {name}
💎 Remaining: {new_points} Points""")

        bot.answer_callback_query(call.id, "✅ Sent!")

    # Referral & Balance
    elif call.data == "refer":
        link = f"https://t.me/{bot.get_me().username}?start=ref{user_id}"
        bot.send_message(user_id, f"<b>💎 REFER & EARN 3 POINTS</b>\n\n{link}")

    elif call.data == "mypoints":
        c.execute("SELECT points FROM users WHERE user_id=?", (user_id,))
        pts = c.fetchone()[0] if c.fetchone() else 0
        bot.answer_callback_query(call.id, f"💎 Balance: {pts} Points", show_alert=True)

    # ==================== ADMIN CALLBACKS ====================
    elif user_id == ADMIN_ID:
        if call.data == "admin_upload":
            bot.send_message(call.message.chat.id, "Use /upload command")

        elif call.data == "admin_delete":
            c.execute("SELECT id, name FROM files")
            files = c.fetchall()
            if not files:
                bot.send_message(call.message.chat.id, "No files found!")
                return
            markup = types.InlineKeyboardMarkup(row_width=1)
            for fid, name in files:
                markup.add(types.InlineKeyboardButton(f"🗑️ {name}", callback_data=f"del_confirm_{fid}"))
            bot.send_message(call.message.chat.id, "<b>🗑️ Select file to delete:</b>", reply_markup=markup)

        elif call.data.startswith("del_confirm_"):
            fid = int(call.data.split("_")[2])
            delete_pending[ADMIN_ID] = fid
            markup = types.InlineKeyboardMarkup(row_width=2)
            markup.add(types.InlineKeyboardButton("✅ Yes, Delete", callback_data=f"yesdel_{fid}"))
            markup.add(types.InlineKeyboardButton("❌ Cancel", callback_data="canceldel"))
            bot.send_message(call.message.chat.id, "⚠️ Confirm permanent deletion?", reply_markup=markup)

        elif call.data.startswith("yesdel_"):
            fid = int(call.data.split("_")[1])
            c.execute("SELECT name FROM files WHERE id=?", (fid,))
            name_row = c.fetchone()
            if name_row:
                c.execute("DELETE FROM files WHERE id=?", (fid,))
                conn.commit()
                bot.send_message(call.message.chat.id, f"✅ Deleted: <b>{name_row[0]}</b>")
            delete_pending.pop(ADMIN_ID, None)

        elif call.data == "canceldel":
            bot.send_message(call.message.chat.id, "❌ Deletion cancelled.")
            delete_pending.pop(ADMIN_ID, None)

        elif call.data == "admin_broadcast":
            admin_action[ADMIN_ID] = "broadcast"
            bot.send_message(call.message.chat.id, "📢 Send any message / photo / video / document")

        elif call.data in ["admin_addpoints", "admin_removepoints"]:
            admin_action[ADMIN_ID] = call.data
            bot.send_message(call.message.chat.id, "Send: <code>user_id points</code>")

        elif call.data == "admin_stats":
            c.execute("SELECT COUNT(*) FROM users"); users = c.fetchone()[0]
            c.execute("SELECT COUNT(*) FROM files"); files = c.fetchone()[0]
            c.execute("SELECT SUM(points) FROM users"); total_pts = c.fetchone()[0] or 0
            bot.send_message(call.message.chat.id, f"""<b>📊 STATISTICS</b>
👥 Total Users: <b>{users}</b>
📁 Total Files: <b>{files}</b>
💎 Total Points: <b>{total_pts}</b>""")

        elif call.data == "admin_refstats":
            c.execute("SELECT username, referrals_count FROM users WHERE referrals_count > 0 ORDER BY referrals_count DESC")
            data = c.fetchall()
            text = "<b>👥 Referral Leaderboard</b>\n\n"
            for u, cnt in data:
                text += f"• @{u or 'N/A'} → {cnt} referrals\n"
            bot.send_message(call.message.chat.id, text or "No referrals yet")

        elif call.data == "admin_listfiles":
            c.execute("SELECT id, name, points, tutorial_link FROM files")
            files = c.fetchall()
            text = "<b>📋 Files List</b>\n\n"
            for fid, name, pts, tut in files:
                text += f"{fid}. {name} → {pts} pts\n   Tutorial: {tut[:40]}...\n\n"
            bot.send_message(call.message.chat.id, text or "No files")

# ====================== ADMIN INPUT HANDLER ======================
@bot.message_handler(func=lambda m: m.from_user.id == ADMIN_ID)
def admin_input(message):
    if ADMIN_ID not in admin_action:
        return
    action = admin_action[ADMIN_ID]

    if action == "broadcast":
        sent = 0
        for uid in [row[0] for row in c.execute("SELECT user_id FROM users").fetchall()]:
            try:
                bot.copy_message(uid, message.chat.id, message.message_id)
                sent += 1
            except:
                pass
        bot.reply_to(message, f"✅ Broadcast sent to {sent} users!")

    elif action in ["admin_addpoints", "admin_removepoints"]:
        try:
            uid, pts = map(int, message.text.split())
            if action == "admin_addpoints":
                c.execute("UPDATE users SET points = points + ? WHERE user_id=?", (pts, uid))
                bot.reply_to(message, f"✅ +{pts} points to {uid}")
            else:
                c.execute("UPDATE users SET points = points - ? WHERE user_id=?", (pts, uid))
                bot.reply_to(message, f"✅ -{pts} points from {uid}")
            conn.commit()
        except:
            bot.reply_to(message, "❌ Format: user_id points")

    admin_action.pop(ADMIN_ID, None)

print("🌟 PREMIUM FILE STORE BOT STARTED SUCCESSFULLY 🌟")
bot.infinity_polling(none_stop=True)
