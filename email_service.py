from utils import UK_COURSES, is_uk_course
import os
import requests
from datetime import datetime

BREVO_API_KEY = os.getenv('BREVO_API_KEY')
FROM_EMAIL       = os.getenv('FROM_EMAIL', 'alerts@magnoliahorses.com')
SITE_URL         = os.getenv('SITE_URL', 'https://magnoliahorses.com')





def send_email(to_email, to_name, subject, html_body, user_id=None):
    from datetime import datetime as _dt
    status = 'sent'

    if not BREVO_API_KEY:
        print(f'[Email] No Brevo API key - would have sent to {to_email}: {subject}')
        status = 'no_api_key'
    else:
        payload = {
            'sender':   {'email': FROM_EMAIL, 'name': 'Magnolia Horses'},
            'to':       [{'email': to_email, 'name': to_name}],
            'subject':  subject,
            'htmlContent': html_body
        }
        response = requests.post(
            'https://api.brevo.com/v3/smtp/email',
            json=payload,
            headers={
                'api-key': BREVO_API_KEY,
                'Content-Type': 'application/json'
            }
        )
        if response.status_code in (200, 201):
            print(f'[Email] Sent to {to_email}: {subject}')
        else:
            print(f'[Email] Failed ({response.status_code}): {response.text}')
            status = 'failed'

    if user_id is not None:
        try:
            from models import db, EmailLog
            log = EmailLog(
                user_id=user_id,
                subject=subject,
                html_body=html_body,
                status=status,
                sent_at=_dt.now().strftime('%Y-%m-%d %H:%M:%S')
            )
            db.session.add(log)
            db.session.commit()
        except Exception as e:
            print(f'[Email] Failed to log email: {e}')

    return status == 'sent'


def _badge(reason):
    if 'Favourite' in reason and 'Search' in reason:
        bg, col = '#6b2d8b1a', '#6b2d8b'
    elif reason == 'Favourite':
        bg, col = '#8b3a3a1a', '#8b3a3a'
    else:
        bg, col = '#185fa51a', '#185fa5'
    return (
        '<span style="font-size:11px;padding:2px 8px;border-radius:20px;'
        'background:' + bg + ';color:' + col + ';border:0.5px solid ' + col + '44;white-space:nowrap">'
        + reason + '</span>'
    )


def _race_key(meeting_name, time_str):
    """Build the race key used by the site's ?race= deep-link."""
    import re
    clean = re.sub(r'\s*\([^)]+\)\s*$', '', (meeting_name or '').strip()).lower()
    clean = clean.replace(' ', '')
    return clean + '_' + (time_str or '')


def _horse_link(site_url, meeting_name, time_str, horse_name):
    """URL that opens the site and highlights this horse in the race popup."""
    import urllib.parse
    rk = _race_key(meeting_name, time_str)
    return (site_url + '/?race=' + urllib.parse.quote(rk) +
            '&horse=' + urllib.parse.quote(horse_name or ''))


def _oddschecker_link(meeting_name, time_str, race_date=None):
    """
    Oddschecker URL for the WIN market of a specific UK/Irish race.
    Format: /horse-racing/{YYYY-MM-DD}-{course}/{HH:MM}/winner
    e.g.  /horse-racing/2026-11-20-ascot/14:30/winner

    Opens on mobile — tap any bookmaker row (e.g. Bet365) to open their app
    on that specific horse. Far more useful than a generic bookmaker landing page.
    """
    import re
    import urllib.parse
    from datetime import date as _date
    # Strip suffixes like (AW), (IRE), then lowercase and hyphenate spaces
    clean = re.sub(r'\s*\([^)]+\)\s*$', '', (meeting_name or '').strip()).lower()
    clean = re.sub(r'\s+', '-', clean)
    date_prefix = (race_date or _date.today()).strftime('%Y-%m-%d') + '-'
    return ('https://www.oddschecker.com/horse-racing/' +
            urllib.parse.quote(date_prefix + clean) + '/' +
            (time_str or '') + '/winner')


