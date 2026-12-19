"""Generate ADMIN_PASSWORD_HASH for Vercel / .env configuration.

Usage:
  python scripts/make_admin_hash.py
"""

from __future__ import annotations

import getpass
import sys

from werkzeug.security import generate_password_hash


def main() -> None:
    password = getpass.getpass("Enter new admin password: ")
    if len(password) < 8:
        print("Error: password should be at least 8 characters.", file=sys.stderr)
        sys.exit(1)

    confirm = getpass.getpass("Confirm admin password: ")
    if password != confirm:
        print("Error: passwords do not match.", file=sys.stderr)
        sys.exit(1)

    hashed = generate_password_hash(password)
    print("\nAdd this to your .env or Vercel Environment Variables:")
    print(f"ADMIN_PASSWORD_HASH={hashed}")


if __name__ == "__main__":
    main()
