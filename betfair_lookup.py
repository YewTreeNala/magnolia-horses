"""
Betfair market lookup for Magnolia Horses.

Betfair's API only accepts connections from UK/Ireland IPs, and this
app runs on Railway (US East), so it cannot call Betfair directly —
attempts fail with BETTING_RESTRICTED_LOCATION.

Instead, this module calls a small proxy service (betfair_proxy.py)
running on the UK VPS in Portsmouth, which already has working Betfair
credentials and certs. The proxy does the lookup and returns the
market URL and current best back price.

Required Railway env vars:
    BETFAIR_PROXY_URL     e.g. http://<vps-host-or-ip>:5001
    BETFAIR_PROXY_SECRET  must match [betfair_proxy] shared_secret
                          in the VPS's config.ini

If either is unset, lookups return None and the UI simply omits the
button — no errors surfaced to the user.
"""

import os
import logging
import requests

log = logging.getLogger('betfair_lookup')

# requests' timeout=N applies separately to the connect phase AND the read
# phase - a single number N does not cap the call at N seconds overall, it
# can take up to ~2N (seen in practice: a call logged at 19.5s against the
# old TIMEOUT_SECONDS=8). Since Flask/gunicorn ties up one worker thread
# for the entire duration of each call, that doubling directly starves
# unrelated requests (e.g. saving a tag) of a free thread. Using an
# explicit (connect, read) tuple caps every call's worst case tightly.
TIMEOUT_SECONDS = (3, 4)  # (connect, read) - worst case ~7s, not ~16s


def _proxy_config():
    url = (os.environ.get('BETFAIR_PROXY_URL') or '').strip().rstrip('/')
    secret = (os.environ.get('BETFAIR_PROXY_SECRET') or '').strip()
    if not url or not secret:
        return None, None
    return url, secret


def get_betfair_market_info(course, time_str, horse_name, race_date, user=None):
    from utils import strip_country
    course = strip_country(course)  # strip (AW)/(IRE) etc before Betfair lookup
    """
    Look up the Betfair Exchange WIN market for a race via the UK proxy.

    Returns a dict with at least {'url': ...}, plus 'best_back_price'
    and 'best_back_size' when the runner could be matched confidently.
    Returns None if the proxy isn't configured, is unreachable, or
    found no market — callers should treat None as "no button".

    The `user` argument is accepted for forward compatibility with
    per-user credentials (see models.py) but is not yet used — the
    proxy currently always uses the VPS's shared Betfair account.
    """
    proxy_url, secret = _proxy_config()
    if not proxy_url:
        log.info("[BetfairLookup] BETFAIR_PROXY_URL/SECRET not configured - skipping")
        return None

    try:
        resp = requests.get(
            f"{proxy_url}/betfair/market-url",
            params={
                'course': course,
                'time': time_str,
                'horse': horse_name,
                'date': race_date.strftime('%Y-%m-%d'),
            },
            headers={'X-Proxy-Secret': secret},
            timeout=TIMEOUT_SECONDS,
        )
    except requests.RequestException as e:
        log.error(f"[BetfairLookup] Proxy unreachable for {course} {time_str}: {e}")
        return None

    if resp.status_code == 403:
        log.error("[BetfairLookup] Proxy rejected our secret - check that "
                  "BETFAIR_PROXY_SECRET matches the VPS's shared_secret")
        return None
    if resp.status_code != 200:
        log.error(f"[BetfairLookup] Proxy returned HTTP {resp.status_code}")
        return None

    try:
        data = resp.json()
    except ValueError:
        log.error("[BetfairLookup] Proxy returned non-JSON response")
        return None

    if not data.get('url'):
        return None
    return data


def get_betfair_market_url(course, time_str, horse_name, race_date, user=None):
    """Backwards-compatible wrapper returning just the URL string."""
    info = get_betfair_market_info(course, time_str, horse_name, race_date, user)
    return info.get('url') if info else None


def proxy_health():
    """Check whether the proxy is reachable and its Betfair login works.
    Used by /api/betfair-diagnose. Returns a dict describing the state."""
    proxy_url, secret = _proxy_config()
    if not proxy_url:
        return {'configured': False,
                'error': 'BETFAIR_PROXY_URL and/or BETFAIR_PROXY_SECRET not set'}
    try:
        resp = requests.get(f"{proxy_url}/betfair/health", timeout=TIMEOUT_SECONDS)
        return {'configured': True, 'reachable': True,
                'status_code': resp.status_code, 'body': resp.json()}
    except requests.RequestException as e:
        return {'configured': True, 'reachable': False, 'error': str(e)}
    except ValueError:
        return {'configured': True, 'reachable': True,
                'error': 'proxy returned non-JSON from /betfair/health'}


def get_race_prices(course, time_str, race_date):
    """Best back price for every runner in a race, via the UK proxy.
    One call covers the whole field. Returns None if unavailable."""
    proxy_url, secret = _proxy_config()
    if not proxy_url:
        return None
    try:
        resp = requests.get(
            f"{proxy_url}/betfair/market-prices",
            params={'course': course, 'time': time_str,
                    'date': race_date.strftime('%Y-%m-%d')},
            headers={'X-Proxy-Secret': secret},
            timeout=TIMEOUT_SECONDS,
        )
    except requests.RequestException as e:
        log.error(f"[BetfairLookup] Proxy unreachable for race prices: {e}")
        return None
    if resp.status_code != 200:
        log.error(f"[BetfairLookup] Race prices HTTP {resp.status_code}")
        return None
    try:
        return resp.json()
    except ValueError:
        return None