def _odds_cell(r, meeting_name, race_date=None):
    """Return HTML for the Betfair price cell, linking to Oddschecker for this race."""
    bf_price = r.get('betfair_price')
    oc_url   = _oddschecker_link(meeting_name, r.get('time', ''), race_date)
    if bf_price:
        label = str(bf_price)
        return (
            '<a href="' + oc_url + '" target="_blank" rel="noopener" '
            'style="display:inline-block;background:#004733;color:#fff;'
            'font-size:11px;font-weight:700;padding:2px 8px;border-radius:4px;'
            'text-decoration:none;white-space:nowrap">'
            + label + '</a>'
        )
    # No Betfair price — still link to Oddschecker so the user can check odds
    return (
        '<a href="' + oc_url + '" target="_blank" rel="noopener" '
        'style="color:#9c8a78;font-size:12px;text-decoration:none">odds &#8599;</a>'
    )


def _canonical_category(reason_token):
    """
    Collapse a single ' & '-split reason token to the stable key used for
    grouping. 'Favourite' stays as-is; 'Search: ToF · Nov-25' collapses to
    'Search: ToF' because _tof_tip_date_suffix() appends a per-horse tip
    month to the label, which would otherwise split one saved search into
    a different "category" for every month it's tipped in.
    """
    token = reason_token.strip()
    if token.startswith('Search: '):
        return token.split(' \u00b7 ')[0]
    return token


def _category_url_param(category):
    """favourites -> 'favourites'; 'Search: Draw bias' -> itself (url-quoted by the caller)."""
    return 'favourites' if category == 'Favourite' else category


def _category_buttons(combined, site_url):
    """
    One button per category that has a match today ('All' plus one per
    saved search/Favourite), each linking to the lightweight, pre-filtered
    view of magnoliahorses.com for that category - see showSavedSearchResults()
    in templates/index.html. Returns '' if there's only one category (nothing
    to usefully split "All" from).
    """
    import urllib.parse
    counts = {}
    order  = []
    for r in combined:
        for tok in (r['reason'] or '').split(' & '):
            key = _canonical_category(tok)
            if key not in counts:
                counts[key] = 0
                order.append(key)
            counts[key] += 1
    if len(order) <= 1:
        return ''
    order.sort(key=lambda k: (k != 'Favourite', k))

    def _btn(label, href, active=False):
        bg, col = ('#8b3a3a', '#fff') if active else ('#f5ece8', '#8b3a3a')
        return (
            '<a href="' + href + '" style="display:inline-block;margin:0 6px 6px 0;'
            'background:' + bg + ';color:' + col + ';font-size:12px;font-weight:600;'
            'padding:6px 14px;border-radius:20px;text-decoration:none;white-space:nowrap">'
            + label + '</a>'
        )

    total = len(combined)
    # All category links (including "All" itself) carry ?saved= so every one
    # of them loads the instant, pre-computed snapshot (see /api/email-snapshot
    # in app.py) rather than the live, un-cached search.
    buttons = _btn('All (' + str(total) + ')', site_url + '/?saved=all', active=True)
    for key in order:
        label = 'Favourites' if key == 'Favourite' else key[len('Search: '):]
        href  = site_url + '/?saved=' + urllib.parse.quote(_category_url_param(key))
        buttons += _btn(label + ' (' + str(counts[key]) + ')', href)

    return '<div style="margin:0 0 18px;">' + buttons + '</div>'


