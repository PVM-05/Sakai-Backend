# EN: Tests of the public behaviour: accounts, permissions, products, releases and feedback.
# VI: Kiểm thử hành vi công khai: tài khoản, phân quyền, sản phẩm, phiên bản và góp ý.
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.database import get_db
from app.main import app
from app.login_limit import MAX_ATTEMPTS, WINDOW
from app.models import LoginAttempt, RefreshToken, User
from app.users import email_exists
from tests.conftest import PASSWORD

RELEASE = {
    "version": "1.0.0",
    "notes": "Bản đầu tiên",
    "download_url": "https://example.com/sakai.exe",
    "is_published": True,
}


PRODUCT = {
    "slug": "sakai-studio",
    "name": "Sakai Studio",
    "summary": "Việt hóa video",
    "image_path": "/xoa-phu-de.webp",
    "is_published": True,
}


@pytest.fixture
def product_id(admin_client):
    return admin_client.post("/api/admin/products", json=PRODUCT).json()["id"]


def test_register_login_logout(client):
    data = {"email": "Khach@Example.com", "name": "Khách", "password": PASSWORD}
    response = client.post("/api/auth/register", json=data)
    assert response.status_code == 201
    assert "password" not in response.text
    assert "httponly" in response.headers["set-cookie"].lower()
    assert client.get("/api/auth/me").json()["email"] == "khach@example.com"

    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401

    login = {"email": "khach@example.com", "password": PASSWORD}
    assert client.post("/api/auth/login", json=login).status_code == 200
    assert client.post("/api/auth/register", json=data).status_code == 409


@pytest.mark.parametrize("email", ["khach@example.com", "khong-co@example.com"])
def test_wrong_login_gives_same_answer(user_client, email):
    response = user_client.post("/api/auth/login", json={"email": email, "password": "sai"})
    assert response.status_code == 401
    assert response.json()["detail"] == "Email hoặc mật khẩu không đúng"


@pytest.mark.parametrize("email", ["khach@example.com", "khong-co@example.com"])
def test_too_many_wrong_logins(user_client, db, email):
    def login(password):
        data = {"email": email, "password": password}
        return user_client.post("/api/auth/login", json=data)

    for _ in range(MAX_ATTEMPTS):
        assert login("sai").status_code == 401
    # EN: Even the right password waits, otherwise the answer would confirm a guess.
    # VI: Mật khẩu đúng cũng phải chờ, nếu không câu trả lời sẽ xác nhận mật khẩu đoán trúng.
    blocked = login(PASSWORD)
    assert blocked.status_code == 429
    assert "5 phút" in blocked.json()["detail"]
    assert 0 < int(blocked.headers["retry-after"]) <= WINDOW.total_seconds()

    other = {"email": "nguoi-khac@example.com", "password": "sai"}
    assert user_client.post("/api/auth/login", json=other).status_code == 401

    db.execute(update(LoginAttempt).values(created_at=LoginAttempt.created_at - WINDOW))
    db.commit()
    assert login("sai").status_code == 401


def test_right_password_resets_wrong_logins(user_client):
    data = {"email": "khach@example.com", "password": PASSWORD}
    for _ in range(3):
        for _ in range(MAX_ATTEMPTS - 1):
            user_client.post("/api/auth/login", json={**data, "password": "sai"})
        assert user_client.post("/api/auth/login", json=data).status_code == 200


# EN: Each request needs its own database session here, like in production.
# VI: Ở đây mỗi yêu cầu cần phiên cơ sở dữ liệu riêng, giống khi chạy thật.
def test_wrong_logins_sent_together(user_client, engine):
    def own_session():
        with sessionmaker(engine, expire_on_commit=False)() as session:
            yield session

    app.dependency_overrides[get_db] = own_session

    def attempt(_):
        data = {"email": "khach@example.com", "password": "sai"}
        return TestClient(app).post("/api/auth/login", json=data).status_code

    with ThreadPoolExecutor(12) as pool:
        codes = list(pool.map(attempt, range(12)))
    assert codes.count(401) == MAX_ATTEMPTS
    assert codes.count(429) == 12 - MAX_ATTEMPTS


