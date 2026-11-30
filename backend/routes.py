import asyncio
import secrets
from pathlib import Path
from datetime import date, timedelta
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from database.db import get_session, SessionLocal
from backend.models import User, Region, Category, Attraction, Tour, Booking, Review, Favorite, Gallery, Trip, TripDay, TripActivity
from passlib.context import CryptContext

router = APIRouter(prefix="/api")
pwd = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")

class Login(BaseModel): email: str; password: str
class Register(Login): name: str = Field(min_length=2, max_length=80)
class BookingIn(BaseModel): tour_id: int; booking_date: date; participants: int = Field(ge=1, le=20)
class ProfileUpdate(BaseModel): name: str = Field(min_length=2, max_length=80)
class PasswordUpdate(BaseModel): old_password: str; new_password: str = Field(min_length=6, max_length=128)
class BookingUpdate(BaseModel): booking_date: date; participants: int = Field(ge=1, le=20)
class TripCreate(BaseModel): title: str = Field(min_length=2, max_length=150); region_id: int; start_date: date; duration_days: int = Field(ge=1, le=30); participants: int = Field(ge=1, le=50); budget: float = Field(ge=0)
class TripUpdate(BaseModel): title: str | None = None; start_date: date | None = None; duration_days: int | None = Field(default=None, ge=1, le=30); participants: int | None = Field(default=None, ge=1, le=50); budget: float | None = Field(default=None, ge=0)
class ActivityCreate(BaseModel): attraction_id: int; start_time: str = ""; end_time: str = ""; notes: str = ""; custom_price: float | None = Field(default=None, ge=0)
class ActivityUpdate(BaseModel): start_time: str | None = None; end_time: str | None = None; notes: str | None = None; position: int | None = Field(default=None, ge=0)

AVATAR_DIR = Path("frontend/static/images/avatars")
ALLOWED_IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
MAX_IMAGE_SIZE = 3 * 1024 * 1024

def item_json(a, cat=""):
    return {"id": a.id, "name": a.name, "description": a.description, "city": a.city, "price": a.price, "duration": a.duration, "rating": a.rating, "lat": a.latitude, "lon": a.longitude, "category": cat, "image_url": a.image_url}

def user_json(u, bookings=0, favorites=0):
    return {"id": u.id, "name": u.name, "email": u.email, "is_admin": u.is_admin,
            "avatar_url": u.avatar_url or "/static/images/default-avatar.png",
            "created_at": u.created_at.isoformat() if u.created_at else None,
            "bookings_count": bookings, "favorites_count": favorites}

@router.post("/auth/register")
async def register(data: Register, request: Request, db: AsyncSession = Depends(get_session)):
    if (await db.execute(select(User).where(User.email == data.email))).scalar_one_or_none(): raise HTTPException(400, "Email уже зарегистрирован")
    u = User(email=data.email, name=data.name, password_hash=pwd.hash(data.password)); db.add(u); await db.commit(); request.session["user_id"] = u.id; request.session["is_admin"] = False
    return {"message": "Регистрация выполнена", "user": user_json(u)}

@router.post("/auth/login")
async def login(data: Login, request: Request, db: AsyncSession = Depends(get_session)):
    u = (await db.execute(select(User).where(User.email == data.email))).scalar_one_or_none()
    if not u or not pwd.verify(data.password, u.password_hash): raise HTTPException(401, "Неверный email или пароль")
    request.session["user_id"] = u.id; request.session["is_admin"] = u.is_admin
    return {"user": user_json(u)}

@router.get("/auth/me")
async def auth_me(request: Request, db: AsyncSession = Depends(get_session)):
    uid = request.session.get("user_id")
    if not uid: return {"authenticated": False}
    u = (await db.execute(select(User).where(User.id == uid))).scalar_one_or_none()
    if not u:
        request.session.clear(); return {"authenticated": False}
    bookings = (await db.execute(select(func.count(Booking.id)).where(Booking.user_id == uid))).scalar_one()
    favorites = (await db.execute(select(func.count(Favorite.id)).where(Favorite.user_id == uid))).scalar_one()
    return {"authenticated": True, "user": user_json(u, bookings, favorites)}

@router.post("/auth/logout")
async def logout(request: Request): request.session.clear(); return {"message": "Вы вышли"}

