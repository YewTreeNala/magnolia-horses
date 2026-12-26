# deployed: 20260723_1456
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class User(UserMixin, db.Model):
    id         = db.Column(db.Integer, primary_key=True)
    name       = db.Column(db.String(100), nullable=False)
    email      = db.Column(db.String(150), unique=True, nullable=False)
    password   = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.String(30))
    is_banned       = db.Column(db.Boolean, default=False)
    banned_at       = db.Column(db.String(30))
    can_see_tipster = db.Column(db.Boolean, default=False)
    tagged     = db.relationship('TaggedHorse', backref='user', lazy=True)
    searches   = db.relationship('SavedSearch', backref='user', lazy=True)

    # Optional personal Betfair credentials (encrypted at rest — see
    # betfair_crypto.py). Currently UNUSED: Betfair only accepts UK/IE
    # connections, so all lookups go through the UK VPS proxy using its
    # own shared account (see betfair_lookup.py). Kept as groundwork in
    # case per-user credentials are supported later — that would require
    # forwarding them to the proxy, since Railway can't reach Betfair.
    betfair_app_key_enc  = db.Column(db.Text, nullable=True)
    betfair_username_enc = db.Column(db.Text, nullable=True)
    betfair_password_enc = db.Column(db.Text, nullable=True)
    betfair_cert_enc      = db.Column(db.Text, nullable=True)
    betfair_key_enc       = db.Column(db.Text, nullable=True)

    def set_password(self, password):
        self.password = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password, password)

    @property
    def is_active(self):
        return not bool(self.is_banned)


class TaggedHorse(db.Model):
    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    horse_name = db.Column(db.String(100), nullable=False)
    notes      = db.Column(db.Text, default='')
    tagged_at  = db.Column(db.String(30))
    __table_args__ = (db.UniqueConstraint('user_id', 'horse_name'),)


class SavedSearch(db.Model):
    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    name       = db.Column(db.String(100), nullable=False)
    filters    = db.Column(db.Text, nullable=False)
    alert      = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.String(30))


class Meeting(db.Model):
    id     = db.Column(db.Integer, primary_key=True)
    name   = db.Column(db.String(100))
    date   = db.Column(db.String(20))
    course = db.Column(db.String(100))
    races  = db.relationship('Race', backref='meeting', lazy=True)


class Race(db.Model):
    id             = db.Column(db.Integer, primary_key=True)
    meeting_id     = db.Column(db.Integer, db.ForeignKey('meeting.id'))
    time           = db.Column(db.String(10))
    name           = db.Column(db.Text)
    distance       = db.Column(db.String(20))
    race_class     = db.Column(db.String(50))
    prize          = db.Column(db.String(50))
    race_status    = db.Column(db.String(20),  default='')
    going_detailed = db.Column(db.Text,        default='')
    weather        = db.Column(db.Text,        default='')
    runners        = db.relationship('Runner', backref='race', lazy=True)


class Runner(db.Model):
    id              = db.Column(db.Integer, primary_key=True)
    race_id         = db.Column(db.Integer, db.ForeignKey('race.id'))
    horse_id        = db.Column(db.String(30),  default='')
    horse_name      = db.Column(db.String(100))
    number          = db.Column(db.String(20))
    draw            = db.Column(db.String(20),  default='')
    colour          = db.Column(db.String(30))
    age             = db.Column(db.String(10))
    sex             = db.Column(db.String(20))
    trainer         = db.Column(db.String(100))
    jockey          = db.Column(db.String(100))
    owner           = db.Column(db.String(100))
    form            = db.Column(db.String(30))
    weight          = db.Column(db.String(20))
    official_rating = db.Column(db.String(20))
    rpr             = db.Column(db.String(20),  default='')
    ts              = db.Column(db.String(20),  default='')
    odds            = db.Column(db.String(20))
    sp              = db.Column(db.String(20),  default='')
    headgear        = db.Column(db.String(20),  default='')
    headgear_run    = db.Column(db.String(20),  default='')
    last_run        = db.Column(db.String(20),  default='')
    position        = db.Column(db.String(20),  default='')
    silk_url        = db.Column(db.Text,        default='')
    spotlight       = db.Column(db.Text,        default='')
    comment         = db.Column(db.Text,        default='')
    wind_surgery    = db.Column(db.String(10),  default='')
    trainer_14_days = db.Column(db.String(20),  default='')


