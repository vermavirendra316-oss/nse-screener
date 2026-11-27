"""Daily job: refresh prices, then build site/index.html (run by GitHub Actions)."""
from pathlib import Path

import scanner
import webpage

scanner.update_prices()
Path("site").mkdir(exist_ok=True)
webpage.build_page("site/index.html")
