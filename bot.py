import sqlite3
import logging
from datetime import datetime
from uuid import uuid4

from telegram import *
from telegram.ext import *

# ================= CONFIG =================
BOT_TOKEN = "8603867683:AAHG3li1yqf2WnyiopKB10kd7C_A--V9pu8"
ADMIN_IDS = [8170952537]
CHANNEL_USERNAME = "@Rayyan_Hacks"
SUPPORT_USERNAME = "@RayyanDevx"

# ================= PRODUCTS =================
PRODUCTS = {
    "⚡ 1 Hour Key": 10,
    "⚡ 2 Hour Key": 20,
    "⚡ 5 Hour Key": 50,
    "🔥 1 Day Key": 110,
    "🔥 7 Day Key": 300,
    "🔥 15 Day Key": 500,
    "💎 30 Day Key": 700,
    "💎 60 Day Key": 1000
}

REF_BONUS = 10  # ₹ per referral

# ================= DB =================
conn = sqlite3.connect("bot.db", check_same_thread=False)
cur = conn.cursor()

cur.execute("""CREATE TABLE IF NOT EXISTS users(
user_id INTEGER PRIMARY KEY,
username TEXT,
balance REAL DEFAULT 0,
referral_by INTEGER,
join_date TEXT)""")

cur.execute("""CREATE TABLE IF NOT EXISTS keys(
product_name TEXT,
key_value TEXT,
is_used INTEGER DEFAULT 0)""")

cur.execute("""CREATE TABLE IF NOT EXISTS orders(
order_id TEXT,
user_id INTEGER,
product TEXT,
payment_proof TEXT,
status TEXT,
timestamp TEXT)""")

conn.commit()

# ================= LOG =================
logging.basicConfig(level=logging.INFO)

WAITING_PROOF = 1

# ================= HELPERS =================

async def check_join(user_id, bot):
    try:
        member = await bot.get_chat_member(CHANNEL_USERNAME, user_id)
        return member.status in ["member", "administrator", "creator"]
    except:
        return False

def add_user(user, ref=None):
    cur.execute("SELECT * FROM users WHERE user_id=?", (user.id,))
    if not cur.fetchone():
        cur.execute("INSERT INTO users VALUES (?, ?, ?, ?, ?)",
                    (user.id, user.username, 0, ref, datetime.now().isoformat()))
        conn.commit()

        # Referral bonus
        if ref:
            cur.execute("UPDATE users SET balance = balance + ? WHERE user_id=?", (REF_BONUS, ref))
            conn.commit()

def main_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🎮 Games", callback_data="games")],
        [InlineKeyboardButton("🔑 Buy Keys", callback_data="buy")],
        [InlineKeyboardButton("👥 Referral", callback_data="ref")],
        [InlineKeyboardButton("📞 Support", callback_data="support")]
    ])

# ================= START =================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    ref = None
    if context.args:
        if context.args[0].startswith("ref_"):
            ref = int(context.args[0].split("_")[1])

    add_user(user, ref)

    if not await check_join(user.id, context.bot):
        await update.message.reply_text(
            "🚫 *Access Denied!*\n\nJoin channel to use bot 👇",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📢 Join Channel", url=f"https://t.me/{CHANNEL_USERNAME.replace('@','')}")]
            ])
        )
        return

    await update.message.reply_text(
        f"✨ *Welcome {user.first_name}*\n\n"
        "💎 *Premium Key Shop*\n"
        "⚡ Instant Delivery | 🔐 Secure System\n\n"
        "👇 Choose option:",
        parse_mode="Markdown",
        reply_markup=main_menu()
    )

# ================= MENU =================

