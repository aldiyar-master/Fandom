"""Интеграционные тесты настоящего PostgreSQL, только в отдельной *_test БД."""
import os
import unittest
from uuid import uuid4
from io import BytesIO
from unittest.mock import patch
from fastapi.testclient import TestClient
from PIL import Image
from app import auth_api
from app.main import app
from app.database import connect, one
from app.setup_db import setup
from app.artwork_api import UPLOADS


@unittest.skipUnless(os.getenv("FANDOM_TEST_DB_NAME","").lower().endswith("_test"),"Укажите отдельную БД *_test")
class PostgresTests(unittest.TestCase):
    def test_full_flow(self):
        test_name=os.environ["FANDOM_TEST_DB_NAME"]
        stamp=uuid4().hex[:12]
        name="tester_"+stamp
        community="Test_"+stamp
        made_users=[]
        made_art=[]
        imported_name=community+"_import"
        tokens={}
        def mail(email,token,invited=False):
            tokens[email]=token
        with patch.dict(os.environ,{"DB_NAME":test_name,"JWT_SECRET":"test-secret-only-not-production-abcdef123456"}):
            setup()
            try:
                with patch.object(auth_api,"send_verification",mail), TestClient(app) as client:
                    def make_user(username,role="user"):
                        email=username+"@example.org"
                        password="Test-password-123456"
                        res=client.post("/auth/register",json={"username":username,"email":email,"password":password})
                        self.assertEqual(res.status_code,201,res.text)
                        user=res.json()
                        made_users.append(user["id"])
                        self.assertFalse(user["email_verified"])
                        self.assertNotIn("password_hash",user)
                        self.assertEqual(client.post("/auth/login",data={"username":username,"password":password}).status_code,403)
                        res=client.post("/auth/verify",json={"token":tokens[email]})
                        self.assertEqual(res.status_code,200,res.text)
                        self.assertEqual(client.post("/auth/verify",json={"token":tokens[email]}).status_code,400)
                        if role!="user":
                            with connect() as db:
                                db.execute("UPDATE users SET role_id=(SELECT id FROM roles WHERE name=%s) WHERE id=%s",(role,user["id"]))
                        res=client.post("/auth/login",data={"username":username,"password":password})
                        self.assertEqual(res.status_code,200,res.text)
                        return user["id"],{"Authorization":"Bearer "+res.json()["access_token"]}
                    admin,ad=make_user(name+"_a","admin")
                    uid,member=make_user(name+"_b")
                    cid,creator=make_user(name+"_c","creator")
                    res=client.post("/fandoms/",json={"name":community,"category":"Games"},headers=ad)
                    self.assertEqual(res.status_code,201,res.text)
                    fid=res.json()["id"]
                    self.assertEqual(client.post("/fandoms/",json={"name":community},headers=member).status_code,403)
                    self.assertEqual(client.get("/health/db").json()["status"],"OK")
                    self.assertGreaterEqual(len(client.get("/fandoms/").json()),89)
                    self.assertIn(community,client.get("/fandoms/names").json())
                    self.assertEqual(client.get("/fandoms/search",params={"name":community}).json()[0]["id"],fid)
                    self.assertEqual(client.put(f"/fandoms/{fid}",headers=ad,json={"name":community,"category":"Games","members":123,"description":"Test"}).status_code,200)
                    self.assertEqual(client.get(f"/fandoms/{fid}").json()["members"],123)
                    imported=client.post("/fandoms/import/json",headers=ad,json=[{"name":imported_name,"category":"Games","members":2}])
                    self.assertEqual(imported.json(),{"added":1,"skipped":0})
                    imported_id=client.get("/fandoms/search",params={"name":imported_name}).json()[0]["id"]
                    self.assertEqual(client.delete(f"/fandoms/{imported_id}",headers=ad).status_code,204)
                    self.assertEqual(client.get(f"/fandoms/{imported_id}").status_code,404)
                    self.assertEqual(client.post(f"/fandoms/{fid}/join",headers=member).status_code,200)
                    self.assertEqual(client.get(f"/fandoms/{fid}").json()["joined_members"],1)
                    res=client.post(f"/fandoms/{fid}/threads",json={"title":"Hello","content":"Talk about the fandom"},headers=member)
                    self.assertEqual(res.status_code,201,res.text)
                    tid=res.json()["id"]
                    self.assertEqual(client.post(f"/threads/{tid}/comments",json={"content":"Nice"},headers=creator).status_code,201)
                    self.assertEqual(client.get(f"/threads/{tid}/comments").json()[0]["content"],"Nice")
                    self.assertEqual(client.post(f"/likes/thread/{tid}",headers=creator).json()["likes"],1)
                    self.assertEqual(client.post(f"/likes/thread/{tid}",headers=creator).json()["likes"],1)
                    self.assertEqual(client.delete(f"/likes/thread/{tid}",headers=creator).json()["likes"],0)
                    with client.websocket_connect(f"/ws/chat/{fid}") as first, client.websocket_connect(f"/ws/chat/{fid}") as second:
                        self.assertEqual(first.receive_json()["type"], "ready")
                        self.assertEqual(second.receive_json()["type"], "ready")
                        result=client.post(f"/fandoms/{fid}/chat",json={"content":"Hello chat"},headers=member)
                        self.assertEqual(result.status_code,201,result.text)
                        self.assertEqual(first.receive_json()["message"]["id"],result.json()["id"])
                        self.assertEqual(second.receive_json()["message"]["content"],"Hello chat")
                        first.send_json({"type":"message","content":"not authorized","token":"bad-token"})
                        self.assertEqual(first.receive_json()["type"],"error")
                        second.send_json({"type":"message","content":"Live reply","token":creator["Authorization"].split()[1]})
                        self.assertEqual(first.receive_json()["message"]["content"],"Live reply")
                        self.assertEqual(second.receive_json()["message"]["content"],"Live reply")
                    self.assertEqual([m["content"] for m in client.get(f"/fandoms/{fid}/chat").json()],["Hello chat","Live reply"])
                    buf=BytesIO();Image.new("RGB",(32,32),"red").save(buf,format="PNG")
                    files={"image":("art.png",buf.getvalue(),"image/png")}
                    self.assertEqual(client.post(f"/fandoms/{fid}/artworks",headers=member,data={"title":"My art"},files=files).status_code,403)
                    res=client.post(f"/fandoms/{fid}/artworks",headers=creator,data={"title":"My art"},files=files)
                    self.assertEqual(res.status_code,201,res.text)
                    img=res.json()["image_path"]
                    made_art.append(img.split("/")[-1])
                    self.assertEqual(client.get(img).status_code,200)
                    report=client.post("/reports/",headers=creator,json={"kind":"thread","target_id":tid,"reason":"Test report"})
                    self.assertEqual(report.status_code,201,report.text)
                    self.assertEqual(client.put(f"/reports/{report.json()['id']}",headers=ad,json={"status":"resolved"}).status_code,200)
                    self.assertEqual(client.put(f"/auth/users/{uid}/ban",headers=ad,json={"is_banned":True,"reason":"Test"}).status_code,200)
                    self.assertEqual(client.get("/auth/me",headers=member).status_code,401)
                    self.assertEqual(client.post(f"/fandoms/{fid}/chat",headers=member,json={"content":"banned"}).status_code,401)
                    setup() # повторная миграция не пересоздаёт таблицы
                    self.assertEqual(client.get(f"/fandoms/{fid}/chat").json()[1]["content"],"Live reply")
                    self.assertNotIn("password_hash",client.get("/auth/users/export",headers=ad).json()[0])
                    with connect() as db:
                        self.assertEqual(one(db,"SELECT count(*) AS n FROM threads WHERE fandom_id=%s",(fid,))["n"],1)
            finally:
                with connect() as db:
                    db.execute("DELETE FROM fandoms WHERE name IN (%s,%s)",(community,imported_name))
                    for uid in made_users:
                        db.execute("DELETE FROM users WHERE id=%s",(uid,))
                for filename in made_art:
                    (UPLOADS/filename).unlink(missing_ok=True)
