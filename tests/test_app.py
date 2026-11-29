import pytest
from services.recommendations import score

class Item:
    rating=5; price=1000; duration=3; city='Казань'; category='Природа'

def test_recommendation_prefers_matching_preferences():
    assert score(Item(), 'Казань', 'Природа', 1000, 3) > score(Item(), 'Москва', 'Экскурсии', 500, 8)

@pytest.mark.asyncio
async def test_async_marker():
    assert True

