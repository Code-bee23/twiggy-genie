from __future__ import annotations

import uuid

from app.core.security import create_access_token
from app.models.dish import Dish
from app.models.restaurant import Restaurant
from app.services.seeder import seed_dataset
from tests.conftest import auth_headers, make_eval_token


def test_seeder_is_repeatable_and_preserves_ids(client, db_session):
    stats = seed_dataset(db_session)
    assert stats["total_restaurants"] == 120
    assert stats["total_dishes"] == 3000
    assert stats["restaurants_inserted"] == 0
    assert stats["dishes_inserted"] == 0

    r1 = db_session.get(Restaurant, "R001")
    d1 = db_session.get(Dish, "D0001")
    assert r1 is not None and r1.city == "Bengaluru"
    assert d1 is not None and d1.restaurant_id == "R001"
    assert isinstance(d1.allergens, list)


def test_signup_login_me_and_invalid_tokens(client):
    email = f"user-{uuid.uuid4().hex[:8]}@example.com"
    r = client.post(
        "/api/auth/signup",
        json={
            "name": "Aarav Tester",
            "email": email,
            "password": "StrongPassword123!",
            "diet": "veg",
            "allergens": ["peanuts", "tree nuts"],
            "city": "Bengaluru",
            "budget": 600,
        },
    )
    assert r.status_code == 201, r.text
    data = r.json()
    token = data["token"]
    assert data["user"]["allergens"] == ["peanut", "tree_nut"]  # normalized!

    # Duplicate signup rejected
    r_dup = client.post(
        "/api/auth/signup",
        json={"name": "Dup", "email": email, "password": "StrongPassword123!"},
    )
    assert r_dup.status_code == 409

    # Login works
    r_login = client.post("/api/auth/login", json={"email": email, "password": "StrongPassword123!"})
    assert r_login.status_code == 200
    assert r_login.json()["token"]

    # Wrong password rejected
    r_bad = client.post("/api/auth/login", json={"email": email, "password": "wrong"})
    assert r_bad.status_code == 401

    # /me with valid token
    r_me = client.get("/api/auth/me", headers=auth_headers(token))
    assert r_me.status_code == 200
    assert r_me.json()["email"] == email

    # Invalid token rejected
    assert client.get("/api/auth/me", headers=auth_headers("not.a.jwt")).status_code == 401
    assert client.get("/api/auth/me").status_code == 401

    # Expired token rejected
    expired = create_access_token(data["user"]["id"], email=email, expires_minutes=-5)
    assert client.get("/api/auth/me", headers=auth_headers(expired)).status_code == 401


def test_eval_token_creates_fresh_isolated_users(client):
    t1 = make_eval_token(client, diet="veg", allergens=["peanuts"], city="Bengaluru", budget=500)
    t2 = make_eval_token(client, diet="jain", allergens=["gluten"], city="Mumbai", budget=800)
    assert t1 != t2

    u1 = client.get("/api/profile", headers=auth_headers(t1)).json()
    u2 = client.get("/api/profile", headers=auth_headers(t2)).json()
    assert u1["id"] != u2["id"]
    assert u1["diet"] == "veg" and u1["allergens"] == ["peanut"] and u1["city"] == "Bengaluru"
    assert u2["diet"] == "jain" and u2["allergens"] == ["gluten"] and u2["city"] == "Mumbai"


def test_user_isolation_cart_and_orders(client, db_session):
    t1 = make_eval_token(client, diet="nonveg", allergens=[], city="Bengaluru")
    t2 = make_eval_token(client, diet="nonveg", allergens=[], city="Bengaluru")

    # User 1 adds dish D0001 and places order
    r_add = client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=auth_headers(t1))
    assert r_add.status_code == 200, r_add.text
    prev = client.post("/api/orders/preview", json={}, headers=auth_headers(t1)).json()
    cid = prev["confirmation_id"]

    # User 2 cannot use User 1's confirmation ID
    r_cross_place = client.post("/api/orders/place", json={"confirmation_id": cid}, headers=auth_headers(t2))
    assert r_cross_place.status_code == 403

    # User 2's cart is empty
    c2 = client.get("/api/cart", headers=auth_headers(t2)).json()
    assert c2["items"] == []

    # User 1 places order
    order = client.post("/api/orders/place", json={"confirmation_id": cid}, headers=auth_headers(t1)).json()
    oid = order["id"]

    # User 2 cannot view or cancel User 1's order
    assert client.get(f"/api/orders/{oid}", headers=auth_headers(t2)).status_code == 403
    assert client.post(f"/api/orders/{oid}/cancel", json={}, headers=auth_headers(t2)).status_code == 403
