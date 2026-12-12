import asyncio
import random
import re
from soroushthon import SoroushClient
from soroushthon.sessions import StringSession
from soroushthon.tl.functions.messages import (
    ImportChatInviteRequest,
    CheckChatInviteRequest,
    DeleteChatUserRequest,
)
from soroushthon.tl.functions.channels import LeaveChannelRequest
from soroushthon.tl.types import ChatInviteAlready, ChatInvite, Chat, Channel
from soroushthon.errors import FloodWaitError

# ============================================================
# 🔑 تنظیمات سشن
# ============================================================
SESSION_STRING = "1AwASaW0tc2VydmVyLnNwbHVzLmlyAbs-6bOK4BnrwsZQeSfRqi4v5zUN8r5DGgJDDuex96md5oHY_aN1aO270J55Keg5L3VAQmUPmeDr215MoO9IvNoP6NF9YOSiJFgT5n0zxHfS20G76nF5gUKfo-fJUzHMp8IIGMiEAMT00AZr1b9oiIVXwqYJ7hqUaCV5B3Pv1Vdk6SbCptNOLTpic9EXC5d4f7pCeVS8xZLWHsDUxyDBpv_n9DTFqfxgyqRFQ_qtH0GPl4raYmVoAfJO27bGusryeSO-j6BSB6gHSCgVW-Ezp3WVkY9b32p6HqhUfpZOYRTNE3FWg1WJAh5pbxW6oIhflY-yMv1moTERrQe9iedCO8J9"
# ============================================================

SOURCE_LINKS = [
    "https://splus.ir/Linkv29",
    "https://splus.ir/link_d",
]

# چند نسخه از هر پیام برای تنوع
GROUP_MESSAGES = [
    "یکی بیاد پی وی چت کنیم یکممممم😭😂",
    "یکی بیاد پی وی بازی کنیم🤨",
    "یه دوست می‌خوام بیا پی ویم🥺",
    "بیومو چک نمیکنی🤨😂",
    "بیا پی وی حرف بزنیم 😂",
    "یکی هست بیاد پی وی؟ 🥺",
]

PV_INTRO_MESSAGES = [
    "سلام عشقم میگم این ربات رو استارت میکنی برام عزیزم🥹😂\nکلا ده ثانیه کار داره بیا توش رل پیدا میکنیاا\n. @Naxochat_bot .",
    "سلام خوبی؟ این رباته برای چت وقتی حوصلم سر میره، تو هم امتحانش کن 😊\n. @Naxochat_bot .",
]

# تنظیمات ضد بن
MAX_MESSAGES_PER_CYCLE = 5          # حداکثر پیام در هر دور (جلوگیری از اسپم)
LONG_REST_AFTER_CYCLE = (300, 900)  # استراحت طولانی بعد از هر دور (۵ تا ۱۵ دقیقه)
TYPING_DELAY = (1, 5)               # تاخیر کوتاه شبیه تایپ (۱ تا ۵ ثانیه)

messaged_users: set[int] = set()
source_entities: list = []
client = SoroushClient(StringSession(SESSION_STRING))


# ---------------------------------------------------------
# توابع کمکی برای رفتار انسانی
# ---------------------------------------------------------
async def human_delay(min_sec=1, max_sec=5):
    """تاخیر تصادفی شبیه به انسان."""
    await asyncio.sleep(random.uniform(min_sec, max_sec))


async def simulate_typing(chat_id):
    """شبیه‌سازی وضعیت 'در حال تایپ' قبل از ارسال پیام."""
    try:
        await client.set_typing(chat_id, typing=True)
        await human_delay(1, 3)
        await client.set_typing(chat_id, typing=False)
    except Exception:
        pass  # اگر پشتیبانی نشد، نادیده بگیر


async def random_online_status():
    """به صورت تصادفی وضعیت آنلاین/آفلاین را تغییر می‌دهد."""
    if random.random() < 0.3:  # ۳۰٪ مواقع
        try:
            await client.set_online(random.choice([True, False]))
        except Exception:
            pass


