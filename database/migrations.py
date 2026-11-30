from sqlalchemy import text
from database.db import engine

async def migrate_database():
    """Безопасно добавляет новые поля в существующую SQLite-базу."""
    async with engine.begin() as conn:
        columns = {row[1] for row in (await conn.execute(text("PRAGMA table_info(users)"))).fetchall()}
        if "avatar_url" not in columns:
            await conn.execute(text("ALTER TABLE users ADD COLUMN avatar_url VARCHAR(500)"))
        if "created_at" not in columns:
            await conn.execute(text("ALTER TABLE users ADD COLUMN created_at DATETIME"))
        await conn.execute(text("UPDATE users SET created_at = CURRENT_TIMESTAMP WHERE created_at IS NULL"))
        await conn.execute(text("""CREATE TABLE IF NOT EXISTS gallery (
            id INTEGER PRIMARY KEY, attraction_id INTEGER NOT NULL,
            image_url VARCHAR(500) NOT NULL, created_at DATETIME,
            FOREIGN KEY(attraction_id) REFERENCES attractions(id)
        )"""))
        region_columns = {row[1] for row in (await conn.execute(text("PRAGMA table_info(regions)"))).fetchall()}
        if "description" not in region_columns:
            await conn.execute(text("ALTER TABLE regions ADD COLUMN description TEXT DEFAULT ''"))
        if "cover_image" not in region_columns:
            await conn.execute(text("ALTER TABLE regions ADD COLUMN cover_image VARCHAR(500) DEFAULT '/static/images/nature-placeholder.svg'"))
        if "best_season" not in region_columns:
            await conn.execute(text("ALTER TABLE regions ADD COLUMN best_season VARCHAR(120) DEFAULT 'Круглый год'"))
