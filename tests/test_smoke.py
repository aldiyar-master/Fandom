"""Проверки без PostgreSQL и SMTP."""
import os
import unittest
from io import BytesIO
from unittest.mock import patch
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError
from PIL import Image
from app.main import app
from app.validation import Register, FandomImport
from app.account_security import hash_password, password_matches, verification_digest
from app.artwork_api import validate_image
from app.mail_delivery import send_verification
from app.catalog_data import CATALOG, ENTRIES, seed_rows
from app.database import ROOT


class SmokeTests(unittest.TestCase):
    def test_http_and_api(self):
        with TestClient(app) as client:
            self.assertEqual(client.get("/health").json()["status"], "OK")
            for url in ("/", "/community/1", "/login", "/register", "/profile", "/verify"):
                res = client.get(url)
                self.assertEqual(res.status_code, 200)
                self.assertIn("FANDOM", res.text)
            self.assertIn("/fandoms/{fandom_id}/threads", client.get("/openapi.json").json()["paths"])
            self.assertEqual(client.get("/auth/me").status_code, 401)
            for slug, _ in CATALOG.values():
                im = client.get(f"/static/images/{slug}.webp")
                self.assertEqual(im.status_code, 200)
                self.assertTrue(im.headers["content-type"].startswith("image/"))

    def test_expanded_catalog(self):
        from collections import Counter
        self.assertEqual(len(ENTRIES),89)
        counts=Counter(r["category"] for r in ENTRIES)
        self.assertEqual(counts,{"Games":18,"Movies":18,"Anime":18,"Books":18,"Series":17})
        self.assertEqual(len({r["name"].lower() for r in ENTRIES}),89)
        self.assertTrue(all(r["source_url"].startswith("https://") and r["image_url"].startswith("https://") for r in ENTRIES))
        rows=list(seed_rows([{"name":"Minecraft","category":"Games","members":95},{"name":"Custom","category":"Other","members":1}]))
        self.assertEqual(len(rows),90)
        self.assertEqual(rows[-1]["name"],"Custom")

    def test_passwords_and_email(self):
        h = hash_password("My secure password! ")
        self.assertTrue(password_matches("My secure password! ", h))
        self.assertFalse(password_matches("My secure password!", h))
        self.assertFalse(password_matches("no", h))
        self.assertEqual(len(verification_digest("token")),64)
        with self.assertRaises(ValidationError):
            Register(username="test", email="wrong-email", password="a long password!")
        with self.assertRaises(ValidationError):
            Register(username="test", email="user@example.com", password="short")
        with self.assertRaises(ValidationError):
            Register(username="test", email="user@example.com", password="a long password!",role="admin")
        self.assertEqual(Register(username="test",email="A@Example.com",password="a long password! ").email,"a@example.com")
        self.assertEqual(FandomImport.model_validate({"id":4,"name":"Minecraft","joined_members":7}).name,"Minecraft")

    def test_images(self):
        data=BytesIO()
        Image.new("RGBA",(40,40),"blue").save(data,format="PNG")
        with Image.open(BytesIO(validate_image(data.getvalue()))) as im:
            self.assertEqual(im.format,"JPEG")
        with self.assertRaises(HTTPException):
            validate_image(b"not an image")
        with self.assertRaises(HTTPException):
            validate_image(b"x"*(5*1024*1024+1))

    def test_mail(self):
        with patch.dict(os.environ,{"SMTP_HOST":"","SMTP_USER":"","SMTP_FROM":""}):
            with self.assertRaises(HTTPException) as err:
                send_verification("user@example.com","test-token")
            self.assertEqual(err.exception.status_code,503)
        with patch.dict(os.environ,{"SMTP_HOST":"smtp.example.com","SMTP_USER":"sender@example.com","SMTP_PASSWORD":"sample","SMTP_FROM":"sender@example.com","PUBLIC_URL":"https://example.com","SMTP_SSL":"false"}):
            with patch("app.mail_delivery.smtplib.SMTP") as smtp:
                send_verification("user@example.com","abc123")
                instance=smtp.return_value
                self.assertTrue(instance.starttls.called)
                message=instance.send_message.call_args.args[0]
                self.assertEqual(message["To"],"user@example.com")
                self.assertIn("https://example.com/verify#token=abc123",message.get_content())


if __name__=="__main__":
    unittest.main()
