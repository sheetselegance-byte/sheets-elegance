def test_admin_me_requires_auth(client):
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 401


def test_admin_me_with_admin(auth_admin, client):
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 200
    data = r.json()
    assert data["email"] == "admin@example.com"
    assert data["role"] == "admin"
