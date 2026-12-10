import asyncio
import secrets
from pathlib import Path
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from database.db import get_session, SessionLocal
from backend.models import User, Region, Category, Attraction, Tour, Booking, Review, Gallery
from passlib.context import CryptContext

router = APIRouter(prefix="/api")
pwd = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")

class Login(BaseModel): email: str; password: str
class Register(Login): name: str = Field(min_length=2, max_length=80)
class BookingIn(BaseModel): tour_id: int; booking_date: date; participants: int = Field(ge=1, le=20)
class ProfileUpdate(BaseModel): name: str = Field(min_length=2, max_length=80)
class PasswordUpdate(BaseModel): old_password: str; new_password: str = Field(min_length=6, max_length=128)
class BookingUpdate(BaseModel): booking_date: date; participants: int = Field(ge=1, le=20)

AVATAR_DIR = Path("frontend/static/images/avatars")
ALLOWED_IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
MAX_IMAGE_SIZE = 3 * 1024 * 1024

def item_json(a, cat=""):
    return {"id": a.id, "name": a.name, "description": a.description, "city": a.city, "price": a.price, "duration": a.duration, "rating": a.rating, "lat": a.latitude, "lon": a.longitude, "category": cat, "image_url": a.image_url}

def user_json(u, bookings=0):
    return {"id": u.id, "name": u.name, "email": u.email, "is_admin": u.is_admin,
            "avatar_url": u.avatar_url or "/static/images/default-avatar.png",
            "created_at": u.created_at.isoformat() if u.created_at else None,
            "bookings_count": bookings}

#регистрация 
@router.post("/auth/register")
async def register(data: Register, request: Request, db: AsyncSession = Depends(get_session)):
    if (await db.execute(select(User).where(User.email == data.email))).scalar_one_or_none(): raise HTTPException(400, "Email уже зарегистрирован")
    u = User(email=data.email, name=data.name, password_hash=pwd.hash(data.password)); db.add(u); await db.commit(); request.session["user_id"] = u.id; request.session["is_admin"] = False
    return {"message": "Регистрация выполнена", "user": user_json(u)}

#вход 
@router.post("/auth/login")
async def login(data: Login, request: Request, db: AsyncSession = Depends(get_session)):
    u = (await db.execute(select(User).where(User.email == data.email))).scalar_one_or_none()
    if not u or not pwd.verify(data.password, u.password_hash): raise HTTPException(401, "Неверный email или пароль")
    request.session["user_id"] = u.id; request.session["is_admin"] = u.is_admin
    return {"user": user_json(u)}

#проверка на вход
@router.get("/auth/me")
async def auth_me(request: Request, db: AsyncSession = Depends(get_session)):
    uid = request.session.get("user_id")
    if not uid: return {"authenticated": False}
    u = (await db.execute(select(User).where(User.id == uid))).scalar_one_or_none()
    if not u:
        request.session.clear(); return {"authenticated": False}
    bookings = (await db.execute(select(func.count(Booking.id)).where(Booking.user_id == uid))).scalar_one()
    return {"authenticated": True, "user": user_json(u, bookings)}

#выход
@router.post("/auth/logout")
async def logout(request: Request): request.session.clear(); return {"message": "Вы вышли"}

#получения профиля
@router.get("/profile")
async def profile(request: Request, db: AsyncSession = Depends(get_session)):
    uid = request.session.get("user_id")
    if not uid: raise HTTPException(401, "Войдите в аккаунт")
    u = (await db.execute(select(User).where(User.id == uid))).scalar_one()
    rows = (await db.execute(select(Booking, Tour, Attraction).join(Tour, Booking.tour_id == Tour.id).join(Attraction, Tour.attraction_id == Attraction.id).where(Booking.user_id == uid).order_by(Booking.created_at.desc()))).all()
    return {"user": user_json(u, len(rows)), "bookings": [{"id":b.id,"tour_id":t.id,"title":t.title,"image_url":a.image_url,"city":a.city,"date":str(b.booking_date),"participants":b.participants,"total":b.total_price,"status":b.status} for b,t,a in rows]}

#изменение профиля
@router.patch("/profile")
async def update_profile(data: ProfileUpdate, request: Request, db: AsyncSession = Depends(get_session)):
    uid = request.session.get("user_id")
    if not uid: raise HTTPException(401, "Войдите в аккаунт")
    u = (await db.execute(select(User).where(User.id == uid))).scalar_one(); u.name = data.name; await db.commit()
    return {"user": user_json(u)}

