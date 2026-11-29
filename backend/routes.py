import asyncio
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from database.db import get_session, SessionLocal
from backend.models import User, Region, Category, Attraction, Tour, Booking, Review
from passlib.context import CryptContext
from services.recommendations import score

router = APIRouter(prefix="/api")
pwd = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")

class Login(BaseModel): email: str; password: str
class Register(Login): name: str = Field(min_length=2, max_length=80)
class BookingIn(BaseModel): tour_id: int; booking_date: date; participants: int = Field(ge=1, le=20)

def item_json(a, cat=""):
    return {"id": a.id, "name": a.name, "description": a.description, "city": a.city, "price": a.price, "duration": a.duration, "rating": a.rating, "lat": a.latitude, "lon": a.longitude, "category": cat, "image_url": a.image_url}

@router.post("/auth/register")
async def register(data: Register, request: Request, db: AsyncSession = Depends(get_session)):
    if (await db.execute(select(User).where(User.email == data.email))).scalar_one_or_none(): raise HTTPException(400, "Email уже зарегистрирован")
    u = User(email=data.email, name=data.name, password_hash=pwd.hash(data.password)); db.add(u); await db.commit(); request.session["user_id"] = u.id
    return {"message": "Регистрация выполнена", "name": u.name}

@router.post("/auth/login")
async def login(data: Login, request: Request, db: AsyncSession = Depends(get_session)):
    u = (await db.execute(select(User).where(User.email == data.email))).scalar_one_or_none()
    if not u or not pwd.verify(data.password, u.password_hash): raise HTTPException(401, "Неверный email или пароль")
    request.session["user_id"] = u.id; request.session["is_admin"] = u.is_admin
    return {"name": u.name, "is_admin": u.is_admin}

@router.post("/auth/logout")
async def logout(request: Request): request.session.clear(); return {"message": "Вы вышли"}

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

@router.get("/attractions/{attraction_id}")
async def attraction_detail(attraction_id: int, db: AsyncSession = Depends(get_session)):
    attraction = (await db.execute(select(Attraction).where(Attraction.id == attraction_id))).scalar_one_or_none()
    if not attraction: raise HTTPException(404, "Туристический объект не найден")
    category = (await db.execute(select(Category).where(Category.id == attraction.category_id))).scalar_one().name
    region = (await db.execute(select(Region).where(Region.id == attraction.region_id))).scalar_one().name
    tour = (await db.execute(select(Tour).where(Tour.attraction_id == attraction.id))).scalar_one_or_none()
    reviews = (await db.execute(select(Review).where(Review.attraction_id == attraction.id))).scalars().all()
    return {**item_json(attraction, category), "region": region, "tour_id": tour.id if tour else None,
            "gallery": [attraction.image_url], "available_dates": [str(date.today())],
            "reviews": [{"rating": r.rating, "text": r.text} for r in reviews]}

@router.get("/recommendations")
async def recommendations(region: str = "", category: str = "", budget: float = 0, duration: float = 0, db: AsyncSession = Depends(get_session)):
    attrs = (await db.execute(select(Attraction))).scalars().all(); result=[]
    for a in attrs:
        cat = (await db.execute(select(Category).where(Category.id == a.category_id))).scalar_one().name
        result.append((score(a, region, category, budget, duration), item_json(a, cat)))
    return {"items": [x[1] for x in sorted(result, reverse=True, key=lambda x:x[0])[:8]]}

@router.post("/bookings")
async def book(data: BookingIn, request: Request, db: AsyncSession = Depends(get_session)):
    uid = request.session.get("user_id")
    if not uid: raise HTTPException(401, "Войдите в аккаунт")
    tour = (await db.execute(select(Tour).where(Tour.id == data.tour_id))).scalar_one_or_none()
    if not tour or data.booking_date < date.today(): raise HTTPException(400, "Тур не найден или дата некорректна")
    b = Booking(booking_date=data.booking_date, participants=data.participants, total_price=tour.price * data.participants, user_id=uid, tour_id=tour.id); db.add(b); await db.commit()
    return {"message": "Бронирование создано", "booking_id": b.id, "total_price": b.total_price, "status": b.status}

@router.get("/me")
async def me(request: Request, db: AsyncSession = Depends(get_session)):
    uid=request.session.get("user_id")
    if not uid: raise HTTPException(401, "Войдите в аккаунт")
    u=(await db.execute(select(User).where(User.id==uid))).scalar_one(); bs=(await db.execute(select(Booking).where(Booking.user_id==uid))).scalars().all()
    return {"user":{"name":u.name,"email":u.email},"bookings":[{"id":b.id,"date":str(b.booking_date),"participants":b.participants,"total":b.total_price,"status":b.status} for b in bs]}

@router.get("/analytics")
async def analytics(db: AsyncSession = Depends(get_session)):
    rows=(await db.execute(select(Attraction.city, func.avg(Attraction.price), func.count(Attraction.id)).group_by(Attraction.city))).all()
    return {"labels":[r[0] for r in rows],"prices":[round(r[1],2) for r in rows],"counts":[r[2] for r in rows]}

def require_admin(request: Request):
    if not request.session.get("is_admin"): raise HTTPException(403, "Требуются права администратора")

@router.get("/admin/bookings")
async def admin_bookings(request: Request, db: AsyncSession = Depends(get_session)):
    require_admin(request)
    return {"bookings":[{"id":b.id,"date":str(b.booking_date),"participants":b.participants,"total":b.total_price,"status":b.status} for b in (await db.execute(select(Booking))).scalars().all()]}

@router.patch("/admin/bookings/{booking_id}")
async def admin_status(booking_id: int, status: str, request: Request, db: AsyncSession = Depends(get_session)):
    require_admin(request)
    if status not in {"pending", "confirmed", "cancelled"}: raise HTTPException(400, "Недопустимый статус")
    b=(await db.execute(select(Booking).where(Booking.id==booking_id))).scalar_one_or_none()
    if not b: raise HTTPException(404, "Бронирование не найдено")
    b.status=status; await db.commit(); return {"message":"Статус изменён"}

