"""전체 흐름 테스트:  python test_api.py"""
import io
import time

from fastapi.testclient import TestClient

from app.main import app

png = b"\x89PNG\r\n\x1a\n" + b"0" * 100  # 가짜 이미지 (스텁은 내용을 안 봄)

with TestClient(app) as c:
    r = c.post("/api/jobs", files={"plan": ("plan.png", io.BytesIO(png), "image/png")},
               data={"wall_height": "5", "review_before_build": "true"})
    assert r.status_code == 201, r.text
    job_id = r.json()["job_id"]
    print("1. 업로드:", r.json())

    for _ in range(20):
        job = c.get(f"/api/jobs/{job_id}").json()
        if job["status"] in ("review", "done", "failed"):
            break
        time.sleep(0.2)
    print("2. 상태:", job["status"], job["progress"])
    assert job["status"] == "review", job

    rec = c.get(f"/api/jobs/{job_id}/recognition").json()
    print("3. 인식된 치수:", [(d["id"], d["value"]) for d in rec["dimensions"]])
    first = rec["dimensions"][0]["id"]
    r = c.put(f"/api/jobs/{job_id}/recognition",
              json={"dimensions": [{"id": first, "corrected_value": 12000}]})
    assert r.status_code == 200, r.text

    for _ in range(20):
        job = c.get(f"/api/jobs/{job_id}").json()
        if job["status"] in ("done", "failed"):
            break
        time.sleep(0.2)
    assert job["status"] == "done", job
    print("   수정 후:", job["status"], "블록", job["block_count"], "개")
    print("   미리보기 크기:", {k: v for k, v in c.get(f"/api/jobs/{job_id}/preview").json().items()
                          if k in ("width", "depth", "wall_height")})

    r = c.get(job["download_url"])
    assert r.status_code == 200 and len(r.content) > 0
    print("4. 다운로드:", len(r.content), "bytes")

    bad = c.post("/api/jobs", files={"plan": ("a.txt", io.BytesIO(b"x"), "text/plain")})
    assert bad.status_code == 400
    print("   잘못된 파일 거부:", bad.json()["detail"])
    print("모두 통과!")