#загрузка аватара
@router.post("/profile/avatar")
async def upload_avatar(request: Request, file: UploadFile = File(...), db: AsyncSession = Depends(get_session)):
    uid = request.session.get("user_id")
    if not uid: raise HTTPException(401, "Войдите в аккаунт")
    if file.content_type not in ALLOWED_IMAGE_TYPES: raise HTTPException(400, "Разрешены JPG, PNG и WebP")
    content = await file.read(MAX_IMAGE_SIZE + 1)
    if len(content) > MAX_IMAGE_SIZE: raise HTTPException(400, "Максимальный размер файла — 3 МБ")
    if not content.startswith((b"\xff\xd8\xff", b"\x89PNG", b"RIFF")): raise HTTPException(400, "Файл не является изображением")
    AVATAR_DIR.mkdir(parents=True, exist_ok=True); suffix = ALLOWED_IMAGE_TYPES[file.content_type]; path = AVATAR_DIR / f"{secrets.token_urlsafe(16)}{suffix}"; path.write_bytes(content)
    u=(await db.execute(select(User).where(User.id==uid))).scalar_one(); u.avatar_url=f"/static/images/avatars/{path.name}"; await db.commit(); return {"user":user_json(u)}

#удаление аватара
@router.delete("/profile/avatar")
async def delete_avatar(request: Request, db: AsyncSession = Depends(get_session)):
    uid=request.session.get("user_id")
    if not uid: raise HTTPException(401, "Войдите в аккаунт")
    u=(await db.execute(select(User).where(User.id==uid))).scalar_one(); u.avatar_url=None; await db.commit(); return {"user":user_json(u)}

#изменение пароля
@router.post("/profile/password")
async def update_password(data: PasswordUpdate, request: Request, db: AsyncSession = Depends(get_session)):
    uid=request.session.get("user_id")
    if not uid: raise HTTPException(401, "Войдите в аккаунт")
    u=(await db.execute(select(User).where(User.id==uid))).scalar_one()
    if not pwd.verify(data.old_password, u.password_hash): raise HTTPException(400, "Старый пароль указан неверно")
    u.password_hash=pwd.hash(data.new_password); await db.commit(); return {"message":"Пароль изменён"}

#каталог
@router.get("/catalog")
async def catalog(q: str = "", category: str = "", max_price: float = 0, sort: str = "rating", db: AsyncSession = Depends(get_session)):
    async def read_regions():
        async with SessionLocal() as s: return await s.execute(select(Region))
    async def read_categories():
        async with SessionLocal() as s: return await s.execute(select(Category))
    async def read_attractions():
        async with SessionLocal() as s: return await s.execute(select(Attraction))
    regions_task = read_regions(); cats_task = read_categories(); attrs_task = read_attractions()
    regions, cats, attrs = await asyncio.gather(regions_task, cats_task, attrs_task)
    cats_by_id = {x.id: x.name for x in cats.scalars().all()}
    data = [item_json(a, cats_by_id[a.category_id]) for a in attrs.scalars().all() if (not q or q.lower() in (a.name + a.city).lower()) and (not category or cats_by_id[a.category_id] == category) and (not max_price or a.price <= max_price)]
    data.sort(key=lambda x: x["price"] if sort == "price" else x["rating"], reverse=sort != "price")
    return {"items": data, "regions": [r.name for r in regions.scalars().all()], "categories": list(cats_by_id.values())}

#регионы все
@router.get("/regions")
async def regions(db: AsyncSession = Depends(get_session)):
    items=(await db.execute(select(Region).order_by(Region.name))).scalars().all()
    return {"regions":[{"id":r.id,"name":r.name,"description":r.description,"cover_image":r.cover_image,"best_season":r.best_season} for r in items]}

#регион конкретный
@router.get("/regions/{region_id}")
async def region_detail(region_id: int, db: AsyncSession = Depends(get_session)):
    r=(await db.execute(select(Region).where(Region.id==region_id))).scalar_one_or_none()
    if not r: raise HTTPException(404,"Регион не найден")
    attrs=(await db.execute(select(Attraction).where(Attraction.region_id==region_id))).scalars().all()
    cats={c.id:c.name for c in (await db.execute(select(Category))).scalars().all()}
    return {"region":{"id":r.id,"name":r.name,"description":r.description or f"Регион {r.name}","cover_image":r.cover_image,"best_season":r.best_season},"attractions":[item_json(a,cats.get(a.category_id,"")) for a in attrs]}

