import io

from PIL import Image


def _png(w=3000, h=1500, color=(240, 240, 240)):
    b = io.BytesIO()
    Image.new("RGBA", (w, h), color + (255,)).save(b, "PNG")
    return b.getvalue()


def _heic():
    from pillow_heif import from_pillow
    b = io.BytesIO()
    from_pillow(Image.new("RGB", (800, 600), (10, 120, 200))).save(b, quality=60)
    return b.getvalue()


def test_photo_upload_ocr_and_view(client):
    files = [("files", ("tahta1.png", _png(), "image/png")),
             ("files", ("tahta2.heic", _heic(), "image/heic"))]
    r = client.post("/api/upload-images", files=files, data={"course": "Physics 1", "title": "Ders 5 tahta"})
    assert r.status_code == 200, r.text
    up = r.json()
    assert up["title"] == "Ders 5 tahta" and len(up["pages"]) == 2
    p0 = up["pages"][0]
    assert max(p0["width"], p0["height"]) == 2000  # resized
    img = client.get(p0["url"])
    assert img.status_code == 200 and img.headers["content-type"] == "image/jpeg"
    assert Image.open(io.BytesIO(img.content)).format == "JPEG"

    texts = {str(p0["slide_id"]): "Newton's Second Law\nF = m a\nMomentum: the product of mass and velocity\np = m v",
             str(up["pages"][1]["slide_id"]): ""}
    r = client.post(f"/api/topics/{up['topic_id']}/ocr", json={"texts": texts})
    assert r.status_code == 200, r.text
    c = r.json()["counts"]
    assert c["pages"] == 2 and c.get("equation", 0) >= 1 and c["words"] > 5
    # idempotent: running OCR again does not duplicate items
    client.post(f"/api/topics/{up['topic_id']}/ocr", json={"texts": texts})
    t = client.get(f"/api/topics/{up['topic_id']}").json()
    assert len(t["images"]) == 2 and t["images"][0]["url"].startswith("/api/images/")
    eqs = [i for i in t["items"] if i["kind"] == "equation"]
    assert len(eqs) == c["equation"]
    assert "fotoğraf" in t["summary"]

    # deleting the topic removes its photos
    iid = t["images"][0]["id"]
    assert client.delete(f"/api/topics/{up['topic_id']}").status_code == 200
    assert client.get(f"/api/images/{iid}").status_code == 404


def test_photo_upload_rules(client):
    bad = client.post("/api/upload-images", files=[("files", ("x.png", b"not an image", "image/png"))],
                      data={"course": "Physics 1"})
    assert bad.status_code == 422
    nonimg = client.post("/api/upload-images", files=[("files", ("x.exe", b"MZ", "application/octet-stream"))])
    assert nonimg.status_code == 400
    # members can view photos but cannot upload
    from fastapi.testclient import TestClient
    client.post("/api/admin/users", json={"username": "uye2", "password": "uye-pass-2"})
    m = TestClient(client.app)
    m.post("/api/auth/login", json={"username": "uye2", "password": "uye-pass-2"})
    ok = client.post("/api/upload-images", files=[("files", ("a.jpg", _png(400, 300), "image/jpeg"))]).json()
    # the admin's photos stay private: members get the extracted content, not the pictures
    assert m.get(ok["pages"][0]["url"]).status_code == 404
    mt = m.get(f"/api/topics/{ok['topic_id']}").json()
    assert mt["images"] == [] and mt["photo_count"] == 1
    assert client.get(ok["pages"][0]["url"]).status_code == 200
    assert len(client.get(f"/api/topics/{ok['topic_id']}").json()["images"]) == 1
    # members may upload too, but only into their own private space
    own = m.post("/api/upload-images", files=[("files", ("a.png", _png(10, 10), "image/png"))]).json()
    assert client.get(own["pages"][0]["url"]).status_code == 404
    assert m.post(f"/api/topics/{ok['topic_id']}/ocr", json={"texts": {}}).status_code == 403
