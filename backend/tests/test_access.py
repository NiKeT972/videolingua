from fastapi.testclient import TestClient

from videolingua.api import create_app
from videolingua.config import Settings


def test_access_code_required(tmp_path, sample_video, fake_providers):
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path,
        groq_api_key="k",
        access_code="letmein",
        cors_origin_regex=r"https://videolingua.*\.vercel\.app",
    )
    client = TestClient(create_app(settings, fake_providers))
    assert client.get("/api/health").json()["access_code_required"] is True

    def upload(code=None):
        headers = {"X-Access-Code": code} if code else {}
        return client.post(
            "/api/jobs",
            data={"target_language": "fr"},
            headers=headers,
            files={"video": ("a.mp4", sample_video.read_bytes(), "video/mp4")},
        )

    assert upload().status_code == 401
    assert upload("wrong").status_code == 401
    assert upload("letmein").status_code == 201

    pre = client.options(
        "/api/jobs",
        headers={
            "Origin": "https://videolingua-abc.vercel.app",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "x-access-code",
        },
    )
    assert pre.headers.get("access-control-allow-origin") == "https://videolingua-abc.vercel.app"
    evil = client.options(
        "/api/jobs", headers={"Origin": "https://evil.example.com", "Access-Control-Request-Method": "POST"}
    )
    assert "access-control-allow-origin" not in evil.headers
