"""Write the API contract (OpenAPI document) to docs/openapi.json.

Run after an intended API change and commit the file with the change:
    python scripts/export_openapi.py
tests/test_contract.py fails while the committed file and the code differ.
"""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
# Importing the app needs a secret; the contract does not depend on its value.
os.environ.setdefault("CARRENTAL_SECRET_KEY", "export-only-" + "x" * 32)

from app.main import app  # noqa: E402

TARGET = ROOT / "docs" / "openapi.json"


def main() -> None:
    TARGET.write_text(json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n",
                      encoding="utf-8")
    print(f"Wrote {TARGET.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
