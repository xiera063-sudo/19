from __future__ import annotations

import os

from app import create_app
from app.extensions import db
from app.seed import seed_all

app = create_app()

if __name__ == "__main__":
    # Convenience for local SQLite development only
    if not app.config["IS_PRODUCTION"]:
        with app.app_context():
            db.create_all()
            seed_all()

    port = int(os.environ.get("PORT", "5000"))
    app.run(host="127.0.0.1", port=port, debug=not app.config["IS_PRODUCTION"])
