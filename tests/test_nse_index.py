import sys
import types

import pandas as pd

import nse_index as n
import scanner
import webpage as w

HEAD = "Index Name,Index Date,Open Index Value,High Index Value,Low Index Value,Closing Index Value,Volume\n"


def day_file(day, names=("Nifty 50", "NIFTY MIDCAP 100", "Nifty India Defence")):
    return HEAD + "".join(f"{x},{day:%d-%m-%Y},-,110,90,100,-\n" for x in names)


def test_parse_fills_dashes():
    row = n.parse(day_file(pd.Timestamp("2026-01-05"))).iloc[0]
    assert (row.Key, row.Open, row.High, row.Volume) == ("nifty50", 100, 110, 0)


def test_load_matches_names_caches_and_skips_holidays(tmp_path, monkeypatch):
    monkeypatch.setattr(scanner, "DATA_DIR", tmp_path)
    dates = [f"{d:%Y-%m-%d}" for d in pd.bdate_range("2026-01-01", periods=30)]
    holiday, asked = pd.Timestamp("2025-12-25"), []

    def get(day):
        asked.append(day)
        return pd.DataFrame(columns=["Key", *n.COLS]) if day == holiday else n.parse(day_file(day))

    names = ["Nifty 50", "Nifty Midcap 100", "Nifty Defence", "Nifty Media"]
    out = n.load(dates, names, log=lambda *a: None, get=get, today=pd.Timestamp("2026-03-01"))
    assert set(out) == {"Nifty 50", "Nifty Midcap 100", "Nifty Defence"}
    assert out["Nifty 50"].index[0] < pd.Timestamp(dates[0])
    asked.clear()
    assert set(n.load(dates, names, log=lambda *a: None, get=get, today=pd.Timestamp("2026-03-01"))) == set(out)
    assert asked == []


def test_load_gives_nothing_when_nse_refuses(tmp_path, monkeypatch):
    monkeypatch.setattr(scanner, "DATA_DIR", tmp_path)
    asked = []
    out = n.load(["2026-01-05"], ["Nifty 50"], log=lambda *a: None, get=lambda d: asked.append(d))
    assert out == {} and len(asked) == n.BATCH


def test_index_rows_prefer_nse_and_mark_estimates(monkeypatch):
    monkeypatch.setitem(sys.modules, "yfinance", types.ModuleType("yfinance"))
    days = pd.bdate_range("2025-01-01", periods=300)
    candles = pd.DataFrame(dict(Open=100.0, High=110.0, Low=90.0, Close=100.0, Volume=5.0), index=days)
    stocks = {s + ".NS": candles.rename_axis("Date").reset_index() for s in "ABC"}
    monkeypatch.setattr(w, "INDEX_TICKERS", {"Nifty Media": ("X", []), "Nifty PSE": ("Y", [])})
    rows = w.get_index_rows([f"{d:%Y-%m-%d}" for d in days[-100:]], lambda *a: None,
                            {"Nifty PSE": ["A", "B", "C"]}, stocks, {"Nifty Media": candles})
    assert [(x["s"], x["c"], x["est"]) for x in rows] == [("Nifty Media", 100, 0), ("Nifty PSE", 100, 1)]


def test_short_official_history_is_joined_to_a_scaled_estimate(monkeypatch):
    monkeypatch.setitem(sys.modules, "yfinance", types.ModuleType("yfinance"))
    days = pd.bdate_range("2025-01-01", periods=300)
    stock = pd.DataFrame(dict(Open=50.0, High=55.0, Low=45.0, Close=50.0, Volume=5.0), index=days)
    stocks = {s + ".NS": stock.rename_axis("Date").reset_index() for s in "ABC"}
    official = pd.DataFrame(dict(Open=2000.0, High=2200.0, Low=1800.0, Close=2000.0, Volume=7.0), index=days[-40:])
    monkeypatch.setattr(w, "INDEX_TICKERS", {"Nifty Chemicals": ("X", [])})
    row = w.get_index_rows([f"{d:%Y-%m-%d}" for d in days[-100:]], lambda *a: None,
                           {"Nifty Chemicals": ["A", "B", "C"]}, stocks, {"Nifty Chemicals": official})[0]
    assert row["est"] == 2 and row["c"] == 2000
    assert row["d"][0][:4] == [2000, 2200, 1800, 2000] and row["d"][-1][4] == 7
