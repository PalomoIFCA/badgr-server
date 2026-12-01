#!/usr/bin/env python3
"""Award a SQAaaS medal through the Badgr API and download the signed credential.

Steps: request a fresh OAuth token -> find the badge by level -> award it to an
email address -> fetch the signed Open Badges 3.0 credential and save it as JSON.

Only the Python standard library is used, so it runs on the host with no install.

Usage:
  export BADGR_USER='admin@example.org'
  export BADGR_PASSWORD='...'            # if unset, it is asked without echo
  python3 award_medal.py --level bronze --email person@example.org \
      --narrative "Software assessed through the SQAaaS platform (Bronze level)."

Environment: BADGR_URL (default http://localhost:8080), BADGR_USER, BADGR_PASSWORD.
The token is never printed or written to disk.
"""

import argparse
import getpass
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE_URL = os.environ.get("BADGR_URL", "http://localhost:8080").rstrip("/")
SCOPE = "rw:issuer rw:profile rw:backpack"


def call(method, path, *, token=None, form=None, payload=None, accept="application/json"):
    """Send one HTTP request and return the decoded JSON body."""
    headers = {"Accept": accept}
    data = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if form is not None:
        data = urllib.parse.urlencode(form).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    elif payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(BASE_URL + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.loads(response.read().decode())
    except urllib.error.HTTPError as err:
        body = err.read().decode(errors="replace")[:500]
        sys.exit(f"{method} {path} failed with HTTP {err.code}: {body}")
    except urllib.error.URLError as err:
        sys.exit(f"Cannot reach {BASE_URL}: {err.reason}")


def get_token(user, password):
    reply = call("POST", "/o/token", form={
        "grant_type": "password",
        "client_id": "public",
        "username": user,
        "password": password,
        "scope": SCOPE,
    })
    if "access_token" not in reply:
        sys.exit(f"No access_token in the reply: {reply}")
    print(f"Token obtained (valid {reply.get('expires_in', '?')} seconds).")
    return reply["access_token"]


def find_badge(token, level):
    reply = call("GET", "/v2/badgeclasses", token=token)
    suffix = f" - {level.capitalize()}"
    matches = [b for b in reply.get("result", []) if b.get("name", "").endswith(suffix)]
    if not matches:
        names = [b.get("name") for b in reply.get("result", [])]
        sys.exit(f"No badge ending in '{suffix}'. Available: {names}")
    if len(matches) > 1:
        sys.exit(f"Several badges end in '{suffix}': {[b['name'] for b in matches]}")
    return matches[0]


def award(token, badge, email, narrative):
    payload = {
        "recipient": {"identity": email, "type": "email", "hashed": False},
        "notify": False,
    }
    if narrative:
        payload["narrative"] = narrative
    reply = call("POST", f"/v2/badgeclasses/{badge['entityId']}/assertions",
                 token=token, payload=payload)
    result = reply.get("result") or []
    if not result:
        sys.exit(f"The award was not created: {reply.get('status')}")
    return result[0]["entityId"]


def fetch_credential(assertion_id):
    return call("GET", f"/public/assertions/{assertion_id}?v=3_0")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--level", required=True, choices=["bronze", "silver", "gold"])
    parser.add_argument("--email", required=True, help="recipient email address")
    parser.add_argument("--narrative", default="", help="text stored in criteria.narrative")
    parser.add_argument("--out", help="output file (default: credential_<id>.json)")
    args = parser.parse_args()

    user = os.environ.get("BADGR_USER") or sys.exit("Set BADGR_USER (the admin email).")
    password = os.environ.get("BADGR_PASSWORD") or getpass.getpass("Badgr password: ")
    
    token = get_token(user, password)
    badge = find_badge(token, args.level)
    print('Obtained badge:')
    print(f"Badge: {badge['name']} ({badge['entityId']})")
    assertion_id = award(token, badge, args.email, args.narrative)
    print(f"Awarded. Assertion id: {assertion_id}")

    credential = fetch_credential(assertion_id)
    out = args.out or f"credential_{assertion_id}.json"
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(credential, handle, indent=2, ensure_ascii=False)

    proof = credential.get("proof") or []
    suites = [p.get("cryptosuite") for p in proof] if isinstance(proof, list) else [proof.get("cryptosuite")]
    print(f"Credential saved to {out}")
    print(f"  signed with : {', '.join(map(str, suites)) if suites else 'NOT SIGNED'}")
    print(f"  narrative   : {credential['credentialSubject']['achievement']['criteria'].get('narrative') or '(empty)'}")


if __name__ == "__main__":
    main()