async def safe_send_message(chat_id, text):
    """ارسال پیام با مدیریت خودکار FloodWait و تاخیرهای انسانی."""
    try:
        await simulate_typing(chat_id)
        await human_delay(*TYPING_DELAY)
        return await client.send_message(chat_id, text)
    except FloodWaitError as e:
        wait_time = e.seconds + random.randint(5, 30)  # کمی بیشتر از زمان اعلامی صبر می‌کنیم
        print(f"[⚠️ FloodWait] {wait_time} ثانیه صبر می‌کنیم...")
        await asyncio.sleep(wait_time)
        # یک بار دیگر تلاش می‌کنیم
        try:
            return await client.send_message(chat_id, text)
        except Exception as e2:
            print(f"[خطا] ارسال مجدد ناموفق: {e2}")
            return None
    except Exception as e:
        print(f"[خطا] ارسال به {chat_id}: {e}")
        return None


# ---------------------------------------------------------
# استخراج هش از لینک
# ---------------------------------------------------------
def extract_invite_hash(link: str) -> str | None:
    part = re.sub(r"^https?://[^/]+/", "", link.strip()).split("?")[0]
    for prefix in ("joingroup/", "joinchat/", "+"):
        if prefix in part:
            return part.split(prefix)[-1] or None
    return part or None


async def resolve_source(link: str):
    key = extract_invite_hash(link)
    if not key:
        return None
    try:
        entity = await client.get_entity(key)
        return entity
    except Exception:
        pass
    try:
        info = await client(CheckChatInviteRequest(key))
        if isinstance(info, ChatInviteAlready):
            return info.chat
        result = await client(ImportChatInviteRequest(key))
        if result.chats:
            return result.chats[0]
    except Exception as e:
        print(f"[منبع] خطا در باز کردن «{link}»: {e}")
    return None


async def join_source_channels():
    for link in SOURCE_LINKS:
        entity = await resolve_source(link)
        if entity:
            source_entities.append(entity)
    if not source_entities:
        print("[منبع] هیچ کانال منبعی باز نشد!")


# ---------------------------------------------------------
# تلاش برای عضویت با مدیریت FloodWait
# ---------------------------------------------------------
async def try_join_group(invite_hash: str) -> str:
    try:
        info = await client(CheckChatInviteRequest(invite_hash))
        if isinstance(info, ChatInviteAlready):
            return "already"
        if isinstance(info, ChatInvite):
            if getattr(info, "broadcast", False):
                return "channel"
            await client(ImportChatInviteRequest(invite_hash))
            print(f"[عضویت] در گروه «{getattr(info, 'title', invite_hash)}» عضو شدیم.")
            return "joined"
    except FloodWaitError as e:
        wait_time = e.seconds + random.randint(5, 30)
        print(f"[⚠️ FloodWait عضویت] {wait_time} ثانیه صبر می‌کنیم...")
        await asyncio.sleep(wait_time)
        return "flood_wait"
    except Exception as e:
        print(f"[عضویت] خطا برای «{invite_hash}»: {e}")
    return "error"


# ---------------------------------------------------------
# ترک گروه با تاخیر انسانی
# ---------------------------------------------------------
async def leave_group(dialog) -> bool:
    entity = getattr(dialog, "entity", None)
    if entity is None:
        try:
            entity = await client.get_entity(dialog.id)
        except Exception:
            return False
    try:
        await client.delete_dialog(entity)
        return True
    except Exception:
        pass
    if isinstance(entity, Chat):
        try:
            me = await client.get_me()
            await client(DeleteChatUserRequest(chat_id=entity.id, user_id=me.id))
            return True
        except Exception:
            pass
    if isinstance(entity, Channel):
        try:
            await client(LeaveChannelRequest(entity))
            return True
        except Exception:
            pass
    return False


