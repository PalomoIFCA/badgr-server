#!/usr/bin/env python3
"""Create the ".env" file from ".env.example", generating every secret.

Run it once from the project root, before the first "docker compose up":

    python3 scripts/make_env.py --admin-email admin@example.org

It never overwrites an existing ".env" (that would replace keys that already
protect data in the database). The file is created with mode 600. Secrets are
written only to the file and are never printed.
"""

import argparse
import base64
import os
import secrets
import stat
import sys

TEMPLATE = ".env.example"
TARGET = ".env"


def key40():
    """40 characters, the format used by the project for SECRET_KEY."""
    return base64.b64encode(os.urandom(30)).decode()


def fernet():
    """44 url-safe base64 characters, i.e. a valid Fernet key."""
    return base64.urlsafe_b64encode(os.urandom(32)).decode()


def password():
    return secrets.token_urlsafe(24)


GENERATED = {
    "BOOTSTRAP_ADMIN_PASSWORD": password,
    "MYSQL_ROOT_PASSWORD": password,
    "BADGR_DB_PASSWORD": password,
    "BADGR_SECRET_KEY": key40,
    "BADGR_UNSUBSCRIBE_KEY": key40,
    "BADGR_AUTHCODE_SECRET_KEY": fernet,
    "BADGR_FIELD_ENCRYPTION_KEY": fernet,
}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--admin-email", required=True,
                        help="login of the administrator created at first start")
    args = parser.parse_args()

    if os.path.exists(TARGET):
        sys.exit(f"{TARGET} already exists: not touching it. Delete it yourself if you "
                 "really want new keys (only safe on an empty database).")
    if not os.path.exists(TEMPLATE):
        sys.exit(f"{TEMPLATE} not found: run this script from the project root.")

    lines = []
    with open(TEMPLATE, encoding="utf-8") as handle:
        for line in handle:
            name, sep, _ = line.partition("=")
            if sep and name in GENERATED:
                line = f"{name}={GENERATED[name]()}\n"
            elif sep and name == "BOOTSTRAP_ADMIN_EMAIL":
                line = f"{name}={args.admin_email}\n"
            lines.append(line)

    # Create with 600 from the start so the secrets are never world-readable.
    fd = os.open(TARGET, os.O_WRONLY | os.O_CREAT | os.O_EXCL, stat.S_IRUSR | stat.S_IWUSR)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.writelines(lines)

    print(f"{TARGET} created (mode 600) with generated secrets.")
    print("Back it up together with the database: without these keys the issuer")
    print("signing keys stored in the database cannot be decrypted.")
    print(f"The administrator password is in {TARGET} (BOOTSTRAP_ADMIN_PASSWORD).")


if __name__ == "__main__":
    main()
