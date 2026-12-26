"""Saving one file from many threads at once must neither fail nor leave a broken file."""
import json
from concurrent.futures import ThreadPoolExecutor

from forge_heart.store import Store, write_json


def test_many_threads_save_one_file(tmp_path):
    path = tmp_path / "cards.json"
    with ThreadPoolExecutor(16) as pool:
        list(pool.map(lambda n: write_json(path, {"n": n, "pad": "x" * 50000}), range(300)))
    assert set(json.loads(path.read_text("utf-8"))) == {"n", "pad"}
    assert [p.name for p in tmp_path.iterdir()] == ["cards.json"]


def test_a_code_works_once_and_the_next_is_ready(tmp_path):
    store = Store(tmp_path)
    code = store.pairing_code()
    assert store.pair(code, "One") and not store.pair(code, "Two")
    assert len(store.pairing_code()) == 8 and store.pair(store.pairing_code(), "Two")
    for _ in range(store.MAX_TRIES):
        store.pair("00000000", "x")
    assert len(store.devices) == 2 and len(store.pairing_code()) == 8
