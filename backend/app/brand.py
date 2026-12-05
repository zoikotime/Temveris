"""The one place the backend takes its product identity from.

Every value has a Temveris default and can be overridden with an environment
variable of the same name, so a deployment can rebrand without a code change.
The web app's equivalent is frontend/src/brand.js.
"""
import os

BRAND_NAME = os.getenv("BRAND_NAME", "Temveris")
BRAND_TAGLINE = os.getenv("BRAND_TAGLINE", "The Trusted Record of Work")
BRAND_SUPPORT_EMAIL = os.getenv("BRAND_SUPPORT_EMAIL", "support@temveris.example")
#: Accent colour of the HTML emails.
BRAND_COLOR = os.getenv("BRAND_COLOR", "#009BD6")
#: Absolute URL of the email header logo. "" falls back to the text wordmark
#: for mail clients that block remote images.
EMAIL_LOGO_URL = os.getenv(
    "EMAIL_LOGO_URL",
    "https://app.temveris.example/email-assets/temveris_logo.png",
)