def test_validation_does_not_echo_password(client):
    data = {"email": "khach@example.com", "name": "Khách", "password": "ngan"}
    response = client.post("/api/auth/register", json=data)
    assert response.status_code == 422
    assert response.json() == {"detail": "Mật khẩu cần từ 8 đến 128 ký tự"}


# EN: Security: extra fields in the request must be ignored.
# VI: Bảo mật: trường thừa trong yêu cầu phải bị bỏ qua.
def test_register_cannot_grant_admin(client):
    data = {"email": "a@example.com", "name": "A", "password": PASSWORD, "is_admin": True}
    assert client.post("/api/auth/register", json=data).json()["is_admin"] is False


# EN: The access cookie lasts 15 minutes. After that the refresh cookie must open a new
# session, and presenting the old one again later must close every session.
# VI: Cookie truy cập chỉ sống 15 phút. Sau đó cookie refresh phải mở được phiên mới, còn trình
# lại cookie cũ sau đó thì phải đóng mọi phiên.
def test_refresh_keeps_user_logged_in(user_client, db):
    old = user_client.cookies["sakai_refresh"]
    user_client.cookies.delete("sakai_session")
    assert user_client.get("/api/auth/me").status_code == 401
    response = user_client.post("/api/auth/refresh")
    assert response.status_code == 200
    assert response.json()["created_at"].endswith("Z")
    assert user_client.get("/api/auth/me").status_code == 200

    new = user_client.cookies["sakai_refresh"]
    assert new != old
    age_revoked_tokens(db)
    assert refresh_with(user_client, old) == 401
    assert refresh_with(user_client, new) == 401


def refresh_with(client, token):
    client.cookies.clear()
    client.cookies.set("sakai_refresh", token)
    return client.post("/api/auth/refresh").status_code


# EN: Moves the moment of revocation back, as if the grace period had passed.
# VI: Lùi thời điểm thu hồi, như thể đã qua khoảng thời gian cho phép.
def age_revoked_tokens(db):
    past = datetime.now(timezone.utc) - timedelta(seconds=settings.refresh_reuse_grace_seconds + 1)
    db.execute(
        update(RefreshToken).where(RefreshToken.revoked_at.is_not(None)).values(revoked_at=past)
    )
    db.commit()


# EN: Two tabs share one cookie, so both may send it when the session expires. Real threads and
# separate database sessions are used, as on the server.
# VI: Hai thẻ dùng chung một cookie nên có thể cùng gửi khi phiên hết hạn. Dùng luồng thật và
# phiên cơ sở dữ liệu riêng, giống trên máy chủ.
def test_tabs_can_refresh_together(user_client, engine):
    token = user_client.cookies["sakai_refresh"]
    make_session = sessionmaker(engine, expire_on_commit=False)

    def own_session():
        with make_session() as session:
            yield session

    app.dependency_overrides[get_db] = own_session
    tabs = [TestClient(app) for _ in range(4)]
    with ThreadPoolExecutor(len(tabs)) as pool:
        assert list(pool.map(lambda tab: refresh_with(tab, token), tabs)) == [200] * len(tabs)
    for tab in tabs:
        assert tab.get("/api/auth/me").status_code == 200
        assert tab.post("/api/auth/refresh").status_code == 200


# EN: Using the old cookie does not extend the grace period.
# VI: Dùng lại cookie cũ không kéo dài khoảng thời gian cho phép.
def test_grace_period_is_not_extended(user_client, db):
    old = user_client.cookies["sakai_refresh"]
    assert refresh_with(user_client, old) == 200
    revoked_at = db.query(RefreshToken.revoked_at).order_by(RefreshToken.id).limit(1)
    first = revoked_at.scalar()
    assert refresh_with(user_client, old) == 200
    assert revoked_at.scalar() == first