@router.get("/profile")
async def profile(request: Request, db: AsyncSession = Depends(get_session)):
    uid = request.session.get("user_id")
    if not uid: raise HTTPException(401, "Войдите в аккаунт")
    u = (await db.execute(select(User).where(User.id == uid))).scalar_one()
    rows = (await db.execute(select(Booking, Tour, Attraction).join(Tour, Booking.tour_id == Tour.id).join(Attraction, Tour.attraction_id == Attraction.id).where(Booking.user_id == uid).order_by(Booking.created_at.desc()))).all()
    favs = (await db.execute(select(Attraction).join(Favorite, Favorite.attraction_id == Attraction.id).where(Favorite.user_id == uid))).scalars().all()
    return {"user": user_json(u, len(rows), len(favs)), "bookings": [{"id":b.id,"tour_id":t.id,"title":t.title,"image_url":a.image_url,"city":a.city,"date":str(b.booking_date),"participants":b.participants,"total":b.total_price,"status":b.status} for b,t,a in rows], "favorites": [item_json(a) for a in favs]}

@router.patch("/profile")
async def update_profile(data: ProfileUpdate, request: Request, db: AsyncSession = Depends(get_session)):
    uid = request.session.get("user_id")
    if not uid: raise HTTPException(401, "Войдите в аккаунт")
    u = (await db.execute(select(User).where(User.id == uid))).scalar_one(); u.name = data.name; await db.commit()
    return {"user": user_json(u)}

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

@router.delete("/profile/avatar")
async def delete_avatar(request: Request, db: AsyncSession = Depends(get_session)):
    uid=request.session.get("user_id")
    if not uid: raise HTTPException(401, "Войдите в аккаунт")
    u=(await db.execute(select(User).where(User.id==uid))).scalar_one(); u.avatar_url=None; await db.commit(); return {"user":user_json(u)}

@router.post("/profile/password")
async def update_password(data: PasswordUpdate, request: Request, db: AsyncSession = Depends(get_session)):
    uid=request.session.get("user_id")
    if not uid: raise HTTPException(401, "Войдите в аккаунт")
    u=(await db.execute(select(User).where(User.id==uid))).scalar_one()
    if not pwd.verify(data.old_password, u.password_hash): raise HTTPException(400, "Старый пароль указан неверно")
    u.password_hash=pwd.hash(data.new_password); await db.commit(); return {"message":"Пароль изменён"}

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

@router.get("/regions")
async def regions(db: AsyncSession = Depends(get_session)):
    items=(await db.execute(select(Region).order_by(Region.name))).scalars().all()
    return {"regions":[{"id":r.id,"name":r.name,"description":r.description,"cover_image":r.cover_image,"best_season":r.best_season} for r in items]}

@router.get("/regions/{region_id}")
async def region_detail(region_id: int, db: AsyncSession = Depends(get_session)):
    r=(await db.execute(select(Region).where(Region.id==region_id))).scalar_one_or_none()
    if not r: raise HTTPException(404,"Регион не найден")
    attrs=(await db.execute(select(Attraction).where(Attraction.region_id==region_id))).scalars().all()
    cats={c.id:c.name for c in (await db.execute(select(Category))).scalars().all()}
    return {"region":{"id":r.id,"name":r.name,"description":r.description or f"Путешествие по региону {r.name}","cover_image":r.cover_image,"best_season":r.best_season},"attractions":[item_json(a,cats.get(a.category_id,"")) for a in attrs]}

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
    return {"user":user_json(u, len(bs), 0),"bookings":[{"id":b.id,"date":str(b.booking_date),"participants":b.participants,"total":b.total_price,"status":b.status} for b in bs]}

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

@router.post("/bookings/{booking_id}/cancel")
async def cancel_booking(booking_id: int, request: Request, db: AsyncSession = Depends(get_session)):
    uid=request.session.get("user_id")
    if not uid: raise HTTPException(401, "Войдите в аккаунт")
    b=(await db.execute(select(Booking).where(Booking.id==booking_id, Booking.user_id==uid))).scalar_one_or_none()
    if not b: raise HTTPException(404, "Бронирование не найдено")
    if b.status == "cancelled": return {"message":"Бронирование уже отменено"}
    b.status="cancelled"; await db.commit(); return {"message":"Бронирование отменено"}

@router.post("/favorites/{attraction_id}")
async def add_favorite(attraction_id: int, request: Request, db: AsyncSession = Depends(get_session)):
    uid=request.session.get("user_id")
    if not uid: raise HTTPException(401, "Войдите в аккаунт")
    if not (await db.execute(select(Attraction).where(Attraction.id==attraction_id))).scalar_one_or_none(): raise HTTPException(404, "Объект не найден")
    exists=(await db.execute(select(Favorite).where(Favorite.user_id==uid, Favorite.attraction_id==attraction_id))).scalar_one_or_none()
    if not exists: db.add(Favorite(user_id=uid, attraction_id=attraction_id)); await db.commit()
    return {"message":"Добавлено в избранное"}

