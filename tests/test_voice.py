import httpx2


def test_voice_requires_auth_and_rejects_invalid_recordings(client, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test")
    url = "/api/genie/transcribe"
    assert client.post(url, content=b"clip").status_code == 401
    token = client.post(
        "/api/eval/token", json={"city": "Bengaluru", "diet": "veg"}
    ).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.post(url, headers=headers, content=b"clip").status_code == 415
    headers["Content-Type"] = "audio/webm"
    assert client.post(url, headers=headers, content=b"").status_code == 422
    assert (
        client.post(url, headers=headers, content=b"x" * 4_000_001).status_code == 413
    )


def test_transcription_never_places_order_or_accepts_silence(client, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test")
    token = client.post(
        "/api/eval/token", json={"city": "Bengaluru", "diet": "veg"}
    ).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    for message in ("add D0001", "preview"):
        result = client.post(
            "/api/genie/chat", headers=headers, json={"message": message}
        )
        assert result.json()["result"]

    async def whisper(self, url, *, headers, files, data):
        assert "language" not in data  # Detect Hindi/English rather than forcing English.
        silent = files["file"][1] == b"silence"
        return httpx2.Response(
            200,
            request=httpx2.Request("POST", url),
            json={
                "text": "Yes.",
                "segments": [{"no_speech_prob": 0.99 if silent else 0.01}],
            },
        )

    monkeypatch.setattr(httpx2.AsyncClient, "post", whisper)
    for clip, status in [(b"silence", 422), (b"speech", 200)]:
        response = client.post(
            "/api/genie/transcribe",
            headers={**headers, "Content-Type": "audio/webm;codecs=opus"},
            content=clip,
        )
        assert response.status_code == status
    assert response.json() == {"text": "Yes."}
    assert client.get("/api/orders", headers=headers).json() == []
