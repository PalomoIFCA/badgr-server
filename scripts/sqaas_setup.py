"""Create the SQAaaS issuer and its bronze/silver/gold badge classes.

Works directly on the database through Django (no HTTP, no token), so it can run
unattended right after bootstrap.py. Safe to run more than once: issuer and
badges are looked up by name and reused.

Run it from the project root. Environment:
  BOOTSTRAP_ADMIN_EMAIL   required, the admin created by bootstrap.py
  SQAAS_IMAGES_DIR        optional, folder with sqaas_bronze.png, sqaas_silver.png,
                          sqaas_gold.png (default: ./sqaas/images)
"""

import os
import sys

sys.path.insert(0, os.path.join(os.getcwd(), "apps"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "mainsite.settings_local")

import django

django.setup()

from badgeuser.models import BadgeUser
from django.core.files.base import ContentFile
from issuer.models import BadgeClass, Issuer
from mainsite.models import BadgrApp

ADMIN_EMAIL = os.environ["BOOTSTRAP_ADMIN_EMAIL"]
IMAGES_DIR = os.environ.get(
    "SQAAS_IMAGES_DIR", os.path.join(os.getcwd(), "sqaas", "images")
)

# ------------------------------------------------------------- CUSTOMIZABLE --
ISSUER = {
    "name": "SQAaaS platform",
    "url": "https://sqaaas.eosc-synergy.eu/",
    "email": "palomo@ifca.es",
    "description": "Software Quality Assurance as a Service (SQAaaS) platform.",
}
LEVELS = {"bronze": "Bronze", "silver": "Silver", "gold": "Gold"}
BADGE_NAME = "SQAaaS software compliant - {level}"
BADGE_DESCRIPTION = (
    "Awarded to software that has been assessed through the SQAaaS platform "
    "and has achieved the {level} level of its software quality assessment."
)
BADGE_CRITERIA_URL = "https://sqaaas.eosc-synergy.eu/"
BADGE_CRITERIA_TEXT = "Software assessed through the SQAaaS platform ({level} level)."
# -----------------------------------------------------------------------------


def ensure_issuer(admin):
    issuer = Issuer.objects.filter(name=ISSUER["name"]).first()
    if issuer:
        print(f"issuer {issuer.name}: already existed")
        return issuer
    issuer = Issuer(
        **ISSUER,
        category="n/a",
        linkedinId="",  # NOT NULL column without a usable default
        verified=True,  # what an administrator would tick in /staff
        created_by=admin,
        badgrapp=BadgrApp.objects.get_current(None),
    )
    issuer.save()
    print(f"issuer {issuer.name}: created")
    return issuer


def ensure_badge(issuer, admin, level, label):
    name = BADGE_NAME.format(level=label)
    badge = BadgeClass.objects.filter(issuer=issuer, name=name).first()
    if badge:
        print(f"badge {name}: already existed")
        return badge
    path = os.path.join(IMAGES_DIR, f"sqaas_{level}.png")
    if not os.path.isfile(path):
        sys.exit(f"Missing image: {path}")
    badge = BadgeClass(
        issuer=issuer,
        name=name,
        description=BADGE_DESCRIPTION.format(level=label),
        criteria_url=BADGE_CRITERIA_URL,
        criteria_text=BADGE_CRITERIA_TEXT.format(level=label),
        language="en",
        imageFrame=False,  # our own artwork, no automatic Badgr frame
        copy_permissions=BadgeClass.COPY_PERMISSIONS_ISSUER,
        created_by=admin,
    )
    with open(path, "rb") as fh:
        badge.image.save(os.path.basename(path), ContentFile(fh.read()), save=False)
    badge.save()
    print(f"badge {name}: created")
    return badge


def main():
    admin = BadgeUser.objects.get(email=ADMIN_EMAIL)
    issuer = ensure_issuer(admin)
    for level, label in LEVELS.items():
        ensure_badge(issuer, admin, level, label)


if __name__ == "__main__":
    main()