def build_combined_email(user_name, runners):
    from datetime import date as _date
    _today    = _date.today()
    today_str = datetime.now().strftime('%A %d %B %Y')
    n         = len(runners)
    n_label   = str(n) + ' runner' + ('s' if n != 1 else '')

    meetings_order = []
    meetings_map   = {}
    for r in runners:
        m = r['meeting']
        if m not in meetings_map:
            meetings_map[m] = []
            meetings_order.append(m)
        meetings_map[m].append(r)

    th_style = (
        'padding:5px 10px;text-align:left;color:#8b3a3a;'
        'font-size:10px;text-transform:uppercase;letter-spacing:0.05em'
    )
    meeting_blocks = ''
    for meeting_name in meetings_order:
        horse_list = meetings_map[meeting_name]
        rows = ''
        for idx, r in enumerate(horse_list):
            # Suppress the bottom border when the NEXT horse is in the same race,
            # so horses from the same race appear visually grouped (no dividing line).
            next_r = horse_list[idx + 1] if idx + 1 < len(horse_list) else None
            same_race_next = next_r and next_r.get('time') == r.get('time')
            row_border = '' if same_race_next else 'border-bottom:1px solid #f0e8e4;'

            horse_url  = _horse_link(SITE_URL, meeting_name, r.get('time', ''), r.get('horse_name', ''))
            horse_cell = (
                '<a href="' + horse_url + '" target="_blank" rel="noopener" '
                'style="font-weight:600;color:#2a1f14;text-decoration:none">'
                + (r['horse_name'] or '') + '</a>'
            )
            form_str = (r.get('form') or '').strip() or '-'
            rows += (
                '<tr style="' + row_border + '">'
                '<td style="padding:7px 10px;color:#8b3a3a;font-weight:600;white-space:nowrap;width:56px">'
                + (r['time'] or '') +
                '</td>'
                '<td style="padding:7px 10px">' + horse_cell + '</td>'
                '<td style="padding:7px 10px;color:#6b5a48;font-size:12px">'
                + (r['jockey'] or '-') +
                '</td>'
                '<td style="padding:7px 10px;color:#6b5a48;font-size:12px">'
                + (r['trainer'] or '-') +
                '</td>'
                '<td style="padding:7px 10px;color:#6b5a48;font-size:12px;'
                'letter-spacing:0.03em;font-family:monospace">'
                + form_str +
                '</td>'
                '<td style="padding:7px 10px">' + _odds_cell(r, meeting_name, _today) + '</td>'
                '<td style="padding:7px 10px">' + _badge(r['reason']) + '</td>'
                '</tr>'
            )
        meeting_blocks += (
            '<div style="margin-bottom:18px;">'
            '<div style="background:#8b3a3a;color:#fff;font-size:13px;font-weight:600;'
            'padding:7px 12px;border-radius:6px 6px 0 0;letter-spacing:0.02em">'
            + meeting_name +
            '</div>'
            '<table style="width:100%;border-collapse:collapse;font-size:13px;'
            'border:0.5px solid #e8ddd8;border-top:none;">'
            '<thead><tr style="background:#f5ece8;">'
            '<th style="' + th_style + '">Time</th>'
            '<th style="' + th_style + '">Horse</th>'
            '<th style="' + th_style + '">Jockey</th>'
            '<th style="' + th_style + '">Trainer</th>'
            '<th style="' + th_style + '">Form</th>'
            '<th style="' + th_style + '">Betfair</th>'
            '<th style="' + th_style + '">Reason</th>'
            '</tr></thead>'
            '<tbody>' + rows + '</tbody>'
            '</table></div>'
        )

    legend = (
        '<div style="margin-top:8px;font-size:12px;color:#9c8a78;">'
        '<span style="margin-right:14px">'
        '<span style="background:#8b3a3a1a;color:#8b3a3a;border:0.5px solid #8b3a3a44;'
        'padding:1px 7px;border-radius:20px;font-size:11px">Favourite</span>'
        ' Horse you tagged</span>'
        '<span>'
        '<span style="background:#185fa51a;color:#185fa5;border:0.5px solid #185fa544;'
        'padding:1px 7px;border-radius:20px;font-size:11px">Search: name</span>'
        ' Saved search match</span>'
        '</div>'
    )

    here_are = 'are' if n != 1 else 'is'

    return (
        '<!DOCTYPE html><html><head><meta charset="UTF-8"/></head>'
        '<body style="font-family:Arial,sans-serif;background:#f5f1eb;margin:0;padding:20px;">'
        '<div style="max-width:680px;margin:0 auto;background:#fff;border-radius:12px;'
        'overflow:hidden;border:1px solid rgba(0,0,0,0.1);">'
        '<div style="background:#8b3a3a;padding:24px 28px;">'
        '<div style="font-family:Georgia,serif;font-size:22px;color:#fff;font-weight:600;">'
        'Magnolia Horses</div>'
        '<div style="color:rgba(255,255,255,0.75);font-size:13px;margin-top:4px;">'
        'Morning alert &mdash; ' + today_str + '</div>'
        '</div>'
        '<div style="padding:24px 28px;">'
        '<p style="color:#2a1f14;font-size:15px;margin:0 0 6px;">Good morning ' + user_name + ',</p>'
        '<p style="color:#6b5a48;font-size:14px;margin:0 0 20px;">'
        'Here ' + here_are + ' your ' + n_label + ' to follow today, grouped by meeting.</p>'
        + _category_buttons(runners, SITE_URL)
        + meeting_blocks + legend +
        '<div style="margin-top:24px;">'
        '<a href="' + SITE_URL + '" style="background:#8b3a3a;color:#fff;padding:10px 20px;'
        'border-radius:8px;text-decoration:none;font-size:14px;font-weight:500;">'
        'View race cards</a></div>'
        '</div>'
        '<div style="padding:16px 28px;border-top:1px solid #f0e8e4;font-size:12px;color:#9c8a78;">'
        'Manage your <a href="' + SITE_URL + '/my-horses" style="color:#8b3a3a;">'
        'favourites and saved searches</a>'
        '</div></div></body></html>'
    )


