from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.core.eta import calculate_delivery_eta, haversine_km
from app.models.dish import Dish
from app.models.order import Order, OrderConfirmation
from app.models.restaurant import Restaurant
from app.services.order_service import advance_order_statuses
from tests.conftest import auth_headers, make_eval_token


def test_restaurant_search_menu_and_eta(client):
    token = make_eval_token(client, diet="veg", allergens=["peanut"], city="Bengaluru")
    resp = client.get(
        "/api/restaurants",
        params={"city": "Bengaluru", "max_price": 300, "max_delivery_minutes": 45, "open_only": True},
        headers=auth_headers(token),
    )
    assert resp.status_code == 200
    rests = resp.json()
    assert len(rests) > 0
    for r in rests:
        assert r["city"] == "Bengaluru"
        assert r["is_open"] is True
        assert r["distance_km"] is not None
        for d in r["matching_dishes"]:
            assert d["veg_type"] == "veg"
            assert "peanut" not in d["allergens"]
            assert d["price"] <= 300
            assert d["delivery_eta_minutes"] is not None

    # Menu for R001
    menu = client.get("/api/restaurants/R001/menu", headers=auth_headers(token))
    assert menu.status_code == 200
    mdata = menu.json()
    assert mdata["restaurant"]["id"] == "R001"
    assert mdata["total_dishes"] == 25

    # Haversine ETA sanity
    dist = haversine_km(12.9716, 77.5946, 13.04221, 77.61355)
    assert 7.0 < dist < 9.5
    eta = calculate_delivery_eta(10, 13.04221, 77.61355, 12.9716, 77.5946)
    assert eta["delivery_eta_minutes"] == 10 + eta["travel_minutes"]


def test_closed_restaurant_rejects_orders(client, db_session):
    closed_rest = db_session.query(Restaurant).filter(Restaurant.is_open.is_(False)).first()
    assert closed_rest is not None
    dish = db_session.query(Dish).filter(Dish.restaurant_id == closed_rest.id).first()
    token = make_eval_token(client, diet="nonveg", allergens=[], city=closed_rest.city)

    r = client.post("/api/cart/items", json={"dish_id": dish.id, "quantity": 1}, headers=auth_headers(token))
    assert r.status_code == 400
    assert "closed" in r.json()["detail"].lower()


def test_cart_crud_and_order_lifecycle_and_cancel(client, db_session):
    token = make_eval_token(client, diet="nonveg", allergens=[], city="Bengaluru")

    # Add
    c = client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=auth_headers(token)).json()
    assert c["item_count"] == 1
    item_id = c["items"][0]["item_id"]

    # Update quantity
    c = client.put(f"/api/cart/items/{item_id}", json={"quantity": 2}, headers=auth_headers(token)).json()
    assert c["item_count"] == 2

    # Preview & place
    prev = client.post("/api/orders/preview", json={}, headers=auth_headers(token)).json()
    order = client.post("/api/orders/place", json={"confirmation_id": prev["confirmation_id"]}, headers=auth_headers(token)).json()
    oid = order["id"]
    assert order["status"] == "PLACED"
    assert order["subtotal"] == round(c["subtotal"], 2)

    # Cart cleared after placement
    c_after = client.get("/api/cart", headers=auth_headers(token)).json()
    assert c_after["items"] == []

    # Simulate lifecycle advancement PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED
    expected_stages = ["ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
    for stage in expected_stages:
        ord_obj = db_session.get(Order, oid)
        ord_obj.last_transition_at = datetime.now(timezone.utc) - timedelta(seconds=120)
        db_session.commit()
        advance_order_statuses(db_session, stage_seconds=10)
        db_session.expire_all()
        assert db_session.get(Order, oid).status == stage

    # Delivered order cannot be cancelled
    assert client.post(f"/api/orders/{oid}/cancel", json={}, headers=auth_headers(token)).status_code == 400

    # Place another order and cancel it; cancelled order must never advance
    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=auth_headers(token))
    prev2 = client.post("/api/orders/preview", json={}, headers=auth_headers(token)).json()
    ord2 = client.post("/api/orders/place", json={"confirmation_id": prev2["confirmation_id"]}, headers=auth_headers(token)).json()
    c_resp = client.post(f"/api/orders/{ord2['id']}/cancel", json={"reason": "Changed mind"}, headers=auth_headers(token))
    assert c_resp.status_code == 200
    assert c_resp.json()["status"] == "CANCELLED"

    o2 = db_session.get(Order, ord2["id"])
    o2.last_transition_at = datetime.now(timezone.utc) - timedelta(seconds=120)
    db_session.commit()
    advance_order_statuses(db_session, stage_seconds=10)
    db_session.expire_all()
    assert db_session.get(Order, ord2["id"]).status == "CANCELLED"


def test_confirmation_expiry_reuse_and_invalidation(client, db_session):
    token = make_eval_token(client, diet="nonveg", allergens=[], city="Bengaluru")
    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=auth_headers(token))
    prev1 = client.post("/api/orders/preview", json={}, headers=auth_headers(token)).json()
    cid1 = prev1["confirmation_id"]

    # Cart mutation invalidates cid1
    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=auth_headers(token))
    r_inv = client.post("/api/orders/place", json={"confirmation_id": cid1}, headers=auth_headers(token))
    assert r_inv.status_code == 409

    # Fresh preview -> expire it -> rejected with 410
    prev2 = client.post("/api/orders/preview", json={}, headers=auth_headers(token)).json()
    cid2 = prev2["confirmation_id"]
    conf_obj = db_session.get(OrderConfirmation, cid2)
    conf_obj.expires_at = datetime.now(timezone.utc) - timedelta(seconds=10)
    db_session.commit()
    r_exp = client.post("/api/orders/place", json={"confirmation_id": cid2}, headers=auth_headers(token))
    assert r_exp.status_code == 410

    # Valid preview -> place -> reuse rejected with 409
    prev3 = client.post("/api/orders/preview", json={}, headers=auth_headers(token)).json()
    cid3 = prev3["confirmation_id"]
    r_ok = client.post("/api/orders/place", json={"confirmation_id": cid3}, headers=auth_headers(token))
    assert r_ok.status_code == 201
    r_reuse = client.post("/api/orders/place", json={"confirmation_id": cid3}, headers=auth_headers(token))
    assert r_reuse.status_code == 409