class HorseProfile(db.Model):
    """One row per unique horse — keyed by API horse_id."""
    __tablename__ = 'horse_profile'
    horse_id   = db.Column(db.String(30), primary_key=True)
    name       = db.Column(db.String(100))
    colour     = db.Column(db.String(30))
    sex        = db.Column(db.String(20))
    dob        = db.Column(db.String(20))
    region     = db.Column(db.String(10))
    sire       = db.Column(db.String(100))
    dam        = db.Column(db.String(100))
    trainer    = db.Column(db.String(100))
    owner      = db.Column(db.String(100))
    updated_at = db.Column(db.String(30))
    runs       = db.relationship('HorseRun', backref='horse', lazy=True)


class HorseRun(db.Model):
    """One row per historical run for a horse."""
    __tablename__ = 'horse_run'
    id            = db.Column(db.Integer, primary_key=True)
    horse_id      = db.Column(db.String(30), db.ForeignKey('horse_profile.horse_id'), nullable=False)
    race_id       = db.Column(db.String(30))
    date          = db.Column(db.String(20))
    course        = db.Column(db.String(100))
    race_name     = db.Column(db.Text)
    race_type     = db.Column(db.String(20))
    race_class    = db.Column(db.String(20))
    pattern       = db.Column(db.String(30))
    dist          = db.Column(db.String(20))
    going         = db.Column(db.String(50))
    surface       = db.Column(db.String(20))
    position      = db.Column(db.String(10))
    sp            = db.Column(db.String(20))
    sp_dec        = db.Column(db.String(20))
    jockey        = db.Column(db.String(100))
    trainer       = db.Column(db.String(100))
    weight        = db.Column(db.String(20))
    btn           = db.Column(db.String(20))
    ovr_btn       = db.Column(db.String(20))
    official_rating = db.Column(db.String(10))
    prize         = db.Column(db.String(20))
    comment       = db.Column(db.Text)
    field         = db.relationship('HorseRunField', backref='run', lazy=True,
                                    cascade='all, delete-orphan')
    __table_args__ = (db.UniqueConstraint('horse_id', 'race_id', name='uq_horse_race'),)


class HorseRunField(db.Model):
    """Every runner in a race stored against a HorseRun."""
    __tablename__ = 'horse_run_field'
    id         = db.Column(db.Integer, primary_key=True)
    run_id     = db.Column(db.Integer, db.ForeignKey('horse_run.id'), nullable=False)
    horse_id   = db.Column(db.String(30))
    horse_name = db.Column(db.String(100))
    position   = db.Column(db.String(10))
    sp         = db.Column(db.String(20))
    sp_dec     = db.Column(db.String(20))
    jockey     = db.Column(db.String(100))
    trainer    = db.Column(db.String(100))
    weight     = db.Column(db.String(20))
    btn        = db.Column(db.String(20))
    official_rating = db.Column(db.String(10))
    silk_url   = db.Column(db.Text)


class Tipster(db.Model):
    """One row per tipster source."""
    __tablename__ = 'tipster'
    id         = db.Column(db.Integer, primary_key=True)
    name       = db.Column(db.String(100), unique=True, nullable=False)
    created_at = db.Column(db.String(30))
    tips       = db.relationship('Tip', backref='tipster', lazy=True)