def _matches_filters(r, f):
    """Check if a runner matches a saved search filter dict."""
    from rapidfuzz import fuzz
    import jellyfish

    # uk_only — use consistent helper
    if f.get('uk_only') and not is_uk_course(r.race.meeting.name):
        return False
    if f.get('colour') and f['colour'].lower() not in (r.colour or '').lower():
        return False
    if f.get('meeting') and f['meeting'].lower() not in r.race.meeting.name.lower():
        return False
    if f.get('jockey') and f['jockey'].lower() != (r.jockey or '').lower():
        return False
    if f.get('trainer') and f['trainer'].lower() != (r.trainer or '').lower():
        return False
    if f.get('owner') and f['owner'].lower() != (r.owner or '').lower():
        return False
    hf = (f.get('horse') or '').strip()
    if hf:
        nl = r.horse_name.lower()
        sl = hf.lower()
        if f.get('ai_mode'):
            match = (
                sl in nl
                or fuzz.partial_ratio(sl, nl) >= 75
                or any(
                    jellyfish.soundex(w) == jellyfish.soundex(s)
                    for w in nl.split()
                    for s in sl.split()
                    if len(w) > 2 and len(s) > 2
                )
            )
        else:
            match = sl in nl
        if not match:
            return False
    # Tipster filter
    if f.get('tipster') == 'tof':
        from models import Tip
        tipped = {t.horse_name.lower().strip() for t in Tip.query.all()}
        if r.horse_name.lower().strip() not in tipped:
            return False
    return True


def _tof_tip_date_suffix(horse_name):
    """Return ' · Mon-YY' for the most recent ToF tip for this horse, or '' if not found."""
    try:
        from models import Tip
        tip = (Tip.query
               .filter(Tip.horse_name.ilike(horse_name.strip()))
               .order_by(Tip.tip_date.desc())
               .first())
        if tip and tip.tip_date:
            from datetime import datetime as _dt
            d = _dt.strptime(tip.tip_date[:10], '%Y-%m-%d')
            return ' · ' + d.strftime('%b-%y')   # e.g. · Nov-25
    except Exception:
        pass
    return ''


