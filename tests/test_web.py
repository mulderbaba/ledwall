from fastapi.testclient import TestClient

from ledwall.web import create_app


class StubPanel:
    def __init__(self, name):
        self.name = name
        self.calls = []

    def status(self):
        return {"name": self.name, "calls": list(self.calls)}

    def show_qr(self, seconds=None):
        self.calls.append(("qr", seconds))

    def hide_qr(self):
        self.calls.append(("hide",))

    def next_photo(self):
        self.calls.append(("next",))

    def pause(self):
        self.calls.append(("pause",))

    def resume(self):
        self.calls.append(("resume",))

    def show_alert(self, icon="info", seconds=None):
        self.calls.append(("alert", icon, seconds))

    def set_manual(self, mode):
        self.calls.append(("mode", mode))


def client():
    panels = {"living-room": StubPanel("living-room"), "office": StubPanel("office")}
    return TestClient(create_app(panels)), panels


def test_page_and_health():
    c, _ = client()
    assert "Show guest Wi-Fi QR" in c.get("/").text
    assert c.get("/healthz").json()["ok"] is True


def test_qr_goes_to_all_panels_or_one():
    c, panels = client()
    assert c.post("/api/qr").status_code == 200
    assert panels["office"].calls == [("qr", None)]
    c.post("/api/qr?seconds=30&panel=living-room")
    assert panels["living-room"].calls[-1] == ("qr", 30.0)
    assert panels["office"].calls == [("qr", None)]


def test_unknown_panel_and_bad_seconds():
    c, _ = client()
    assert c.post("/api/next?panel=kitchen").status_code == 404
    assert c.post("/api/qr?seconds=0").status_code == 422


def test_pause_resume_next():
    c, panels = client()
    for path in ("/api/pause", "/api/resume", "/api/next", "/api/qr/hide"):
        assert c.post(path + "?panel=office").status_code == 200
    assert panels["office"].calls == [("pause",), ("resume",), ("next",), ("hide",)]


def test_alert_and_modes():
    c, panels = client()
    assert c.post("/api/alert?icon=doorbell&panel=office").status_code == 200
    assert panels["office"].calls[-1] == ("alert", "doorbell", None)
    assert c.post("/api/alert?icon=fireworks").status_code == 422
    assert c.post("/api/mode/animations?panel=office").status_code == 200
    assert panels["office"].calls[-1] == ("mode", "animations")
    assert c.post("/api/mode/disco").status_code == 422