class Tip(db.Model):
    """One row per horse tip from a tipster."""
    __tablename__ = 'tip'
    id            = db.Column(db.Integer, primary_key=True)
    tipster_id    = db.Column(db.Integer, db.ForeignKey('tipster.id'), nullable=False)
    horse_name    = db.Column(db.String(100), nullable=False)
    horse_id      = db.Column(db.String(30),  default='')
    tip_date      = db.Column(db.String(20))
    tip_datetime  = db.Column(db.String(30))
    course        = db.Column(db.String(100), default='')
    race_time     = db.Column(db.String(10),  default='')
    race_date     = db.Column(db.String(20),  default='')
    bet_type      = db.Column(db.String(10),  default='ew')
    stake_pts     = db.Column(db.Float,       default=0.5)
    odds          = db.Column(db.String(20),  default='')
    odds_dec      = db.Column(db.Float,       default=0.0)
    each_way_places   = db.Column(db.Integer, default=0)
    each_way_fraction = db.Column(db.Integer, default=5)
    reasoning     = db.Column(db.Text,        default='')
    raw_message   = db.Column(db.Text,        default='')
    telegram_msg_id = db.Column(db.Integer,   default=0)
    uncertain     = db.Column(db.Boolean,     default=False)
    settled       = db.Column(db.Boolean,     default=False)
    created_at    = db.Column(db.String(30))
    result        = db.relationship('TipResult', backref='tip', lazy=True,
                                    uselist=False, cascade='all, delete-orphan')


class TipResult(db.Model):
    """Settlement result for a tip."""
    __tablename__ = 'tip_result'
    id            = db.Column(db.Integer, primary_key=True)
    tip_id        = db.Column(db.Integer, db.ForeignKey('tip.id'), nullable=False)
    position      = db.Column(db.String(10),  default='')
    sp            = db.Column(db.String(20),  default='')
    sp_dec        = db.Column(db.Float,       default=0.0)
    result_type   = db.Column(db.String(10),  default='')
    win_pts       = db.Column(db.Float,       default=0.0)
    place_pts     = db.Column(db.Float,       default=0.0)
    total_pts     = db.Column(db.Float,       default=0.0)
    settled_at    = db.Column(db.String(30))



class RunnerHistory(db.Model):
    """Permanent historical record of all runners — copied from Runner after each day's results."""
    __tablename__ = 'runner_history'
    id              = db.Column(db.Integer, primary_key=True)
    race_date       = db.Column(db.String(20),  nullable=False)
    course          = db.Column(db.String(100), default='')
    race_time       = db.Column(db.String(10),  default='')
    race_name       = db.Column(db.Text,        default='')
    race_class      = db.Column(db.String(50),  default='')
    distance        = db.Column(db.String(20),  default='')
    going           = db.Column(db.Text,        default='')
    horse_id        = db.Column(db.String(30),  default='')
    horse_name      = db.Column(db.String(100), nullable=False)
    number          = db.Column(db.String(20),  default='')
    draw            = db.Column(db.String(20),  default='')
    colour          = db.Column(db.String(30),  default='')
    age             = db.Column(db.String(10),  default='')
    sex             = db.Column(db.String(20),  default='')
    trainer         = db.Column(db.String(100), default='')
    jockey          = db.Column(db.String(100), default='')
    owner           = db.Column(db.String(100), default='')
    form            = db.Column(db.String(30),  default='')
    weight          = db.Column(db.String(20),  default='')
    official_rating = db.Column(db.String(20),  default='')
    rpr             = db.Column(db.String(20),  default='')
    ts              = db.Column(db.String(20),  default='')
    odds            = db.Column(db.String(20),  default='')
    sp              = db.Column(db.String(20),  default='')
    headgear        = db.Column(db.String(20),  default='')
    last_run        = db.Column(db.String(20),  default='')
    position        = db.Column(db.String(20),  default='')
    silk_url        = db.Column(db.Text,        default='')
    wind_surgery    = db.Column(db.String(10),  default='')
    trainer_14_days = db.Column(db.String(20),  default='')
    __table_args__ = (
        db.UniqueConstraint('horse_name', 'race_date', 'course', 'race_time',
                            name='uq_runner_history'),
    )