def _match_runners_for_user(user, all_runners):
    """
    Shared matching core for both the email body (_build_combined_for_user)
    and the website snapshot (_build_snapshot_for_user) - one matching pass
    feeds both presentations, so a runner in the email is always exactly
    the runner you see when you click through to the site.
    Returns {runner.id: {'runner': Runner, 'reasons': [str, ...]}}.
    """
    import json
    runner_reasons = {}
    # Deduplicate runners by horse_name+meeting+time
    seen_runners = {}
    deduped_runners = []
    for r in all_runners:
        key = (r.horse_name.lower().strip(), r.race.meeting.name.lower(), r.race.time)
        if key not in seen_runners:
            seen_runners[key] = True
            deduped_runners.append(r)
    all_runners = deduped_runners

    # 1. Favourite horses
    tagged_names = {t.horse_name.lower() for t in user.tagged}
    for r in all_runners:
        if r.horse_name.lower() in tagged_names:
            runner_reasons.setdefault(r.id, {'runner': r, 'reasons': []})
            runner_reasons[r.id]['reasons'].append('Favourite')

    # 2. Saved search alerts
    for saved in [s for s in user.searches if s.alert]:
        try:
            f = json.loads(saved.filters)
        except Exception:
            continue
        is_tof_search = f.get('tipster') == 'tof'
        for r in all_runners:
            if _matches_filters(r, f):
                runner_reasons.setdefault(r.id, {'runner': r, 'reasons': []})
                label = 'Search: ' + saved.name
                if is_tof_search:
                    # Append the tip month-year to the label e.g. "Search: ToF · Nov-25"
                    label += _tof_tip_date_suffix(r.horse_name)
                runner_reasons[r.id]['reasons'].append(label)

    return runner_reasons


def _build_combined_for_user(user, all_runners):
    runner_reasons = _match_runners_for_user(user, all_runners)
    if not runner_reasons:
        return []

    combined = sorted([
        {
            'horse_name': e['runner'].horse_name,
            'meeting':    e['runner'].race.meeting.name,
            'time':       e['runner'].race.time,
            'jockey':     e['runner'].jockey,
            'trainer':    e['runner'].trainer,
            'colour':     e['runner'].colour,
            'form':       (e['runner'].form or '').strip(),
            'reason':     ' & '.join(e['reasons']),
            'betfair_price': None,  # filled in by send_morning_alerts* after Betfair lookup
        }
        for e in runner_reasons.values()
    ], key=lambda x: (x['meeting'], x['time']))

    return combined


def _fetch_betfair_price_map(race_keys, race_date):
    """
    race_keys: iterable of (meeting_name, time_str) pairs needing prices.
    Returns {(meeting, time_str): {horse_name_lower: best_back_price}}.
    One get_race_prices call per unique race, not per horse — shared by
    both the email body (_attach_betfair_prices) and the website snapshot
    (_attach_betfair_to_snapshot). Silently skips any race where the
    lookup fails — Betfair availability is optional.
    """
    from betfair_lookup import get_race_prices
    price_map = {}
    for (meeting, time_str) in set(race_keys):
        try:
            data = get_race_prices(meeting, time_str, race_date)
            if data and isinstance(data, dict):
                runners_list = data.get('runners') or []
                price_map[(meeting, time_str)] = {
                    (rn.get('runner_name') or '').lower(): rn.get('best_back_price')
                    for rn in runners_list
                    if rn.get('runner_name') and rn.get('best_back_price')
                }
        except Exception as e:
            print(f'[Email] Betfair prices failed for {meeting} {time_str}: {e}')
    return price_map