# EN: The grace period only covers rotation. After logout or a new password, old cookies stop
# working at once.
# VI: Khoảng thời gian cho phép chỉ áp dụng khi thay token. Sau khi đăng xuất hoặc đổi mật khẩu,
# cookie cũ hết tác dụng ngay.
@pytest.mark.parametrize("action", ["logout", "change-password"])
def test_closed_session_cannot_be_reopened(user_client, action):
    first = user_client.cookies["sakai_refresh"]
    assert user_client.post("/api/auth/refresh").status_code == 200
    second = user_client.cookies["sakai_refresh"]
    body = {"current_password": PASSWORD, "new_password": PASSWORD + "-moi"}
    response = user_client.post(f"/api/auth/{action}", json=body)
    assert response.status_code == 204
    assert refresh_with(user_client, first) == 401
    assert refresh_with(user_client, second) == 401


def test_expired_refresh_is_rejected(user_client, db):
    past = datetime.now(timezone.utc) - timedelta(seconds=1)
    db.execute(update(RefreshToken).values(expires_at=past))
    db.commit()
    assert user_client.post("/api/auth/refresh").status_code == 401


def test_forged_cookie_is_rejected(client):
    client.cookies.set("sakai_session", "khong-hop-le")
    assert client.get("/api/auth/me").status_code == 401


@pytest.mark.parametrize("path", ["products", "releases", "users", "feedback"])
def test_admin_pages_need_admin(client, user_client, path):
    assert client.get(f"/api/admin/{path}").status_code == 401
    assert user_client.get(f"/api/admin/{path}").status_code == 403