async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()

    if q.data == "games":
        text = "🎮 *Available Plans:*\n\n"
        for k, v in PRODUCTS.items():
            text += f"• {k} → ₹{v}\n"
        await q.edit_message_text(text, parse_mode="Markdown", reply_markup=main_menu())

    elif q.data == "buy":
        buttons = [[InlineKeyboardButton(f"{k} - ₹{v}", callback_data=f"buy_{k}")]
                   for k, v in PRODUCTS.items()]
        await q.edit_message_text("🔑 *Select Plan:*", parse_mode="Markdown",
                                  reply_markup=InlineKeyboardMarkup(buttons))

    elif q.data == "ref":
        link = f"https://t.me/{context.bot.username}?start=ref_{q.from_user.id}"
        cur.execute("SELECT balance FROM users WHERE user_id=?", (q.from_user.id,))
        bal = cur.fetchone()[0]

        await q.edit_message_text(
            f"👥 *Referral System*\n\n"
            f"🔗 Link:\n{link}\n\n"
            f"💰 Balance: ₹{bal}\n"
            f"🎁 Earn ₹{REF_BONUS} per user",
            parse_mode="Markdown",
            reply_markup=main_menu()
        )

    elif q.data == "support":
        await q.edit_message_text(
            f"📞 *Support*\n\nContact: {SUPPORT_USERNAME}",
            parse_mode="Markdown",
            reply_markup=main_menu()
        )

# ================= BUY =================

async def buy(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()

    product = q.data.replace("buy_", "")
    price = PRODUCTS[product]

    context.user_data["product"] = product

    await q.message.reply_text(
        f"💳 *Payment Details*\n\n"
        f"📦 Product: {product}\n"
        f"💰 Price: ₹{price}\n\n"
        f"📲 Send payment screenshot / txn id",
        parse_mode="Markdown"
    )

    return WAITING_PROOF

async def proof(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    product = context.user_data.get("product")

    order_id = str(uuid4())[:8]

    proof = update.message.photo[-1].file_id if update.message.photo else update.message.text

    cur.execute("INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?)",
                (order_id, user.id, product, proof, "pending", datetime.now().isoformat()))
    conn.commit()

    for admin in ADMIN_IDS:
        await context.bot.send_message(
            admin,
            f"🆕 Order #{order_id}\nUser: {user.id}\nProduct: {product}",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("✅ Approve", callback_data=f"approve_{order_id}"),
                InlineKeyboardButton("❌ Reject", callback_data=f"reject_{order_id}")
            ]])
        )

    await update.message.reply_text("✅ Submitted! Wait for approval.")
    return ConversationHandler.END

# ================= ADMIN =================

async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()

    action, oid = q.data.split("_")

    cur.execute("SELECT * FROM orders WHERE order_id=?", (oid,))
    order = cur.fetchone()

    if not order:
        return await q.edit_message_text("Order not found")

    user_id, product = order[1], order[2]

    if action == "approve":
        cur.execute("SELECT key_value FROM keys WHERE product_name=? AND is_used=0", (product,))
        key = cur.fetchone()

        if not key:
            return await q.edit_message_text("No keys available")

        key = key[0]

        cur.execute("UPDATE keys SET is_used=1 WHERE key_value=?", (key,))
        cur.execute("UPDATE orders SET status='approved' WHERE order_id=?", (oid,))
        conn.commit()

        await context.bot.send_message(user_id, f"✅ Approved!\n\n🔑 Key:\n`{key}`", parse_mode="Markdown")
        await q.edit_message_text("Approved ✅")

    else:
        cur.execute("UPDATE orders SET status='rejected' WHERE order_id=?", (oid,))
        conn.commit()

        await context.bot.send_message(user_id, "❌ Payment rejected")
        await q.edit_message_text("Rejected ❌")

# ================= MAIN =================

def main():
    app = Application.builder().token(BOT_TOKEN).build()

    conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(buy, pattern="^buy_")],
        states={WAITING_PROOF: [MessageHandler(filters.ALL, proof)]},
        fallbacks=[]
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(menu))
    app.add_handler(conv)
    app.add_handler(CallbackQueryHandler(admin, pattern="^(approve|reject)_"))

    print("Bot running...")
    app.run_polling()

if __name__ == "__main__":
    main()