def _attach_betfair_prices(combined, price_map=None):
    """
    Fetch Betfair prices for each unique race in `combined` and attach
    best back prices to the runner dicts in-place.
    Uses get_race_prices (one call per race, covering the full field).
    Silently skips on any error — Betfair availability is optional.

    Pass an already-fetched `price_map` (from a prior call, here or on
    _attach_betfair_to_snapshot) to skip fetching again — send_morning_alerts*
    builds both the email and the website snapshot from the same races, so
    without this they'd each make their own live Betfair call per race,
    silently doubling every external round-trip (and the ~7s-per-race worst
    case right along with it).

    Returns the price_map used, so a caller building both can reuse it.
    """
    from datetime import date
    today = date.today()
    if price_map is None:
        price_map = _fetch_betfair_price_map(((r['meeting'], r['time']) for r in combined), today)
    for r in combined:
        key = (r['meeting'], r['time'])
        if key in price_map:
            horse_lower = (r['horse_name'] or '').lower()
            r['betfair_price'] = price_map[key].get(horse_lower)
    return price_map


def _attach_betfair_to_snapshot(nested_data, race_date=None, price_map=None):
    """
    Same batched per-race Betfair lookup as _attach_betfair_prices, but
    writes into the nested meeting->race->runner structure the website
    uses (same shape /api/run-all-searches returns), under
    cached_bf_price/cached_bf_url — so the runner card can show a price
    immediately with no live per-horse fetch at all (see the posCell
    branch in templates/index.html / loadBetfairOdds()).

    Pass an already-fetched `price_map` to skip fetching again — see
    _attach_betfair_prices for why that matters.
    """
    from datetime import date as _date
    race_date = race_date or _date.today()
    if price_map is None:
        race_keys = []
        for meeting in nested_data:
            for race in meeting.get('races', []):
                race_keys.append((meeting['meeting'], race['time']))
        price_map = _fetch_betfair_price_map(race_keys, race_date)

    for meeting in nested_data:
        for race in meeting.get('races', []):
            key    = (meeting['meeting'], race['time'])
            prices = price_map.get(key, {})
            oc_url = _oddschecker_link(meeting['meeting'], race['time'], race_date)
            for runner in race.get('runners', []):
                horse_lower = (runner.get('name') or '').lower()
                runner['cached_bf_price'] = prices.get(horse_lower)
                runner['cached_bf_url']   = oc_url


def _build_snapshot_for_user(user, all_runners, race_date=None, price_map=None):
    """
    Full nested (meeting -> race -> runners) payload for the website,
    same shape /api/run-all-searches returns, with match_reason and a
    cached Betfair price/link baked in per runner. Computed once — at
    email time, or on first live visit if no snapshot exists yet (see
    /api/email-snapshot in app.py) — and stored via store_snapshot(),
    so a category link clicked from the email loads instantly instead
    of re-running the live DB query and per-horse Betfair lookups.

    Pass `price_map` (from _attach_betfair_prices on the same user's
    `combined` list) to avoid a second, redundant round of live Betfair
    calls for races already looked up for the email body.
    """
    from app import sort_by_meeting

    runner_reasons = _match_runners_for_user(user, all_runners)
    if not runner_reasons:
        return []

    matched    = [e['runner'] for e in runner_reasons.values()]
    tagged_map = {t.horse_name.lower(): t.notes or '' for t in user.tagged}
    result     = sort_by_meeting(matched, tagged_map)

    for meeting in result:
        for race in meeting.get('races', []):
            for runner in race.get('runners', []):
                rid = next((r.id for r in matched if r.horse_name == runner['name']), None)
                runner['match_reason'] = ' & '.join(dict.fromkeys(runner_reasons[rid]['reasons'])) if rid is not None else ''

    _attach_betfair_to_snapshot(result, race_date, price_map=price_map)
    return result


