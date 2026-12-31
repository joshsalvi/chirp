"""
ourchirp.com also serves the Chirp website: about, guides, support and
privacy pages (frontend/public). Other servers, Unraid and Docker Hub
included, are built without them (Dockerfile, CHIRP_WEBSITE build arg)
and redirect those addresses to ourchirp.com. Same file in both forks.
"""
import os
import re

HOSTS_WEBSITE = os.environ.get("CHIRP_WEBSITE", "0") == "1"
WEBSITE_URL = "https://ourchirp.com"
WEBSITE_PAGES = {"about", "about.html", "apps", "apps.html", "setup.html", "guide.html", "troubleshooting.html", "support.html", "testflight.html",
                 "privacy.html", "docs.css", "site.js"}


def clean_path(path: str):
    """The address without doubled slashes (//about -> /about), or None if it's
    fine. Quoted, so a backslash can't turn it into another site's address."""
    if "//" not in path:
        return None
    from urllib.parse import quote
    return quote(re.sub(r"/{2,}", "/", path), safe="/~!$&'()*+,;=:@")


def website_page(path: str) -> bool:
    path = path.strip("/")
    return path in WEBSITE_PAGES or path.startswith("about-img/")
