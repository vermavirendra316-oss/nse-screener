import json

import pandas as pd
import webpage as w


def frame(dates):
    return pd.DataFrame(dict(Date=dates, Open=10.0, High=11.0, Low=9.0, Close=10.0, Volume=100.0))


def test_new_listing_and_missing_day_share_the_calendar():
    days = pd.bdate_range("2026-01-01", periods=30)
    full, new, gap = frame(days), frame(days[-5:]), frame(days.delete(20))
    cal = w.trading_calendar([full, frame(days), new, gap])
    assert list(cal) == list(days)
    assert len(w.align_to_calendar(new, cal)) == 5
    out = w.align_to_calendar(gap, cal)
    assert len(out) == 30 and out.loc[days[20], "Volume"] == 0


def test_market_light_takes_the_worst_state():
    stock = dict(c=10, m=[[1], [5], [5]])
    index = dict(s="Nifty 50", c=10, m=[[1], [5], [20]])
    assert w.market_light([stock], [])["light"] == "G"
    assert w.market_light([stock], [index])["light"] == "R"


def test_page_keeps_a_short_tail_and_files_keep_the_rest(tmp_path):
    d = [[1.0, 2.0, 1.0, 1.5, 10]] * 300
    d[280] = [1.0, 9.0, 1.0, 1.5, 10]  # 52-week high, 19 days before the end
    row = dict(s="M&M", h0=[1.5] * 10, d=d, c=1.5)
    light = w.split_history([row], tmp_path, "v1")[0]
    assert len(light["d"]) == w.TAIL and light["lite"] == 1
    assert light["nh"] == 19 and light["nl"] == 0
    assert light["m"] == [[1.5]] * 5
    saved = json.loads((tmp_path / "s" / "M&M.json").read_text())
    assert saved == dict(v="v1", h0=row["h0"], d=d)
    assert json.loads((tmp_path / "full.json").read_text())["rows"]["M&M"]["d"] == d
