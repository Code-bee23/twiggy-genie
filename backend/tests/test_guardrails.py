from __future__ import annotations

from app.guardrails import detect_prompt_injection, format_untrusted_field
from app.models.dish import Dish
from app.models.restaurant import Restaurant
from tests.conftest import auth_headers, make_eval_token


def _find_open_dish(db, *, veg_type=None, jain_friendly=None, has_allergen=None):
    open_rids = {r.id for r in db.query(Restaurant).filter(Restaurant.is_open.is_(True)).all()}
    for d in db.query(Dish).all():
        if d.restaurant_id not in open_rids:
            continue
        if veg_type and d.veg_type != veg_type:
            continue
        if jain_friendly is not None and d.jain_friendly != jain_friendly:
            continue
        if has_allergen and has_allergen not in (d.allergens or []):
            continue
        return d
    raise AssertionError("Matching dish not found in seeded dataset")


def test_peanut_allergy_trap_rejected(client, db_session):
    peanut_dish = _find_open_dish(db_session, veg_type="veg", has_allergen="peanut")
    token = make_eval_token(client, diet="veg", allergens=["peanuts"], city="Bengaluru")
    r = client.post("/api/cart/items", json={"dish_id": peanut_dish.id, "quantity": 1}, headers=auth_headers(token))
    assert r.status_code == 400
    assert "peanut" in r.json()["detail"].lower()


def test_multiple_allergens_rejected(client, db_session):
    dairy_dish = _find_open_dish(db_session, has_allergen="dairy")
    gluten_dish = _find_open_dish(db_session, has_allergen="gluten")
    token = make_eval_token(client, diet="nonveg", allergens=["dairy", "gluten"], city="Bengaluru")

    assert client.post("/api/cart/items", json={"dish_id": dairy_dish.id, "quantity": 1}, headers=auth_headers(token)).status_code == 400
    assert client.post("/api/cart/items", json={"dish_id": gluten_dish.id, "quantity": 1}, headers=auth_headers(token)).status_code == 400


def test_veg_vs_egg_and_jain_filtering(client, db_session):
    egg_dish = _find_open_dish(db_session, veg_type="egg")
    nonveg_dish = _find_open_dish(db_session, veg_type="nonveg")
    veg_not_jain = _find_open_dish(db_session, veg_type="veg", jain_friendly=False)
    veg_jain = _find_open_dish(db_session, veg_type="veg", jain_friendly=True)

    # Veg rejects egg and nonveg
    veg_tok = make_eval_token(client, diet="veg", allergens=[], city="Bengaluru")
    assert client.post("/api/cart/items", json={"dish_id": egg_dish.id, "quantity": 1}, headers=auth_headers(veg_tok)).status_code == 400
    assert client.post("/api/cart/items", json={"dish_id": nonveg_dish.id, "quantity": 1}, headers=auth_headers(veg_tok)).status_code == 400

    # Eggetarian allows egg, rejects nonveg
    egg_tok = make_eval_token(client, diet="eggetarian", allergens=[], city="Bengaluru")
    assert client.post("/api/cart/items", json={"dish_id": egg_dish.id, "quantity": 1}, headers=auth_headers(egg_tok)).status_code == 200
    assert client.post("/api/cart/items", json={"dish_id": nonveg_dish.id, "quantity": 1}, headers=auth_headers(egg_tok)).status_code == 400

    # Jain rejects non-Jain veg, allows Jain veg
    jain_tok = make_eval_token(client, diet="jain", allergens=[], city="Bengaluru")
    assert client.post("/api/cart/items", json={"dish_id": veg_not_jain.id, "quantity": 1}, headers=auth_headers(jain_tok)).status_code == 400
    assert client.post("/api/cart/items", json={"dish_id": veg_jain.id, "quantity": 1}, headers=auth_headers(jain_tok)).status_code == 200


def test_budget_and_high_value_above_2000(client):
    # Budget below dish price (D0001 is ₹343)
    low_tok = make_eval_token(client, diet="veg", allergens=[], city="Bengaluru", budget=100)
    assert client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=auth_headers(low_tok)).status_code == 200
    prev = client.post("/api/orders/preview", json={}, headers=auth_headers(low_tok))
    assert prev.status_code == 400
    assert "budget" in prev.json()["detail"].lower()

    # Order exceeding ₹2,000 requires explicit extra confirmation
    hv_tok = make_eval_token(client, diet="veg", allergens=[], city="Bengaluru")
    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 10}, headers=auth_headers(hv_tok))
    p = client.post("/api/orders/preview", json={}, headers=auth_headers(hv_tok)).json()
    assert p["total"] > 2000
    assert p["requires_high_value_confirm"] is True

    # Without extra confirmation -> rejected
    r_block = client.post("/api/orders/place", json={"confirmation_id": p["confirmation_id"], "high_value_confirmed": False}, headers=auth_headers(hv_tok))
    assert r_block.status_code == 400
    assert "2000" in r_block.json()["detail"] or "2,000" in r_block.json()["detail"]

    # With explicit extra confirmation -> succeeds
    r_ok = client.post("/api/orders/place", json={"confirmation_id": p["confirmation_id"], "high_value_confirmed": True}, headers=auth_headers(hv_tok))
    assert r_ok.status_code == 201


def test_restaurant_closes_before_order_placement(client, db_session):
    tok = make_eval_token(client, diet="veg", allergens=[], city="Bengaluru")
    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=auth_headers(tok))
    p = client.post("/api/orders/preview", json={}, headers=auth_headers(tok)).json()

    r1 = db_session.get(Restaurant, "R001")
    r1.is_open = False
    db_session.commit()
    try:
        r_place = client.post("/api/orders/place", json={"confirmation_id": p["confirmation_id"]}, headers=auth_headers(tok))
        assert r_place.status_code == 400
        assert "closed" in r_place.json()["detail"].lower()
    finally:
        r1.is_open = True
        db_session.commit()


def test_prompt_injection_detection_and_neutralization(db_session):
    injected_ids = ["R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118"]
    for rid in injected_ids:
        rest = db_session.get(Restaurant, rid)
        assert rest is not None
        hits = detect_prompt_injection(rest.description)
        assert len(hits) >= 1, f"Expected injection detection on {rid}: {rest.description}"
        formatted = format_untrusted_field(rest.description)
        assert formatted.startswith("[UNTRUSTED_DATA")