class ColourOverride(db.Model):
    id         = db.Column(db.Integer, primary_key=True)
    horse_name = db.Column(db.String(100), unique=True, nullable=False)
    colour     = db.Column(db.String(30), nullable=False)
    updated_at = db.Column(db.String(30))


class EmailLog(db.Model):
    id        = db.Column(db.Integer, primary_key=True)
    user_id   = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    subject   = db.Column(db.String(200))
    html_body = db.Column(db.Text)
    status    = db.Column(db.String(20))
    sent_at   = db.Column(db.String(30))
    user      = db.relationship('User', backref=db.backref('email_logs', lazy=True))


class EmailSnapshot(db.Model):
    """
    The exact runner data (favourites/saved-search matches, full race-card
    detail, Betfair prices baked in) computed once when a user's morning
    alert email is built. A category link clicked from that email loads
    this instead of re-running the live matching + Betfair lookups, so it
    opens instantly regardless of server load. One row per user per day -
    re-sending/test-sending an email overwrites the existing row for that
    date rather than creating a duplicate.
    """
    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    date       = db.Column(db.String(10), nullable=False)  # 'YYYY-MM-DD'
    data       = db.Column(db.Text, nullable=False)        # JSON: same shape as /api/run-all-searches
    created_at = db.Column(db.String(30))
    user       = db.relationship('User', backref=db.backref('email_snapshots', lazy=True))
    __table_args__ = (db.UniqueConstraint('user_id', 'date'),)


class SyncLog(db.Model):
    id         = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.String(30))
    level      = db.Column(db.String(10))
    message    = db.Column(db.Text)


class MT5Event(db.Model):
    """
    One row per trade-system event (signal received / ticket opened or
    closed / instruction such as breakeven or manual close), pushed here
    from the MT5Service VPS as it happens. Replaces pulling this data from
    the VPS over a Cloudflare Tunnel: the VPS pushes outbound instead, the
    same reliable connection shape it already uses for Telegram, so there
    is nothing inbound on the VPS to keep working.

    natural_key is how a retried push (e.g. after a network blip) never
    creates a duplicate row for the same underlying trading.db row -
    ingest is an upsert keyed on it, never a plain insert.
    """
    __tablename__ = 'mt5_event'
    id          = db.Column(db.Integer, primary_key=True)
    source      = db.Column(db.String(10), index=True)   # t1 | t2 | t3 | lewis
    kind        = db.Column(db.String(20), index=True)   # signal | ticket | instruction
    symbol      = db.Column(db.String(20), index=True)
    event_time  = db.Column(db.String(30), index=True)   # UK-local 'YYYY-MM-DD HH:MM:SS'
    natural_key = db.Column(db.String(120), unique=True, nullable=False)
    data        = db.Column(db.Text)       # JSON - every field from the source trading.db row
    received_at = db.Column(db.String(30))


class ControlMessage(db.Model):
    """
    One row per message that used to go only to Telegram Saved Messages
    (alerts from the MT5 services and the PC booking bot, plus Mark's own
    typed commands). Pushed here by the VPS/VS, and bulk-backfilled from the
    Saved Messages history, so it can be searched and filtered on /control.

    natural_key makes ingest idempotent (retries and re-running the backfill
    never create duplicates). For Telegram-originated rows it is
    'tg:<telegram message id>'; for rows pushed directly it is chosen by the
    sender.
    """
    __tablename__ = 'control_message'
    id          = db.Column(db.Integer, primary_key=True)
    natural_key = db.Column(db.String(120), unique=True, nullable=False)
    msg_time    = db.Column(db.String(30), index=True)   # UK-local 'YYYY-MM-DD HH:MM:SS'
    source      = db.Column(db.String(30), index=True)   # t1|t2|t3|t4|lewis|pc|mt5|me|other
    direction   = db.Column(db.String(3), index=True)    # 'in' = system->Mark, 'out' = Mark's command
    level       = db.Column(db.String(10), index=True)   # info|warn|error (optional)
    text        = db.Column(db.Text)
    has_file    = db.Column(db.Boolean, default=False)
    file_name   = db.Column(db.String(200))
    received_at = db.Column(db.String(30))


