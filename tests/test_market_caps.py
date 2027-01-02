import json
import logging
import sys
import types

import scanner


def test_failed_request_keeps_the_old_market_cap(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(scanner, "DATA_DIR", tmp_path)
    monkeypatch.setattr(scanner, "MCAP_FILE", tmp_path / "mc.json")
    (tmp_path / "mc.json").write_text(json.dumps({"OLD": {"mc": 5e9, "d": "2020-01-01"}}))

    class Ticker:
        def __init__(self, t):
            self.t = t

        @property
        def fast_info(self):
            if self.t != "GOOD.NS":
                logging.getLogger("yfinance").error("HTTP Error 401")
                raise KeyError("market_cap")
            return {"market_cap": 7e9}

    fake = types.ModuleType("yfinance")
    fake.Ticker = Ticker
    monkeypatch.setitem(sys.modules, "yfinance", fake)
    lines, before = [], logging.getLogger("yfinance").level

    out = scanner.get_market_caps(["OLD", "GOOD", "NEW"], log=lines.append)

    assert out == {"OLD": 5e9, "GOOD": 7e9, "NEW": None}
    saved = json.loads((tmp_path / "mc.json").read_text())
    assert saved["OLD"]["d"] == "2020-01-01"  # still due for another try
    assert lines == ["Market cap: 2 stocks not received from Yahoo, 1 kept their earlier value, 1 have none"]
    assert "401" not in capsys.readouterr().err
    assert logging.getLogger("yfinance").level == before