def store_snapshot(user_id, date_str, payload):
    """
    Upsert `payload` (JSON-serializable) as that user's website snapshot
    for date_str. Tolerates a concurrent insert for the same (user, date):
    both gunicorn workers can end up running the morning-alert job at once
    (the APScheduler duplicate-worker issue noted in learnings), so two
    inserts can race against the same unique (user_id, date) row — the
    loser falls back to an update rather than surfacing an error.
    """
    import json as _json
    from models import db, EmailSnapshot
    from datetime import datetime as _dt

    data_str = _json.dumps(payload)
    stamp    = _dt.now().strftime('%Y-%m-%d %H:%M:%S')
    existing = EmailSnapshot.query.filter_by(user_id=user_id, date=date_str).first()
    if existing:
        existing.data       = data_str
        existing.created_at = stamp
        db.session.commit()
        return

    db.session.add(EmailSnapshot(user_id=user_id, date=date_str, data=data_str, created_at=stamp))
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        existing = EmailSnapshot.query.filter_by(user_id=user_id, date=date_str).first()
        if existing:
            existing.data       = data_str
            existing.created_at = stamp
            db.session.commit()


def send_morning_alerts(app):
    from models import db, User, Runner, Race, Meeting
    from datetime import date

    with app.app_context():
        today       = date.today().strftime('%Y-%m-%d')
        all_runners = db.session.query(Runner).join(Race).join(Meeting)\
            .filter(Meeting.date == today).distinct(Runner.id).all()

        alerts_sent = 0
        for user in User.query.all():
            combined = _build_combined_for_user(user, all_runners)
            if not combined:
                continue
            price_map = _attach_betfair_prices(combined)
            try:
                snapshot = _build_snapshot_for_user(user, all_runners, race_date=date.today(), price_map=price_map)
                store_snapshot(user.id, today, snapshot)
            except Exception as e:
                # The email itself is the primary deliverable - a snapshot
                # failure just means the first click-through that day falls
                # back to a live computation (see /api/email-snapshot) rather
                # than loading instantly. Never let it block the email.
                print(f'[Alerts] Snapshot build failed for user {user.id}: {e}')
            n       = len(combined)
            subject = ('Magnolia Horses: ' + str(n) + ' runner' +
                       ('s' if n != 1 else '') + ' to follow today')
            send_email(
                user.email, user.name, subject,
                build_combined_email(user.name, combined),
                user_id=user.id
            )
            alerts_sent += 1

        print(f'[Alerts] Morning alerts sent to {alerts_sent} users')


def send_morning_alerts_for_user(user_id, app):
    from models import db, User, Runner, Race, Meeting
    from datetime import date

    with app.app_context():
        user = User.query.get(user_id)
        if not user:
            return {'status': 'error', 'message': 'User not found'}

        today       = date.today().strftime('%Y-%m-%d')
        all_runners = db.session.query(Runner).join(Race).join(Meeting)\
            .filter(Meeting.date == today).distinct(Runner.id).all()

        combined = _build_combined_for_user(user, all_runners)
        if not combined:
            return {
                'status':  'no_runners',
                'message': 'No runners matched your favourites or saved searches today'
            }

        price_map = _attach_betfair_prices(combined)
        try:
            snapshot = _build_snapshot_for_user(user, all_runners, race_date=date.today(), price_map=price_map)
            store_snapshot(user.id, today, snapshot)
        except Exception as e:
            print(f'[Alerts] Snapshot build failed for user {user.id}: {e}')
        n       = len(combined)
        subject = ('[Test] Magnolia Horses: ' + str(n) + ' runner' +
                   ('s' if n != 1 else '') + ' to follow today')
        ok = send_email(
            user.email, user.name, subject,
            build_combined_email(user.name, combined),
            user_id=user_id
        )
        if ok:
            return {'status': 'sent', 'message': 'Test email sent to ' + user.email + ' with ' + str(n) + ' runners'}
        return {'status': 'failed', 'message': 'Email send failed - check Brevo API key'}