async def random_leave_groups():
    """ترک کاملاً تصادفی گروه‌ها با تاخیر انسانی."""
    dialogs = [d async for d in client.iter_groups()]
    if len(dialogs) < 4:
        return
    count = random.randint(1, min(2, len(dialogs) // 2))
    random.shuffle(dialogs)
    for d in dialogs[:count]:
        title = getattr(d, "title", d.id)
        ok = await leave_group(d)
        print(f"[ترک رندوم] «{title}»: {'✅' if ok else '❌'}")
        await human_delay(10, 30)  # مکث طولانی‌تر بین ترک‌ها


# ---------------------------------------------------------
# اسکن کانال‌ها با تاخیرهای تصادفی
# ---------------------------------------------------------
async def scan_channels_for_links():
    attempted_hashes: set[str] = set()
    while True:
        try:
            for entity in list(source_entities):
                joined_new = False
                try:
                    async for message in client.iter_messages(entity, limit=30):
                        if joined_new:
                            break
                        if not message.raw_text:
                            continue
                        for found_link in re.findall(r"https?://\S+", message.raw_text):
                            if "splus.ir" not in found_link and "t.me" not in found_link:
                                continue
                            h = extract_invite_hash(found_link)
                            if not h or h in attempted_hashes:
                                continue
                            attempted_hashes.add(h)
                            result = await try_join_group(h)
                            if result == "joined":
                                joined_new = True
                                break
                            await human_delay(5, 15)  # تاخیر بین تلاش‌ها
                except FloodWaitError as e:
                    wait_time = e.seconds + random.randint(10, 60)
                    print(f"[⚠️ FloodWait اسکن] {wait_time} ثانیه صبر...")
                    await asyncio.sleep(wait_time)
                except Exception as e:
                    print(f"[اسکن] خطا: {e}")
        except Exception as e:
            print(f"[اسکن] خطای کلی: {e}")

        delay = random.randint(60, 600)  # ۱ تا ۱۰ دقیقه
        print(f"... اسکن بعدی تا {delay // 60}:{delay % 60:02d} دیگر ...")
        await asyncio.sleep(delay)


# ---------------------------------------------------------
# ارسال به گروه‌ها با محدودیت و رفتار انسانی
# ---------------------------------------------------------
async def group_broadcaster():
    while True:
        await random_online_status()
        sent_count = 0
        try:
            async for dialog in client.iter_groups():
                if sent_count >= MAX_MESSAGES_PER_CYCLE:
                    break
                title = getattr(dialog, "title", "گروه ناشناس")
                text = random.choice(GROUP_MESSAGES)
                result = await safe_send_message(dialog.id, text)
                if result:
                    print(f"[گروه] ✅ «{title}»")
                    sent_count += 1
                else:
                    # اگر ارسال ناموفق بود (مثلاً گروه قفل است)، ترک کن
                    print(f"[گروه] ❌ «{title}» → تلاش برای ترک...")
                    ok = await leave_group(dialog)
                    print(f"[گروه] ترک: {'✅' if ok else '❌'}")
                # مکث طولانی‌تر بین پیام‌ها (مثلاً ۳۰ ثانیه تا ۲ دقیقه)
                await human_delay(30, 120)
        except Exception as e:
            print(f"[گروه] خطای کلی: {e}")

        # استراحت طولانی بعد از هر دور
        rest = random.randint(*LONG_REST_AFTER_CYCLE)
        print(f"... استراحت طولانی تا {rest // 60} دقیقه ...")
        await asyncio.sleep(rest)


# ---------------------------------------------------------
# پاسخ در PV فقط یک بار برای هر کاربر
# ---------------------------------------------------------
@client.on_private_message()
async def private_handler(event):
    user_id = event.sender_id
    if user_id not in messaged_users:
        messaged_users.add(user_id)
        text = random.choice(PV_INTRO_MESSAGES)
        try:
            await human_delay(2, 8)  # تاخیر قبل از پاسخ
            await event.reply(text)
            print(f"[PV] ✅ {user_id}")
        except FloodWaitError as e:
            print(f"[PV] FloodWait: {e.seconds} ثانیه")
            await asyncio.sleep(e.seconds + random.randint(5, 20))
        except Exception as e:
            print(f"[PV] ❌ {user_id}: {e}")


# ---------------------------------------------------------
# اجرا
# ---------------------------------------------------------
async def main():
    print("ربات در حال راه‌اندازی (حالت نامحسوس)...")
    await client.start()
    me = await client.get_me()
    print(f"✅ وارد شدیم: {me.first_name} (id={me.id})")

    await join_source_channels()

    await asyncio.gather(
        scan_channels_for_links(),
        group_broadcaster(),
        client.run_until_disconnected(),
    )


if __name__ == "__main__":
    asyncio.run(main())
