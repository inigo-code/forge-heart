"""Who may do what on this PC. The window's own page may send things to Forge; no other page may."""
import pytest
from starlette.requests import Request

from forge_heart import server


def ask(method="POST", host="localhost:7870", client="127.0.0.1", **headers):
    h = {"host": host, **{k.replace("_", "-"): v for k, v in headers.items()}}
    return Request({"type": "http", "method": method, "path": "/queue/join", "query_string": b"", "client": (client, 1),
                    "headers": [(k.encode(), v.encode()) for k, v in h.items()]})


KEEP = f"{server.HERE}={server.KEY}"


def test_forges_page_in_the_window_can_send():
    assert server.own_page(ask(cookie=KEEP, origin="http://localhost:7870"))


@pytest.mark.parametrize("wrong", [
    dict(cookie=KEEP),
    dict(cookie=KEEP, origin="http://localhost:3000"),
    dict(cookie=KEEP, origin="https://example.com"),
    dict(cookie=KEEP, origin="null"),
    dict(cookie=f"{server.HERE}=guess", origin="http://localhost:7870"),
    dict(origin="http://localhost:7870"),
    dict(cookie=KEEP, origin="http://evil.test:7870", host="evil.test:7870"),
    dict(cookie=KEEP, origin="http://localhost:7870", client="192.168.1.9"),
])
def test_nobody_else_can(wrong):
    assert not server.own_page(ask(**wrong))


def test_the_cookie_alone_changes_nothing():
    assert server.device(ask(cookie=KEEP, origin="http://localhost:7870")) is None
    assert server.device(ask("GET", cookie=KEEP)) == server.ME
    assert server.device(ask(authorization=f"Bearer {server.KEY}")) == server.ME


def test_which_way_a_phone_came(monkeypatch):
    monkeypatch.setattr(server.store, "device_for", lambda t: {"id": "p1", "name": "Phone"})
    for ip, way in (("192.168.1.48", "home"), ("100.93.0.2", "away"), ("100.12.0.2", "home")):
        assert server.device(ask("GET", host="192.168.1.20:7870", client=ip, authorization="Bearer x"))["id"] == "p1"
        assert server.store.via["p1"] == way
