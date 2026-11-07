"""Smoke test a running Library Space Finder site.

    python scripts/smoke_test.py https://<app>.herokuapp.com

Checks the pages a visitor reaches before signing in, plus the redirect to
Google that starts a login. Only the standard library is used, so this runs
without installing the project: CI points it at a local gunicorn, and after a
deploy it is pointed at the live site.
"""

import argparse
import re
import sys
import time
import urllib.error
import urllib.request
from http.cookiejar import CookieJar
from urllib.parse import parse_qs, urlencode, urlsplit


class CheckFailed(Exception):
    pass


def expect(condition, message):
    if not condition:
        raise CheckFailed(message)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Hand redirects back to the caller instead of following them."""

    def redirect_request(self, *args, **kwargs):
        return None


class Site:
    def __init__(self, base_url):
        self.base_url = base_url.rstrip("/")
        # One cookie jar for the whole run, so the CSRF cookie from the home
        # page is sent back with the login form.
        self.opener = urllib.request.build_opener(
            NoRedirect, urllib.request.HTTPCookieProcessor(CookieJar())
        )

    def request(self, path, form=None):
        """Return (status, headers, body). Sends a POST when form is given."""
        request = urllib.request.Request(
            self.base_url + path,
            data=urlencode(form).encode() if form else None,
            # Django checks the Referer of HTTPS form posts against the host
            headers={"Referer": self.base_url + "/"},
        )
        try:
            response = self.opener.open(request, timeout=30)
        except urllib.error.HTTPError as error:
            # Redirects and error pages are still answers worth inspecting
            response = error
        with response:
            body = response.read().decode("utf-8", "replace")
            return response.status, response.headers, body


def check_home(site):
    status, _, body = site.request("/")
    expect(status == 200, f"returned HTTP {status}")
    expect("Log in with Google" in body, "no Google login button")


def check_profile_requires_login(site):
    status, headers, _ = site.request("/accounts/profile/")
    location = headers.get("Location", "")
    expect(
        status == 302 and urlsplit(location).path == "/accounts/login/",
        f"returned HTTP {status} to {location or 'nowhere'}",
    )


def check_login_page(site):
    status, _, body = site.request("/accounts/login/")
    expect(status == 200, f"returned HTTP {status}")
    expect("/accounts/google/login/" in body, "no link to Google login")


def check_google_login(site):
    _, _, home = site.request("/")
    token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', home)
    expect(token, "no CSRF token on the home page")

    status, headers, _ = site.request(
        "/accounts/google/login/", form={"csrfmiddlewaretoken": token.group(1)}
    )
    location = headers.get("Location", "")
    expect(
        status == 302 and urlsplit(location).netloc == "accounts.google.com",
        f"returned HTTP {status} to {location or 'nowhere'}",
    )

    params = parse_qs(urlsplit(location).query)
    expect(params.get("client_id"), "GOOGLE_CLIENT_ID is not configured")
    # Google only accepts the callback URL registered for the app, so it has
    # to come out on the same scheme and host the site is served from.
    callback = site.base_url + "/accounts/google/login/callback/"
    expect(
        params.get("redirect_uri") == [callback],
        f"callback URL is {params.get('redirect_uri')}, expected {callback}",
    )


def check_admin_login(site):
    status, _, _ = site.request("/admin/login/")
    expect(status == 200, f"returned HTTP {status}")


def check_static_files(site):
    status, _, _ = site.request("/static/admin/css/base.css")
    expect(status == 200, f"returned HTTP {status}")


def check_debug_off(site):
    status, _, body = site.request("/smoke-test-missing-page/")
    expect(status == 404, f"returned HTTP {status}")
    expect("Using the URLconf" not in body, "DEBUG is on: 404 page shows the URL list")


def check_spaces(site):
    status, _, body = site.request("/spaces/")
    expect(status == 200, f"returned HTTP {status}")
    expect("Shannon Library" in body, "seeded libraries are not listed")
    expect("Manage Spaces" not in body, "anonymous visitor sees Manage Spaces")


CHECKS = [
    ("home page offers Google login", check_home),
    ("profile page requires login", check_profile_requires_login),
    ("login page offers Google", check_login_page),
    ("Google login redirects to Google", check_google_login),
    ("admin login page loads", check_admin_login),
    ("static files are served", check_static_files),
    ("debug pages are off", check_debug_off),
    ("library spaces are listed", check_spaces),
]


def wait_until_up(site, timeout):
    """Wait for the site to answer; a freshly started server needs a moment."""
    deadline = time.monotonic() + timeout
    while True:
        try:
            status, _, _ = site.request("/")
            if status < 500:
                return
            problem = f"HTTP {status}"
        except OSError as error:
            problem = str(error)
        if time.monotonic() >= deadline:
            sys.exit(f"{site.base_url} did not come up in {timeout}s: {problem}")
        time.sleep(3)


def main():
    parser = argparse.ArgumentParser(
        description="Smoke test a running Library Space Finder site."
    )
    parser.add_argument("base_url", help="for example http://127.0.0.1:8000")
    parser.add_argument(
        "--wait",
        type=int,
        default=120,
        help="seconds to wait for the site to come up (default: 120)",
    )
    args = parser.parse_args()

    site = Site(args.base_url)
    wait_until_up(site, args.wait)

    failed = 0
    for name, check in CHECKS:
        try:
            check(site)
        except (CheckFailed, OSError) as problem:
            failed += 1
            print(f"FAIL  {name}: {problem}")
        else:
            print(f"ok    {name}")

    if failed:
        sys.exit(f"{failed} of {len(CHECKS)} checks failed for {site.base_url}")
    print(f"All {len(CHECKS)} checks passed for {site.base_url}")


if __name__ == "__main__":
    main()