#обьект туристический конкретный
@router.get("/attractions/{attraction_id}")
async def attraction_detail(attraction_id: int, db: AsyncSession = Depends(get_session)):
    attraction = (await db.execute(select(Attraction).where(Attraction.id == attraction_id))).scalar_one_or_none()
    if not attraction: raise HTTPException(404, "Туристический объект не найден")
    category = (await db.execute(select(Category).where(Category.id == attraction.category_id))).scalar_one().name
    region = (await db.execute(select(Region).where(Region.id == attraction.region_id))).scalar_one().name
    tour = (await db.execute(select(Tour).where(Tour.attraction_id == attraction.id))).scalar_one_or_none()
    reviews = (await db.execute(select(Review).where(Review.attraction_id == attraction.id))).scalars().all()
    gallery = (await db.execute(select(Gallery.image_url).where(Gallery.attraction_id == attraction.id))).scalars().all()
    return {**item_json(attraction, category), "region": region, "tour_id": tour.id if tour else None,
            "gallery": [attraction.image_url, *gallery], "available_dates": [str(date.today())],
            "reviews": [{"rating": r.rating, "text": r.text} for r in reviews]}

#создание бронирования
@router.post("/bookings")
async def book(data: BookingIn, request: Request, db: AsyncSession = Depends(get_session)):
    uid = request.session.get("user_id")
    if not uid: raise HTTPException(401, "Войдите в аккаунт")
    tour = (await db.execute(select(Tour).where(Tour.id == data.tour_id))).scalar_one_or_none()
    if not tour or data.booking_date < date.today(): raise HTTPException(400, "Тур не найден или дата некорректна")
    b = Booking(booking_date=data.booking_date, participants=data.participants, total_price=tour.price * data.participants, user_id=uid, tour_id=tour.id); db.add(b); await db.commit()
    return {"message": "Бронирование создано", "booking_id": b.id, "total_price": b.total_price, "status": b.status}

#
@router.get("/me")
async def me(request: Request, db: AsyncSession = Depends(get_session)):
    uid=request.session.get("user_id")
    if not uid: raise HTTPException(401, "Войдите в аккаунт")
    u=(await db.execute(select(User).where(User.id==uid))).scalar_one(); bs=(await db.execute(select(Booking).where(Booking.user_id==uid))).scalars().all()
    return {"user":user_json(u, len(bs)),"bookings":[{"id":b.id,"date":str(b.booking_date),"participants":b.participants,"total":b.total_price,"status":b.status} for b in bs]}

#изменение бронирования
@router.patch("/bookings/{booking_id}")
async def update_booking(booking_id: int, data: BookingUpdate, request: Request, db: AsyncSession = Depends(get_session)):
    uid=request.session.get("user_id")
    if not uid: raise HTTPException(401, "Войдите в аккаунт")
    b=(await db.execute(select(Booking).where(Booking.id==booking_id, Booking.user_id==uid))).scalar_one_or_none()
    if not b: raise HTTPException(404, "Бронирование не найдено")
    if b.status == "cancelled" or b.booking_date < date.today(): raise HTTPException(400, "Это бронирование уже нельзя изменить")
    if data.booking_date < date.today(): raise HTTPException(400, "Дата не может быть в прошлом")
    tour=(await db.execute(select(Tour).where(Tour.id==b.tour_id))).scalar_one_or_none()
    if not tour: raise HTTPException(400, "Тур больше недоступен")
    b.booking_date=data.booking_date; b.participants=data.participants; b.total_price=tour.price*data.participants; await db.commit()
    return {"message":"Бронирование изменено","booking_id":b.id,"total_price":b.total_price}

#отмена бронирования
@router.post("/bookings/{booking_id}/cancel")
async def cancel_booking(booking_id: int, request: Request, db: AsyncSession = Depends(get_session)):
    uid=request.session.get("user_id")
    if not uid: raise HTTPException(401, "Войдите в аккаунт")
    b=(await db.execute(select(Booking).where(Booking.id==booking_id, Booking.user_id==uid))).scalar_one_or_none()
    if not b: raise HTTPException(404, "Бронирование не найдено")
    if b.status == "cancelled": return {"message":"Бронирование уже отменено"}
    b.status="cancelled"; await db.commit(); return {"message":"Бронирование отменено"}