def test_product_release_and_download_count(client, admin_client, product_id):
    release = {**RELEASE, "product_id": product_id}
    created = admin_client.post("/api/admin/releases", json=release)
    assert created.status_code == 201
    assert admin_client.post("/api/admin/releases", json=release).status_code == 409
    assert admin_client.post("/api/admin/products", json=PRODUCT).status_code == 409

    assert [item["slug"] for item in client.get("/api/products").json()] == ["sakai-studio"]
    detail = client.get("/api/products/sakai-studio").json()
    assert [item["version"] for item in detail["releases"]] == ["1.0.0"]
    assert detail["releases"][0]["created_at"].endswith("Z")
    assert "download_url" not in detail["releases"][0]

    url = f"/api/releases/{created.json()['id']}/download"
    response = client.get(url, follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == RELEASE["download_url"]
    assert admin_client.get("/api/admin/releases").json()[0]["download_count"] == 1


# EN: The website builds its download buttons from this field.
# VI: Website dựng nút tải từ trường này.
def test_latest_release(client, admin_client, product_id):
    def latest():
        return client.get("/api/products").json()[0]["latest"]

    def add(version, published):
        data = {**RELEASE, "product_id": product_id, "version": version, "is_published": published}
        assert admin_client.post("/api/admin/releases", json=data).status_code == 201

    assert latest() is None
    add("1.0.0", True)
    add("1.1.0", True)
    add("2.0.0", False)
    assert latest()["version"] == "1.1.0"
    assert "download_url" not in latest()


def test_two_products_can_share_version(admin_client, product_id):
    other = admin_client.post("/api/admin/products", json={**PRODUCT, "slug": "khac"}).json()["id"]
    for item in (product_id, other):
        data = {**RELEASE, "product_id": item}
        assert admin_client.post("/api/admin/releases", json=data).status_code == 201


def test_hidden_release_is_not_public(client, admin_client, product_id):
    release = {**RELEASE, "product_id": product_id}
    release_id = admin_client.post("/api/admin/releases", json=release).json()["id"]
    hidden = {**release, "is_published": False}
    assert admin_client.put(f"/api/admin/releases/{release_id}", json=hidden).status_code == 200
    assert client.get("/api/products/sakai-studio").json()["releases"] == []
    assert client.get(f"/api/releases/{release_id}/download").status_code == 404


# EN: Hiding a product must also block the direct download link.
# VI: Ẩn sản phẩm thì liên kết tải trực tiếp cũng phải bị chặn.
def test_hidden_product_hides_its_releases(client, admin_client, product_id):
    release = {**RELEASE, "product_id": product_id}
    release_id = admin_client.post("/api/admin/releases", json=release).json()["id"]
    hidden = {**PRODUCT, "is_published": False}
    assert admin_client.put(f"/api/admin/products/{product_id}", json=hidden).status_code == 200
    assert client.get("/api/products").json() == []
    assert client.get("/api/products/sakai-studio").status_code == 404
    assert client.get(f"/api/releases/{release_id}/download").status_code == 404


def test_release_needs_existing_product(admin_client):
    data = {**RELEASE, "product_id": 999}
    assert admin_client.post("/api/admin/releases", json=data).status_code == 404


@pytest.mark.parametrize("url", ["http://example.com/a.exe", "javascript:alert(1)"])
def test_download_url_must_be_https(admin_client, product_id, url):
    data = {**RELEASE, "product_id": product_id, "download_url": url}
    assert admin_client.post("/api/admin/releases", json=data).status_code == 422


@pytest.mark.parametrize("path", ["//example.com/a.png", "https://example.com/a.png", "a.png"])
def test_image_must_be_local(admin_client, path):
    data = {**PRODUCT, "image_path": path}
    assert admin_client.post("/api/admin/products", json=data).status_code == 422


def test_feedback(client, user_client, admin_client):
    assert client.post("/api/feedback", json={"message": "Chào"}).status_code == 401
    assert user_client.post("/api/feedback", json={"message": "   "}).status_code == 422
    item = user_client.post("/api/feedback", json={"message": "Rất tốt"}).json()

    listed = admin_client.get("/api/admin/feedback").json()
    assert listed[0]["user"]["email"] == "khach@example.com"
    admin_client.patch(f"/api/admin/feedback/{item['id']}", json={"is_resolved": True})
    assert user_client.get("/api/feedback").json()[0]["is_resolved"] is True
    assert admin_client.get("/api/feedback").json() == []


def test_feedback_reply(user_client, admin_client):
    item = user_client.post("/api/feedback", json={"message": "Tải ở đâu?"}).json()
    assert item["reply"] is None
    url = f"/api/admin/feedback/{item['id']}"
    assert user_client.patch(url, json={"reply": "Tự trả lời"}).status_code == 403
    assert admin_client.patch(url, json={"reply": "  "}).status_code == 422

    assert admin_client.patch(url, json={"reply": "Ở trang sản phẩm"}).status_code == 200
    seen = user_client.get("/api/feedback").json()[0]
    assert (seen["reply"], seen["is_resolved"]) == ("Ở trang sản phẩm", True)
    assert seen["replied_at"].endswith("Z")

    admin_client.patch(url, json={"is_resolved": False})
    seen = user_client.get("/api/feedback").json()[0]
    assert (seen["reply"], seen["is_resolved"]) == ("Ở trang sản phẩm", False)


# EN: A locked user loses access at once, even with a valid cookie.
# VI: Người bị khóa mất quyền ngay, dù cookie vẫn còn hạn.
def test_locked_user_loses_access(user_client, admin_client):
    user_id = user_client.get("/api/auth/me").json()["id"]
    admin_id = admin_client.get("/api/auth/me").json()["id"]
    locked = {"is_active": False}
    assert admin_client.patch(f"/api/admin/users/{user_id}", json=locked).status_code == 200
    assert user_client.get("/api/auth/me").status_code == 401
    login = {"email": "khach@example.com", "password": PASSWORD}
    assert user_client.post("/api/auth/login", json=login).status_code == 403
    assert admin_client.patch(f"/api/admin/users/{admin_id}", json=locked).status_code == 400


def test_store(client, user_client, admin_client):
    product = {**PRODUCT, "price": 50000, "category": "skill"}
    pid = admin_client.post("/api/admin/products", json=product).json()["id"]
    release = admin_client.post("/api/admin/releases", json={**RELEASE, "product_id": pid}).json()
    url = f"/api/releases/{release['id']}/download"
    data = {"product_id": pid, "price": 50000}
    assert client.post("/api/orders", json=data).status_code == 401
    assert client.get(url, follow_redirects=False).status_code == 401
    assert user_client.post("/api/orders", json={**data, "price": 1}).status_code == 409
    assert user_client.post("/api/orders", json=data).status_code == 201
    assert user_client.post("/api/orders", json=data).status_code == 409
    assert user_client.get(url, follow_redirects=False).status_code == 403
    assert admin_client.get("/api/orders").json() == []
    assert user_client.get("/api/admin/orders").status_code == 403
    order = admin_client.get("/api/admin/orders").json()[0]
    assert order["email"] == "khach@example.com"
    path = f"/api/admin/orders/{order['id']}"
    assert user_client.patch(path, json={"status": "paid"}).status_code == 403
    assert admin_client.patch(path, json={"status": "cancelled"}).status_code == 204
    assert admin_client.patch(path, json={"status": "paid"}).status_code == 409
    new = user_client.post("/api/orders", json=data).json()
    admin_client.put(f"/api/admin/products/{pid}", json={**product, "price": 120000})
    assert user_client.get("/api/orders").json()[0]["price"] == 50000
    assert admin_client.patch(f"/api/admin/orders/{new['id']}", json={"status":"paid"}).status_code == 204
    assert user_client.get(url, follow_redirects=False).status_code == 302
    assert user_client.post("/api/orders", json={**data, "price": 120000}).status_code == 409


@pytest.fixture
def order(user_client, admin_client):
    product = admin_client.post("/api/admin/products", json={**PRODUCT, "price": 50000}).json()
    data = {"product_id": product["id"], "price": 50000}
    return user_client.post("/api/orders", json=data).json()


def test_order_shows_how_to_pay(user_client, admin_client, order, monkeypatch):
    url = f"/api/orders/{order['id']}"
    assert user_client.get(url).json()["payment"] is None
    monkeypatch.setattr("app.config.settings.bank_name", "Ngân hàng thử")
    monkeypatch.setattr("app.config.settings.bank_account", "000111")
    monkeypatch.setattr("app.config.settings.bank_holder", "SAKAI")
    data = user_client.get(url).json()
    assert data["code"] == f"SAKAI{order['id']}"
    assert data["payment"] == {"bank": "Ngân hàng thử", "account": "000111", "holder": "SAKAI"}
    assert admin_client.get("/api/admin/orders").json()[0]["code"] == data["code"]
    admin_client.patch(f"/api/admin/orders/{order['id']}", json={"status": "paid"})
    data = user_client.get(url).json()
    assert (data["status"], data["payment"]) == ("paid", None)


def test_order_is_private(client, admin_client, order):
    url = f"/api/orders/{order['id']}"
    assert client.get(url).status_code == 401
    assert admin_client.get(url).status_code == 404
    assert client.post(url + "/cancel").status_code == 401
    assert admin_client.post(url + "/cancel").status_code == 409


def test_buyer_cancels_only_unpaid_order(user_client, admin_client, order):
    url = f"/api/orders/{order['id']}"
    assert user_client.post(url + "/cancel").status_code == 204
    assert user_client.get(url).json()["status"] == "cancelled"
    assert user_client.post(url + "/cancel").status_code == 409
    data = {"product_id": order["product"]["id"], "price": 50000}
    new = user_client.post("/api/orders", json=data).json()
    admin_client.patch(f"/api/admin/orders/{new['id']}", json={"status": "paid"})
    assert user_client.post(f"/api/orders/{new['id']}/cancel").status_code == 409
    assert user_client.get(f"/api/orders/{new['id']}").json()["status"] == "paid"


def test_email_exists(user_client, db):
    assert email_exists(db, "khach@example.com")
    assert email_exists(db, " Khach@Example.com ")
    assert not email_exists(db, "nguoi-moi@example.com")


@pytest.mark.parametrize("checked_first", [True, False])
def test_register_rejects_existing_email(client, user_client, db, monkeypatch, checked_first):
    # EN: False stands for two sign-ups at the same moment: the check misses, the database does not.
    # VI: False ứng với hai lần đăng ký cùng lúc: bước kiểm tra bỏ sót nhưng cơ sở dữ liệu vẫn chặn.
    if not checked_first:
        monkeypatch.setattr("app.routers.auth.email_exists", lambda *_: False)
    data = {"email": "KHACH@example.com", "name": "Người khác", "password": PASSWORD}
    response = client.post("/api/auth/register", json=data)
    assert response.status_code == 409
    assert response.json()["detail"] == "Email này đã được đăng ký"
    assert not response.cookies
    assert db.scalar(select(func.count()).select_from(User)) == 1


def test_edit_showcase(admin_client, client):
    video = dict(kind="video", title="Demo", src="/review/sub.mp4", poster="/review/sub.jpg")
    show = dict(features=["Tạo SRT"], needs=["Windows"], media=[video], guide="Mở ứng dụng")
    item = admin_client.post("/api/admin/products", json={**PRODUCT, "showcase": show})
    assert item.status_code == 201
    path = f"/api/admin/products/{item.json()['id']}"
    assert admin_client.put(path, json=PRODUCT).status_code == 200
    saved = client.get("/api/products/sakai-studio").json()["showcase"]
    assert saved == {**show, "media": [{**video, "note": "", "simulated": True}]}
    for src in ["//example.org/a.mp4", "/../a.mp4", "/a.svg", "https://example.org/a.mp4"]:
        body = {**PRODUCT, "showcase": {"media": [{**video, "src": src}]}}
        assert admin_client.put(path, json=body).status_code == 422
    assert admin_client.put(path, json={**PRODUCT, "showcase": {}}).status_code == 200
    assert client.get("/api/products").json()[0]["showcase"]["media"] == []


def test_library_after_delisting(client, user_client, admin_client):
    product = {**PRODUCT, "price": 90000}
    pid = admin_client.post("/api/admin/products", json=product).json()["id"]
    release = {**RELEASE, "product_id": pid}
    rid = admin_client.post("/api/admin/releases", json=release).json()["id"]
    url = f"/api/releases/{rid}/download"
    data = {"product_id": pid, "price": 90000}
    oid = user_client.post("/api/orders", json=data).json()["id"]
    assert client.get("/api/library").status_code == 401
    assert user_client.get("/api/library").json() == []
    admin_client.patch(f"/api/admin/orders/{oid}", json={"status": "paid"})
    admin_client.put(f"/api/admin/products/{pid}", json={**product, "is_published": False})
    assert client.get(url, follow_redirects=False).status_code == 404
    assert admin_client.get("/api/library").json() == []
    assert admin_client.post("/api/orders", json=data).status_code == 404
    owned = user_client.get("/api/library").json()[0]["product"]
    assert owned["releases"][0]["id"] == rid
    assert "download_url" not in owned["releases"][0]
    assert user_client.get(url, follow_redirects=False).status_code == 302
    admin_client.put(f"/api/admin/releases/{rid}", json={**release, "is_published": False})
    assert user_client.get("/api/library").json()[0]["product"]["releases"] == []
    assert user_client.get(url, follow_redirects=False).status_code == 404
