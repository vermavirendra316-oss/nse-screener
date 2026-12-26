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
