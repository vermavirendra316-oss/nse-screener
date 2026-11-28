"""Daily job (run by GitHub Actions): refresh prices, then build the site in site/."""
from pathlib import Path

import scanner
import webpage

scanner.update_prices()
Path("site").mkdir(exist_ok=True)
webpage.build_page("site/index.html")
webpage.write_pwa("site")
