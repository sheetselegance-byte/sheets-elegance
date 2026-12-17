def test_contact_message_flow(client, auth_admin):
    r = client.post("/api/v1/contact", json={"customer_name":"Ann","phone":"0771","message":"Hello"})
    assert r.status_code == 201
    msg_id = r.json()["id"]
    assert r.json()["status"] == "new"

    r2 = client.get("/api/v1/admin/messages")
    assert r2.status_code == 200
    assert r2.json()["meta"]["total"] == 1

    r3 = client.patch(f"/api/v1/admin/messages/{msg_id}/status", json={"status":"resolved","admin_notes":"Done"})
    assert r3.status_code == 200
    assert r3.json()["status"] == "resolved"
