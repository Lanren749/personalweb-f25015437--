def test_health_does_not_leak_absolute_path(client):
    """公开探活接口不应暴露本机绝对路径。"""
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["kb_dir"] == "data/kb"
    assert not body["kb_dir"].startswith("/")