@router.delete("/favorites/{attraction_id}")
async def remove_favorite(attraction_id: int, request: Request, db: AsyncSession = Depends(get_session)):
    uid=request.session.get("user_id")
    if not uid: raise HTTPException(401, "Войдите в аккаунт")
    item=(await db.execute(select(Favorite).where(Favorite.user_id==uid, Favorite.attraction_id==attraction_id))).scalar_one_or_none()
    if item: await db.delete(item); await db.commit()
    return {"message":"Удалено из избранного"}

def trip_json(t, days):
    activities=[]; total=0
    for day in days:
        day_items=[]
        for a in sorted(day["activities"], key=lambda x:x.position):
            price=a.custom_price if a.custom_price is not None else a.attraction.price
            total += price
            day_items.append({"id":a.id,"attraction_id":a.attraction_id,"name":a.attraction.name,"image_url":a.attraction.image_url,"city":a.attraction.city,"price":price,"lat":a.attraction.latitude,"lon":a.attraction.longitude,"start_time":a.start_time,"end_time":a.end_time,"position":a.position,"notes":a.notes})
        activities.append({"id":day["day"].id,"day_number":day["day"].day_number,"date":str(day["day"].day_date),"notes":day["day"].notes,"activities":day_items})
    return {"id":t.id,"title":t.title,"region_id":t.region_id,"start_date":str(t.start_date),"duration_days":t.duration_days,"participants":t.participants,"budget":t.budget,"status":t.status,"days":activities,"activities_total":total,"per_person":total/t.participants if t.participants else total,"remaining_budget":t.budget-total}

async def owned_trip(trip_id, uid, db):
    t=(await db.execute(select(Trip).where(Trip.id==trip_id,Trip.user_id==uid))).scalar_one_or_none()
    if not t: raise HTTPException(404,"Маршрут не найден")
    days=(await db.execute(select(TripDay).where(TripDay.trip_id==trip_id).order_by(TripDay.day_number))).scalars().all(); result=[]
    for day in days:
        acts=(await db.execute(select(TripActivity,Attraction).join(Attraction,TripActivity.attraction_id==Attraction.id).where(TripActivity.trip_day_id==day.id))).all()
        result.append({"day":day,"activities":[type("ActivityView",(),{"id":a.id,"attraction_id":a.attraction_id,"start_time":a.start_time,"end_time":a.end_time,"position":a.position,"notes":a.notes,"custom_price":a.custom_price,"attraction":at})() for a,at in acts]})
    return t,result

@router.post("/trips")
async def create_trip(data: TripCreate, request: Request, db: AsyncSession = Depends(get_session)):
    uid=request.session.get("user_id")
    if not uid: raise HTTPException(401,"Войдите в аккаунт")
    if not (await db.execute(select(Region).where(Region.id==data.region_id))).scalar_one_or_none(): raise HTTPException(404,"Регион не найден")
    t=Trip(user_id=uid,region_id=data.region_id,title=data.title,start_date=data.start_date,duration_days=data.duration_days,participants=data.participants,budget=data.budget); db.add(t); await db.flush()
    for n in range(data.duration_days): db.add(TripDay(trip_id=t.id,day_number=n+1,day_date=data.start_date+timedelta(days=n)))
    await db.commit(); t,days=await owned_trip(t.id,uid,db); return trip_json(t,days)

@router.get("/trips")
async def list_trips(request: Request, db: AsyncSession = Depends(get_session)):
    uid=request.session.get("user_id")
    if not uid: raise HTTPException(401,"Войдите в аккаунт")
    trips=(await db.execute(select(Trip).where(Trip.user_id==uid).order_by(Trip.updated_at.desc()))).scalars().all(); result=[]
    for t in trips:
        count=(await db.execute(select(func.count(TripActivity.id)).join(TripDay,TripActivity.trip_day_id==TripDay.id).where(TripDay.trip_id==t.id))).scalar_one()
        result.append({"id":t.id,"title":t.title,"region_id":t.region_id,"start_date":str(t.start_date),"duration_days":t.duration_days,"participants":t.participants,"budget":t.budget,"status":t.status,"activities_count":count})
    return {"trips":result}

@router.get("/trips/{trip_id}")
async def get_trip(trip_id:int, request:Request, db:AsyncSession=Depends(get_session)):
    uid=request.session.get("user_id")
    if not uid: raise HTTPException(401,"Войдите в аккаунт")
    t,days=await owned_trip(trip_id,uid,db); return trip_json(t,days)

