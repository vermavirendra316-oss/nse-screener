import earnings


def test_update_keeps_old_dates_and_stops_when_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(earnings, "FILE", tmp_path / "e.json")
    quiet = dict(log=lambda *_: None, pause=0, max_age=0)
    earnings.update(["A", "B"], fetcher=lambda s: ["2026-10-15"] if s == "A" else [], **quiet)
    assert earnings.load() == {"A": ["2026-10-15"]}

    calls = []

    def refuse(s):
        calls.append(s)
        raise RuntimeError("rate limited")

    earnings.update(["A"] + [f"S{i}" for i in range(100)], fetcher=refuse, **quiet)
    assert len(calls) == 40
    assert earnings.load() == {"A": ["2026-10-15"]}
