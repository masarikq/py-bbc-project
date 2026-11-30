from fastapi.testclient import TestClient
from main import app

def test_auth_profile_and_detail_api():
    with TestClient(app) as client:
        login = client.post('/api/auth/login', json={'email': 'user@travel.ru', 'password': 'user123'})
        assert login.status_code == 200
        assert client.get('/api/auth/me').json()['authenticated'] is True
        assert client.get('/api/profile').status_code == 200
        assert client.get('/api/attractions/1').status_code == 200
        assert client.get('/api/attractions/999999').status_code == 404

def test_booking_owner_protection():
    with TestClient(app) as client:
        client.post('/api/auth/login', json={'email': 'user@travel.ru', 'password': 'user123'})
        detail = client.get('/api/attractions/1').json()
        booking = client.post('/api/bookings', json={'tour_id': detail['tour_id'], 'booking_date': '2027-12-01', 'participants': 1})
        assert booking.status_code == 200
        client.post('/api/auth/logout')
        client.post('/api/auth/login', json={'email': 'admin@travel.ru', 'password': 'admin123'})
        assert client.patch(f"/api/bookings/{booking.json()['booking_id']}", json={'booking_date': '2027-12-02', 'participants': 2}).status_code == 404
