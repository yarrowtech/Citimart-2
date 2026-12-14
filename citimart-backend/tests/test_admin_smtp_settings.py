# tests/test_admin_smtp_settings.py
from unittest.mock import patch

from werkzeug.security import generate_password_hash

from database import users_collection, platform_settings_collection
from utils.crypto_utils import encrypt_secret, decrypt_secret
from utils.email_utils import invalidate_smtp_cache


def _admin_headers(client, email="smtpadmin@test.com"):
    users_collection.insert_one({
        "name": "SMTP Admin", "email": email,
        "password": generate_password_hash("adminpass"), "role": "admin",
    })
    token = client.post("/auth/login/admin", json={"email": email, "password": "adminpass"}).get_json()["token"]
    return {"Authorization": f"Bearer {token}"}


class TestCryptoUtils:
    def test_encrypt_then_decrypt_round_trips(self):
        assert decrypt_secret(encrypt_secret("super-secret-pass")) == "super-secret-pass"

    def test_empty_string_round_trips_to_empty(self):
        assert encrypt_secret("") == ""
        assert decrypt_secret("") == ""

    def test_garbage_token_decrypts_to_empty_instead_of_raising(self):
        assert decrypt_secret("not-a-real-fernet-token") == ""


class TestSmtpSettingsAuth:
    def test_get_requires_admin_token(self, client):
        res = client.get("/admin/settings/smtp")
        assert res.status_code == 401

    def test_put_requires_admin_token(self, client):
        res = client.put("/admin/settings/smtp", json={"host": "smtp.x.com", "user": "a@x.com"})
        assert res.status_code == 401

    def test_non_admin_token_rejected(self, client):
        users_collection.insert_one({
            "name": "Cust", "email": "cust@test.com",
            "password": generate_password_hash("custpass"), "role": "customer",
        })
        token = client.post("/auth/login/customer", json={"email": "cust@test.com", "password": "custpass"}).get_json()["token"]
        res = client.get("/admin/settings/smtp", headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == 403


class TestSmtpSettingsCrud:
    def test_get_defaults_when_unset(self, client):
        headers = _admin_headers(client)
        res = client.get("/admin/settings/smtp", headers=headers)
        data = res.get_json()
        assert res.status_code == 200
        assert data["host"] == ""
        assert data["passwordSet"] is False

    def test_update_requires_host_and_user(self, client):
        headers = _admin_headers(client)
        res = client.put("/admin/settings/smtp", json={"host": "", "user": ""}, headers=headers)
        assert res.status_code == 400

    def test_update_then_get_reflects_saved_fields(self, client):
        headers = _admin_headers(client)
        res = client.put("/admin/settings/smtp", json={
            "host": "smtp.mailgun.org", "port": 465, "user": "noreply@citimart.com",
            "fromAddress": "no-reply@citimart.com", "useTls": False, "password": "app-password-123",
        }, headers=headers)
        assert res.status_code == 200

        get_res = client.get("/admin/settings/smtp", headers=headers)
        data = get_res.get_json()
        assert data["host"] == "smtp.mailgun.org"
        assert data["port"] == 465
        assert data["user"] == "noreply@citimart.com"
        assert data["fromAddress"] == "no-reply@citimart.com"
        assert data["useTls"] is False
        assert data["passwordSet"] is True

    def test_password_never_returned_in_plaintext(self, client):
        headers = _admin_headers(client)
        client.put("/admin/settings/smtp", json={
            "host": "smtp.mailgun.org", "user": "noreply@citimart.com", "password": "app-password-123",
        }, headers=headers)

        get_res = client.get("/admin/settings/smtp", headers=headers)
        assert "password" not in get_res.get_json()

        raw_doc = platform_settings_collection.find_one({"_id": "platform"})
        assert raw_doc["smtp"]["password"] != "app-password-123"  # stored encrypted, not plaintext
        assert decrypt_secret(raw_doc["smtp"]["password"]) == "app-password-123"

    def test_blank_password_on_update_keeps_existing_password(self, client):
        headers = _admin_headers(client)
        client.put("/admin/settings/smtp", json={
            "host": "smtp.mailgun.org", "user": "noreply@citimart.com", "password": "original-pass",
        }, headers=headers)
        client.put("/admin/settings/smtp", json={
            "host": "smtp.mailgun.org", "user": "noreply@citimart.com", "fromAddress": "updated@citimart.com",
        }, headers=headers)

        raw_doc = platform_settings_collection.find_one({"_id": "platform"})
        assert decrypt_secret(raw_doc["smtp"]["password"]) == "original-pass"
        assert raw_doc["smtp"]["fromAddress"] == "updated@citimart.com"


class TestSmtpTestEmail:
    def test_test_email_requires_admin_token(self, client):
        res = client.post("/admin/settings/smtp/test")
        assert res.status_code == 401

    @patch("utils.email_utils.smtplib.SMTP")
    def test_test_email_sends_to_logged_in_admin(self, mock_smtp, client):
        invalidate_smtp_cache()
        headers = _admin_headers(client, email="realadmin@test.com")
        client.put("/admin/settings/smtp", json={
            "host": "smtp.mailgun.org", "user": "noreply@citimart.com", "password": "app-password-123",
        }, headers=headers)

        res = client.post("/admin/settings/smtp/test", headers=headers)
        assert res.status_code == 200
        assert "realadmin@test.com" in res.get_json()["message"]
        mock_smtp.return_value.sendmail.assert_called_once()
        sent_to = mock_smtp.return_value.sendmail.call_args[0][1]
        assert sent_to == ["realadmin@test.com"]

    @patch("utils.email_utils.smtplib.SMTP", side_effect=Exception("connection refused"))
    def test_test_email_failure_returns_502(self, mock_smtp, client):
        invalidate_smtp_cache()
        headers = _admin_headers(client, email="failadmin@test.com")
        res = client.post("/admin/settings/smtp/test", headers=headers)
        assert res.status_code == 502
