"""Prepare an empty badgr-server database with the minimum rows it needs.

Safe to run more than once: every step looks for its row before creating it.
Run it from the project root (the folder that contains manage.py).

Environment:
  BOOTSTRAP_ADMIN_EMAIL      required
  BOOTSTRAP_ADMIN_PASSWORD   required
  BOOTSTRAP_UI_ORIGIN        optional, default http://localhost:4200
"""

import os
import sys
from urllib.parse import urlparse

# --- 1. Make Django usable outside manage.py -------------------------------
sys.path.insert(0, os.path.join(os.getcwd(), "apps"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "mainsite.settings_local")

import django

django.setup()

# --- 2. Models can only be imported after django.setup() -------------------
from badgeuser.models import BadgeUser, CachedEmailAddress, TermsVersion
from mainsite.models import ApplicationInfo, BadgrApp
from oauth2_provider.models import get_application_model

# --- 3. Settings come from the environment, never from the code -----------
ADMIN_EMAIL = os.environ["BOOTSTRAP_ADMIN_EMAIL"]
ADMIN_PASSWORD = os.environ["BOOTSTRAP_ADMIN_PASSWORD"]
UI_ORIGIN = os.environ.get("BOOTSTRAP_UI_ORIGIN", "http://localhost:4200")


def ensure_superuser():
    """Create the admin user if it does not exist yet."""
    if BadgeUser.objects.filter(email=ADMIN_EMAIL).exists():
        print(f"superuser {ADMIN_EMAIL}: already existed")
        return
    BadgeUser.objects.create_superuser(
        username=ADMIN_EMAIL, email=ADMIN_EMAIL, password=ADMIN_PASSWORD
    )
    print(f"superuser {ADMIN_EMAIL}: created")


def ensure_verified_email():
    """Make sure the admin has a verified, primary email row."""
    user = BadgeUser.objects.get(email=ADMIN_EMAIL)
    obj, created = CachedEmailAddress.objects.get_or_create(
        user=user,
        email=ADMIN_EMAIL,
        defaults={"verified": True, "primary": True},
    )
    if not (obj.verified and obj.primary):
        obj.verified = True
        obj.primary = True
        obj.save()
    print(f"email {ADMIN_EMAIL}: {'created' if created else 'already existed'}")


def ensure_terms_version():
    obj, created = TermsVersion.objects.get_or_create(
        version=1,
        defaults={"is_active": True, "short_description": "Initial terms"},
    )
    print(f"terms version 1: {'created' if created else 'already existed'}")


def ensure_badgr_app():
    """BadgrApp = the web UI badgr-server redirects to. Placeholders for now."""
    ui = UI_ORIGIN.rstrip("/")
    obj, created = BadgrApp.objects.get_or_create(
        cors=urlparse(ui).netloc,
        defaults={
            "name": "Default UI",
            "is_active": True,
            "is_default": True,
            "signup_redirect": f"{ui}/signup/",
            "email_confirmation_redirect": f"{ui}/auth/login/",
            "forgot_password_redirect": f"{ui}/change-password/",
            "ui_login_redirect": f"{ui}/auth/login/",
            "ui_signup_success_redirect": f"{ui}/signup/success/",
            "ui_signup_failure_redirect": f"{ui}/signup/failure/",
            "ui_connect_success_redirect": f"{ui}/profile/",
            "oauth_authorization_redirect": f"{ui}/",
            "public_pages_redirect": f"{ui}/public/",
        },
    )
    print(f"badgr app {obj.cors}: {'created' if created else 'already existed'}")


def ensure_oauth_application():
    """The OAuth client used to request tokens, plus its ApplicationInfo."""
    Application = get_application_model()
    app, created = Application.objects.get_or_create(
        client_id="public",
        defaults={
            "name": "Local client",
            "client_type": Application.CLIENT_PUBLIC,
            "authorization_grant_type": Application.GRANT_PASSWORD,
            "redirect_uris": "",
            "skip_authorization": False,
        },
    )
    print(f"oauth application public: {'created' if created else 'already existed'}")

    info, created = ApplicationInfo.objects.get_or_create(
        application=app,
        defaults={
            "name": "Local client",
            "allowed_scopes": "rw:profile rw:issuer rw:backpack",
        },
    )
    print(f"application info: {'created' if created else 'already existed'}")


def main():
    ensure_superuser()
    ensure_verified_email()
    ensure_terms_version()
    ensure_badgr_app()
    ensure_oauth_application()


if __name__ == "__main__":
    main()