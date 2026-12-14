"""Bang Bros Mini App API and static frontend."""
from __future__ import annotations

import hashlib
import hmac
import io
import json
import logging
import os
import time
from urllib.parse import parse_qsl

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Response, UploadFile, File, Form
from fastapi.staticfiles import StaticFiles
from aiogram.types import BufferedInputFile
from config import ADMIN_ID, MIN_TOPUP, MAX_TOPUP, MAX_PENDING_TOPUPS

from access import subscribed
from timeutil import fmt_local, parse

log = logging.getLogger(__name__)


def validate_init_data(init_data: str, bot_token: str) -> dict:
    """Validate Telegram WebApp initData using Telegram's HMAC-SHA256 scheme."""
    if not init_data or len(init_data) > 16_384:
        raise ValueError("Telegram avtorizatsiya ma'lumoti topilmadi.")
    pairs = dict(parse_qsl(init_data, keep_blank_values=True, strict_parsing=False))
    received_hash = pairs.pop("hash", None)
    if not received_hash:
        raise ValueError("Telegram imzosi mavjud emas.")
    data_check_string = "\n".join(f"{key}={value}" for key, value in sorted(pairs.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    calculated_hash = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calculated_hash, received_hash):
        raise ValueError("Telegram imzosi noto'g'ri.")
    try:
        auth_date = int(pairs.get("auth_date", "0"))
        user = json.loads(pairs.get("user", "{}"))
        user_id = int(user["id"])
    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        raise ValueError("Telegram foydalanuvchisi aniqlanmadi.") from None
    now = int(time.time())
    if auth_date > now + 30 or now - auth_date > 86_400:
        raise ValueError("Avtorizatsiya muddati tugagan. Mini App'ni qayta oching.")
    return {"id": user_id, "first_name": user.get("first_name", ""),
            "username": user.get("username", "")}


def create_app(bot, db, bot_token: str, web_dir: str = "webapp") -> FastAPI:
    app = FastAPI(title="Bang Bros Mini App API", docs_url=None, redoc_url=None)
    app.state.bot = bot
    app.state.db = db
    app.state.bot_token = bot_token
    app.state.bot_username = ""

    async def current_user(authorization: str | None = Header(default=None)):
        if not authorization or not authorization.startswith("tma "):
            raise HTTPException(status_code=401, detail="Mini App avtorizatsiyasi topilmadi.")
        try:
            identity = validate_init_data(authorization[4:], bot_token)
        except ValueError as exc:
            raise HTTPException(status_code=401, detail=str(exc)) from None
        user = await db.user(identity["id"])
        if not user:
            raise HTTPException(status_code=403, detail="Avval botga /start yuboring.")
        if user["blocked"]:
            raise HTTPException(status_code=403, detail="Hisobingiz bloklangan.")
        return identity, user

    async def require_subscription(uid: int):
        ok = await subscribed(bot, db, uid, use_cache=False)
        if not ok:
            channels = await db.mandatory()
            raise HTTPException(status_code=403, detail={
                "code": "SUBSCRIPTION_REQUIRED",
                "message": "Mini App'dan foydalanish uchun majburiy kanallarga obuna bo'ling.",
                "channels": [{"title": c["title"] or "Kanal", "url": c["join_url"] or ""}
                             for c in channels]
            })

    @app.get("/api/health")
    async def health():
        return {"ok": True, "service": "bang-bros-mini-app"}

    @app.get("/api/me")
    async def me(auth=Depends(current_user)):
        identity, user = auth
        is_subscribed = await subscribed(bot, db, identity["id"], use_cache=False)
        vip_active = await db.vip(identity["id"])
        referrals = await db.referrals_count(identity["id"])
        vip_until = user["vip_until"] if vip_active else None
        channels = await db.mandatory() if not is_subscribed else []
        return {
            "id": identity["id"],
            "name": user["name"] or identity["first_name"],
            "username": user["username"] or identity["username"],
            "balance": int(user["balance"] or 0),
            "referral_balance": int(user["referral_balance"] or 0),
            "vip_active": vip_active,
            "vip_until": fmt_local(vip_until) if vip_until else None,
            "referrals": referrals,
            "is_subscribed": is_subscribed,
            "channels": [{"title": c["title"] or "Kanal", "url": c["join_url"] or ""}
                         for c in channels],
            "bot_username": app.state.bot_username,
        }

    @app.get("/api/videos")
    async def videos(q: str = Query(default="", max_length=100),
                     limit: int = Query(default=30, ge=1, le=50),
                     offset: int = Query(default=0, ge=0, le=100_000),
                     auth=Depends(current_user)):
        identity, _ = auth
        await require_subscription(identity["id"])
        term = f"%{q.strip()}%"
        rows = await db._all(
            "SELECT v.id,v.caption,v.created_at,v.teaser_id,v.cover_id,"
            "(SELECT COUNT(*) FROM views vw WHERE vw.video_id=v.id) AS views,"
            "(SELECT COUNT(*) FROM votes vt WHERE vt.video_id=v.id AND vt.vote=1) AS likes,"
            "(SELECT COUNT(*) FROM votes vt WHERE vt.video_id=v.id AND vt.vote=-1) AS dislikes,"
            "(SELECT COUNT(*) FROM qualities qu WHERE qu.video_id=v.id) AS quality_count "
            "FROM videos v WHERE (?='' OR v.caption LIKE ?) "
            "ORDER BY v.id DESC LIMIT ? OFFSET ?", (q.strip(), term, limit, offset))
        total_row = await db._one("SELECT COUNT(*) AS n FROM videos WHERE (?='' OR caption LIKE ?)",
                                  (q.strip(), term))
        return {
            "items": [{
                "id": r["id"],
                "title": (r["caption"] or "Video")[:160],
                "description": r["caption"] or "",
                "created_at": r["created_at"],
                "views": int(r["views"] or 0),
                "likes": int(r["likes"] or 0),
                "dislikes": int(r["dislikes"] or 0),
                "quality_count": int(r["quality_count"] or 0),
                "has_cover": bool(r["cover_id"]),
                "has_preview": bool(r["teaser_id"]),
            } for r in rows],
            "total": int(total_row["n"] if total_row else 0),
            "offset": offset,
            "limit": limit,
        }

    @app.get("/api/videos/{video_id}")
    async def video_detail(video_id: int, auth=Depends(current_user)):
        identity, _ = auth
        await require_subscription(identity["id"])
        v = await db.video(video_id)
        if not v:
            raise HTTPException(status_code=404, detail="Video topilmadi.")
        likes, dislikes = await db.vote_counts(video_id)
        qualities = await db.qualities(video_id)
        return {
            "id": video_id,
            "title": v["caption"] or "Video",
            "views": await db.view_count(video_id),
            "likes": likes,
            "dislikes": dislikes,
            "qualities": [q["quality"] for q in qualities],
            "has_preview": bool(v["teaser_id"]),
            "has_cover": bool(v["cover_id"]),
            "bot_username": app.state.bot_username,
            "telegram_url": (f"https://t.me/{app.state.bot_username}?start=video_{video_id}"
                             if app.state.bot_username else ""),
        }

    @app.get("/api/videos/{video_id}/cover")
    async def video_cover(video_id: int, auth=Depends(current_user)):
        identity, _ = auth
        await require_subscription(identity["id"])
        v = await db.video(video_id)
        if not v or not v["cover_id"]:
            raise HTTPException(status_code=404, detail="Muqova topilmadi.")
        try:
            buffer = io.BytesIO()
            await bot.download(v["cover_id"], destination=buffer)
            data = buffer.getvalue()
            if not data:
                raise RuntimeError("Telegram media bo'sh qaytdi")
            return Response(content=data, media_type="image/jpeg",
                            headers={"Cache-Control": "private, max-age=300"})
        except Exception as exc:
            log.warning("Video cover yuklab olinmadi (%s): %s", video_id, exc)
            raise HTTPException(status_code=502, detail="Muqovani yuklab bo'lmadi.") from None

    @app.get("/api/banner")
    async def banner(auth=Depends(current_user)):
        identity, _ = auth
        await require_subscription(identity["id"])
        file_id = await db.setting("miniapp_banner_file_id")
        if not file_id:
            raise HTTPException(status_code=404, detail="Banner hali qo‘yilmagan.")
        try:
            buf = io.BytesIO()
            await bot.download(file_id, destination=buf)
            return Response(content=buf.getvalue(), media_type="image/jpeg",
                            headers={"Cache-Control": "private, max-age=300"})
        except Exception:
            log.exception("Mini App bannerini yuklashda xato")
            raise HTTPException(status_code=502, detail="Banner yuklanmadi.")

    @app.get("/api/payment-info")
    async def payment_info(auth=Depends(current_user)):
        identity, user = auth
        await require_subscription(identity["id"])
        return {
            "card": (await db.setting("card") or "").strip(),
            "min_topup": MIN_TOPUP,
            "max_topup": MAX_TOPUP,
            "balance": int(user["balance"] or 0) + int(user["referral_balance"] or 0),
        }

    @app.post("/api/topups")
    async def create_mini_topup(amount: int = Form(...), receipt: UploadFile = File(...),
                                auth=Depends(current_user)):
        identity, _ = auth
        await require_subscription(identity["id"])
        if amount < MIN_TOPUP or amount > MAX_TOPUP:
            raise HTTPException(status_code=400, detail=f"Summa {MIN_TOPUP:,}–{MAX_TOPUP:,} so‘m oralig‘ida bo‘lishi kerak.")
        if await db.pending_count(identity["id"]) >= MAX_PENDING_TOPUPS:
            raise HTTPException(status_code=429, detail="Sizda ko‘rib chiqilayotgan to‘lovlar juda ko‘p.")
        if receipt.content_type not in ("image/jpeg", "image/png", "image/webp"):
            raise HTTPException(status_code=400, detail="Chek rasmini JPG, PNG yoki WEBP ko‘rinishida yuboring.")
        raw = await receipt.read()
        if not raw or len(raw) > 8 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="Rasm bo‘sh yoki 8 MB dan katta.")
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
        uploaded = await bot.send_photo(ADMIN_ID, BufferedInputFile(raw, filename="receipt.jpg"),
                                        caption="Mini App cheki qabul qilindi. So‘rov tayyorlanmoqda...")
        photo = uploaded.photo[-1]
        duplicate = await db.receipt_seen(photo.file_unique_id)
        rid = await db.create_topup(identity["id"], amount, photo.file_id, photo.file_unique_id)
        u = await db.user(identity["id"])
        caption = (f"Hisobni to‘ldirish so‘rovi (Mini App)\\n\\nIsmi: {u['name']}\\n"
                   f"User: @{u['username'] or 'mavjud emas'}\\nID: {identity['id']}\\nSumma: {amount:,} so‘m")
        if duplicate:
            caption += "\\n\\n⚠️ Bu chek rasmi avval ham yuborilgan!"
        markup = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="Tasdiqlash", callback_data=f"topupok:{rid}"),
            InlineKeyboardButton(text="Rad etish", callback_data=f"topupno:{rid}")]])
        await bot.edit_message_caption(chat_id=ADMIN_ID, message_id=uploaded.message_id,
                                       caption=caption, reply_markup=markup)
        admin_ids = set()
        try:
            admin_ids.update(db.admins_with_permission("payments"))
        except Exception:
            pass
        for admin_id in admin_ids - {ADMIN_ID}:
            try:
                await bot.send_photo(admin_id, photo.file_id, caption=caption, reply_markup=markup,
                                     protect_content=True)
            except Exception:
                log.exception("Mini App chekini adminga yuborib bo‘lmadi: %s", admin_id)
        return {"ok": True, "message": "Chek adminga yuborildi. Tasdiqlanishini kuting."}

    @app.get("/api/vip")
    async def vip_options(auth=Depends(current_user)):
        identity, user = auth
        await require_subscription(identity["id"])
        active = await db.vip(identity["id"])
        return {"active": active, "balance": int(user["balance"] or 0) + int(user["referral_balance"] or 0),
                "plans": [{"days": d, "title": title, "price": int(await db.setting(f"vip_{d}") or 0)}
                          for d, title in [(1, "1 kunlik"), (7, "1 haftalik"), (30, "1 oylik")]]}

    @app.post("/api/vip/purchase")
    async def purchase_vip(payload: dict, auth=Depends(current_user)):
        identity, _ = auth
        await require_subscription(identity["id"])
        try:
            days = int(payload.get("days"))
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="VIP tarifi noto‘g‘ri.")
        if days not in (1, 7, 30):
            raise HTTPException(status_code=400, detail="VIP tarifi topilmadi.")
        price = int(await db.setting(f"vip_{days}") or 0)
        expiry = await db.purchase_vip(identity["id"], days, price)
        if not expiry:
            raise HTTPException(status_code=400, detail="Balans yetarli emas.")
        return {"ok": True, "message": "VIP obuna faollashtirildi.",
                "vip_until": fmt_local(expiry)}

    @app.get("/api/help")
    async def help_info(auth=Depends(current_user)):
        identity, _ = auth
        await require_subscription(identity["id"])
        url = (await db.setting("admin_link") or "").strip()
        if url.startswith("@"):
            url = "https://t.me/" + url[1:]
        elif url.startswith("t.me/"):
            url = "https://" + url
        return {"url": url if url.startswith(("https://", "http://", "tg://")) else ""}

    app.mount("/", StaticFiles(directory=web_dir, html=True), name="miniapp")
    return app