@router.patch("/trips/{trip_id}")
async def update_trip(trip_id:int,data:TripUpdate,request:Request,db:AsyncSession=Depends(get_session)):
    uid=request.session.get("user_id")
    if not uid: raise HTTPException(401,"Войдите в аккаунт")
    t,days=await owned_trip(trip_id,uid,db)
    if data.title is not None:t.title=data.title
    if data.start_date is not None:
        t.start_date=data.start_date
        for d in days:d["day"].day_date=data.start_date+timedelta(days=d["day"].day_number-1)
    if data.participants is not None:t.participants=data.participants
    if data.budget is not None:t.budget=data.budget
    if data.duration_days is not None:
        if data.duration_days < t.duration_days:
            for d in days:
                if d["day"].day_number>data.duration_days:
                    for a in d["activities"]: await db.delete((await db.execute(select(TripActivity).where(TripActivity.id==a.id))).scalar_one())
                    await db.delete(d["day"])
        elif data.duration_days > t.duration_days:
            for n in range(t.duration_days+1,data.duration_days+1): db.add(TripDay(trip_id=t.id,day_number=n,day_date=t.start_date+timedelta(days=n-1)))
        t.duration_days=data.duration_days
    await db.commit(); t,days=await owned_trip(t.id,uid,db); return trip_json(t,days)

@router.delete("/trips/{trip_id}")
async def delete_trip(trip_id:int,request:Request,db:AsyncSession=Depends(get_session)):
    uid=request.session.get("user_id");
    if not uid: raise HTTPException(401,"Войдите в аккаунт")
    t,days=await owned_trip(trip_id,uid,db)
    for d in days:
        for a in d["activities"]: await db.delete((await db.execute(select(TripActivity).where(TripActivity.id==a.id))).scalar_one())
        await db.delete(d["day"])
    await db.delete(t); await db.commit(); return {"message":"Маршрут удалён"}

@router.post("/trips/{trip_id}/days/{day_id}/activities")
async def add_trip_activity(trip_id:int,day_id:int,data:ActivityCreate,request:Request,db:AsyncSession=Depends(get_session)):
    uid=request.session.get("user_id");
    if not uid: raise HTTPException(401,"Войдите в аккаунт")
    t,days=await owned_trip(trip_id,uid,db); day=(await db.execute(select(TripDay).where(TripDay.id==day_id,TripDay.trip_id==trip_id))).scalar_one_or_none()
    if not day: raise HTTPException(404,"День маршрута не найден")
    if not (await db.execute(select(Attraction).where(Attraction.id==data.attraction_id))).scalar_one_or_none(): raise HTTPException(404,"Активность не найдена")
    duplicate=(await db.execute(select(TripActivity).where(TripActivity.trip_day_id==day_id,TripActivity.attraction_id==data.attraction_id))).scalar_one_or_none()
    if duplicate: raise HTTPException(400,"Эта активность уже добавлена в этот день")
    position=(await db.execute(select(func.count(TripActivity.id)).where(TripActivity.trip_day_id==day_id))).scalar_one(); db.add(TripActivity(trip_day_id=day_id,attraction_id=data.attraction_id,start_time=data.start_time,end_time=data.end_time,position=position,notes=data.notes,custom_price=data.custom_price)); await db.commit(); t,days=await owned_trip(t.id,uid,db); return trip_json(t,days)

@router.patch("/trips/{trip_id}/activities/{activity_id}")
async def update_trip_activity(trip_id:int,activity_id:int,data:ActivityUpdate,request:Request,db:AsyncSession=Depends(get_session)):
    uid=request.session.get("user_id");
    if not uid: raise HTTPException(401,"Войдите в аккаунт")
    await owned_trip(trip_id,uid,db); a=(await db.execute(select(TripActivity).join(TripDay,TripActivity.trip_day_id==TripDay.id).where(TripActivity.id==activity_id,TripDay.trip_id==trip_id))).scalar_one_or_none()
    if not a: raise HTTPException(404,"Активность маршрута не найдена")
    for key in ("start_time","end_time","notes","position"):
        if getattr(data,key) is not None:setattr(a,key,getattr(data,key))
    await db.commit(); t,days=await owned_trip(trip_id,uid,db); return trip_json(t,days)

@router.delete("/trips/{trip_id}/activities/{activity_id}")
async def delete_trip_activity(trip_id:int,activity_id:int,request:Request,db:AsyncSession=Depends(get_session)):
    uid=request.session.get("user_id");
    if not uid: raise HTTPException(401,"Войдите в аккаунт")
    await owned_trip(trip_id,uid,db); a=(await db.execute(select(TripActivity).join(TripDay,TripActivity.trip_day_id==TripDay.id).where(TripActivity.id==activity_id,TripDay.trip_id==trip_id))).scalar_one_or_none()
    if not a: raise HTTPException(404,"Активность маршрута не найдена")
    await db.delete(a); await db.commit(); return {"message":"Активность удалена"}


