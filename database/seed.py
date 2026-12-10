from sqlalchemy import select
from passlib.context import CryptContext
from database.db import Base, engine, SessionLocal
from backend.models import User, Region, City, Category, Attraction, Tour

pwd = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")
REGIONS = [("Московская область", ["Москва", "Сергиев Посад"]), ("Ленинградская область", ["Санкт-Петербург", "Выборг"]), ("Республика Татарстан", ["Казань", "Елабуга"]), ("Краснодарский край", ["Сочи", "Краснодар"]), ("Иркутская область", ["Иркутск", "Байкальск"])]
REGION_IMAGES = {
    "Московская область": "/static/images/region-moscow-kremlin.jpg",
    "Ленинградская область": "/static/images/region-petersburg-center.jpg",
    "Республика Татарстан": "/static/images/region-kazan-center.jpg",
    "Краснодарский край": "/static/images/region-krasnodar-center.jpg",
    "Иркутская область": "/static/images/region-irkutsk-center.jpg",
}
CATS = ["Активный отдых", "Релакс и отдых", "Экскурсии", "Достопримечательности", "Природа", "Развлечения"]
ITEMS = [
 ("Красная площадь", "Исторический центр Москвы", "Москва", 1200, 2, 4.9, 55.7539, 37.6208, "Достопримечательности"),
 ("Третьяковская галерея", "Коллекция русского искусства", "Москва", 900, 3, 4.8, 55.7415, 37.6208, "Экскурсии"),
 ("ВДНХ", "Парковый комплекс и музеи", "Москва", 500, 4, 4.7, 55.8286, 37.6388, "Развлечения"),
 ("Сергиева лавра", "Архитектурный ансамбль", "Сергиев Посад", 700, 3, 4.9, 56.3104, 38.1338, "Достопримечательности"),
 ("Эрмитаж", "Главный музей Санкт-Петербурга", "Санкт-Петербург", 1500, 4, 4.9, 59.9398, 30.3146, "Экскурсии"),
 ("Петергоф", "Дворцы и фонтаны", "Санкт-Петербург", 1400, 5, 4.9, 59.8845, 29.9087, "Достопримечательности"),
 ("Выборгский замок", "Средневековая крепость", "Выборг", 600, 3, 4.7, 60.7132, 28.7299, "Экскурсии"),
 ("Казанский кремль", "Исторический комплекс", "Казань", 800, 3, 4.9, 55.7982, 49.1057, "Достопримечательности"),
 ("Голубые озёра", "Природный парк", "Казань", 500, 5, 4.8, 55.9207, 49.1481, "Природа"),
 ("Роза Хутор", "Горный курорт", "Сочи", 3000, 8, 4.8, 43.6828, 40.2049, "Активный отдых"),
 ("Дендрарий Сочи", "Субтропический парк", "Сочи", 700, 3, 4.7, 43.5749, 39.7317, "Природа"),
 ("Озеро Байкал", "Побережье самого глубокого озера", "Иркутск", 2500, 8, 5.0, 53.5587, 108.1650, "Природа"),
 ("Листвянка", "Посёлок на берегу Байкала", "Иркутск", 1800, 6, 4.8, 51.8535, 104.8698, "Релакс и отдых"),
 ("Остров Ольхон", "Заповедные пейзажи Байкала", "Иркутск", 3500, 10, 4.9, 53.1548, 107.3397, "Активный отдых"),
 ("Елабуга старый город", "Купеческая архитектура", "Елабуга", 600, 3, 4.6, 55.7568, 52.0545, "Экскурсии"),
]
IMAGE_BY_CATEGORY = {
    "Достопримечательности": "/static/images/nature-placeholder.svg",
    "Экскурсии": "/static/images/nature-placeholder.svg",
    "Развлечения": "/static/images/nature-placeholder.svg",
    "Природа": "/static/images/nature-placeholder.svg",
    "Активный отдых": "/static/images/nature-placeholder.svg",
    "Релакс и отдых": "/static/images/nature-placeholder.svg",
}
IMAGE_BY_NAME = {
    "Красная площадь": "/static/images/red-square.jpg",
    "Третьяковская галерея": "/static/images/th-tretyakov.jpg",
    "ВДНХ": "/static/images/vdnh.jpg",
    "Сергиева лавра": "/static/images/sergiev-lavra.jpg",
    "Эрмитаж": "/static/images/hermitage.jpg",
    "Петергоф": "/static/images/peterhof.jpg",
    "Выборгский замок": "/static/images/vyborg-castle.jpg",
    "Казанский кремль": "/static/images/kazan-kremlin.jpg",
    "Голубые озёра": "/static/images/blue-lakes.jpg",
    "Роза Хутор": "/static/images/rosa-khutor.jpg",
    "Дендрарий Сочи": "/static/images/sochi-arboretum.jpg",
    "Озеро Байкал": "/static/images/lake-baikal.jpg",
    "Листвянка": "/static/images/listvyanka.jpg",
    "Остров Ольхон": "/static/images/olkhon.jpg",
    "Елабуга старый город": "/static/images/yelabuga.jpg",
}

async def seed_database():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with SessionLocal() as s:
        existing_users = (await s.execute(select(User))).scalars().first()
        if existing_users:
            for region in (await s.execute(select(Region))).scalars().all():
                region.description = region.description or f"Регион {region.name}: природа, культура и впечатления."
                region.cover_image = REGION_IMAGES.get(region.name, "/static/images/nature-placeholder.svg")
                region.best_season = region.best_season or "Круглый год"
            existing = (await s.execute(select(Attraction))).scalars().all()
            for a in existing:
                cat = (await s.execute(select(Category).where(Category.id == a.category_id))).scalar_one()
                a.image_url = IMAGE_BY_NAME.get(a.name, IMAGE_BY_CATEGORY[cat.name])
            await s.commit()
            return
        s.add_all([User(email="admin@travel.ru", name="Администратор", password_hash=pwd.hash("admin123"), is_admin=True), User(email="user@travel.ru", name="Студент", password_hash=pwd.hash("user123"))])
        regions, cats = {}, {}
        for rn, cities in REGIONS:
            r = Region(name=rn, cover_image=REGION_IMAGES[rn]); s.add(r); await s.flush(); regions[rn] = r
            for city in cities: s.add(City(name=city, region_id=r.id))
        for c in CATS:
            obj = Category(name=c); s.add(obj); await s.flush(); cats[c] = obj
        for name, desc, city, price, duration, rating, lat, lon, cat in ITEMS:
            region = next(r for rn, r in regions.items() if city in dict(REGIONS)[rn])
            a = Attraction(name=name, description=desc, city=city, price=price, duration=duration, rating=rating, latitude=lat, longitude=lon, image_url=IMAGE_BY_NAME.get(name, IMAGE_BY_CATEGORY[cat]), region_id=region.id, category_id=cats[cat].id)
            s.add(a); await s.flush(); s.add(Tour(title=f"{name}: прогулка и впечатления", price=price, attraction_id=a.id))
        await s.commit()

