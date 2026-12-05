import numpy as np
import webpage as w


def bars(rows):
    o, h, l, c = (np.array(x, dtype=float) for x in zip(*rows))
    return o, h, l, c


FLAT = (100, 101, 99, 100)
HAMMER = (100, 101.2, 95, 101)
STAR = (100, 105, 98.9, 99)
PLAIN = (100, 102.5, 99.5, 102)


def cp(rows, **kw):
    o, h, l, c = bars(rows)
    n = np.full(len(rows), np.nan)
    return w.candle_pattern(o, h, l, c, n, n, n, **kw)


def test_hammer():
    p = cp([FLAT] * 4 + [HAMMER])
    assert p["t"] == "bull" and p["age"] == 0


def test_shooting_star():
    assert cp([FLAT] * 4 + [STAR])["t"] == "bear"


def test_plain_candle_none():
    assert cp([FLAT] * 4 + [PLAIN]) is None


def test_hammer_age_and_back():
    rows = [FLAT] * 3 + [HAMMER, PLAIN]
    assert cp(rows)["age"] == 1
    assert cp(rows, back=1) is None


def test_sma_touch():
    o, h, l, c = bars([FLAT] * 4 + [HAMMER])
    n = np.full(5, np.nan)
    s20 = np.full(5, 96.0)
    assert w.candle_pattern(o, h, l, c, n, s20, n)["ns"] == "20"


def _tl_data(n=120):
    i = np.arange(n)
    line = 200 - 0.5 * i
    high = line - 6
    for p in (10, 40, 70, 100):
        high[p] = line[p]
    return line, high, high - 2, high - 1, np.full(n, 1000.0)


def test_short_data_none():
    a = np.ones(30)
    assert w.trendline_setup(a, a, a, a) is None


def test_flat_none():
    a = np.full(100, 100.0)
    assert w.trendline_setup(a, a, a, np.full(100, 1000.0)) is None


def test_approaching():
    _, h, l, c, v = _tl_data()
    t = w.trendline_setup(h, l, c, v)
    assert t and t["st"] == "pre" and t["t"] >= 4 and 0 < t["dist"] < 10


def test_breakout():
    line, h, l, c, v = _tl_data()
    c[-1] = line[-1] * 1.03
    h[-1] = c[-1] + 1
    v[-1] = 3000
    t = w.trendline_setup(h, l, c, v)
    assert t and t["st"] == "brk" and t["bd"] == 0 and t["bv"] == 3.0