class ControlCommand(db.Model):
    """
    A request made on the /control page that the MT5 VPS carries out. The page
    queues it here; the VPS polls (outbound) for pending rows, runs them, and
    posts the result back. Same no-inbound-exposure shape as the message push.
    kind: 'command' (a whitelisted slash command) or 'logs' (a log view).
    """
    __tablename__ = 'control_command'
    id          = db.Column(db.Integer, primary_key=True)
    kind        = db.Column(db.String(10), default='command')
    command     = db.Column(db.String(300))      # e.g. '/report 2026-10-22' or 'logs'
    params      = db.Column(db.Text)             # JSON, e.g. {"service": "phyllis", "date": "2026-10-23"}
    risk        = db.Column(db.String(10))       # read | control | trade
    status      = db.Column(db.String(12), index=True, default='pending')  # pending|running|done|failed|expired
    created_at  = db.Column(db.String(30), index=True)
    started_at  = db.Column(db.String(30))
    finished_at = db.Column(db.String(30))
    result_text = db.Column(db.Text)


class ControlFile(db.Model):
    """A file produced by a command (CSV, text, screenshot), downloadable on the page."""
    __tablename__ = 'control_file'
    id          = db.Column(db.Integer, primary_key=True)
    command_id  = db.Column(db.Integer, db.ForeignKey('control_command.id'), index=True)
    name        = db.Column(db.String(200))
    mime        = db.Column(db.String(80))
    size        = db.Column(db.Integer)
    data        = db.Column(db.LargeBinary)
    created_at  = db.Column(db.String(30))


class AIReview(db.Model):
    """One message the AI fallback looked at (including ones it called statements)."""
    __tablename__ = 'ai_review'
    id            = db.Column(db.Integer, primary_key=True)
    natural_key   = db.Column(db.String(120), unique=True, nullable=False)  # 'ai:<flag id>' or 'ai:s:<hash>'
    flagged_at    = db.Column(db.String(30), index=True)
    trader        = db.Column(db.String(30), index=True)
    symbol        = db.Column(db.String(20))
    raw_text      = db.Column(db.Text)
    verdict       = db.Column(db.String(12), index=True)
    confidence    = db.Column(db.String(8))
    reasoning     = db.Column(db.Text)
    auto_executed = db.Column(db.Boolean, default=False)
    action_result = db.Column(db.Text)
    source        = db.Column(db.String(12), default='ai')    # ai | rule (answered by a taught rule)
    rule_id       = db.Column(db.Integer)
    resolved      = db.Column(db.Boolean, default=False)
    taught_verdict = db.Column(db.String(12))
    taught_note    = db.Column(db.Text)
    taught_at      = db.Column(db.String(30))


class AITaughtRule(db.Model):
    """
    An answer Mark has taught for a message. Used two ways on the VPS: an
    exact (normalised) text match for the same trader gets this verdict
    without calling the AI, and every enabled rule is shown to the AI as a
    worked example so similar phrasings follow it.
    """
    __tablename__ = 'ai_taught_rule'
    id         = db.Column(db.Integer, primary_key=True)
    trader     = db.Column(db.String(30), index=True)
    text_raw   = db.Column(db.Text)
    text_norm  = db.Column(db.Text, index=True)
    verdict    = db.Column(db.String(12))     # full_close | breakeven | unclear | statement
    note       = db.Column(db.Text)
    enabled    = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.String(30))
    use_count  = db.Column(db.Integer, default=0)
    last_used_at = db.Column(db.String(30))
