"""Transactional HMAC chain; independent of short-lived account activity."""
import hashlib
import hmac
import json
import os
from time import time

DDL = [
    'CREATE TABLE IF NOT EXISTS audit_head (id INTEGER PRIMARY KEY, seq BIGINT NOT NULL, mac TEXT NOT NULL)',
    'CREATE TABLE IF NOT EXISTS audit_chain (seq BIGINT PRIMARY KEY, stamp BIGINT NOT NULL, actor TEXT NOT NULL, kind TEXT NOT NULL, target TEXT NOT NULL, device TEXT NOT NULL, network TEXT NOT NULL, prev TEXT NOT NULL, mac TEXT NOT NULL)',
    "INSERT INTO audit_head VALUES (1,0,'genesis') ON CONFLICT(id) DO NOTHING",
]


def key(settings):
    value = settings.AUDIT_KEY.get_secret_value() or os.environ.get('AUDIT_KEY', '')
    if value:
        if len(value) < 32:
            raise RuntimeError('AUDIT_KEY must have at least 32 characters')
        return value.encode()
    if settings.APP_ENV == 'production':
        raise RuntimeError('Set a stable independent AUDIT_KEY')
    path = settings.UPLOAD_DIR / '.audit-key'
    try:
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as f:
            f.write(os.urandom(32))
    except FileExistsError:
        pass
    return path.read_bytes()


def sign(secret, row):
    return hmac.new(secret, json.dumps(list(row), ensure_ascii=False, separators=(',', ':')).encode(), hashlib.sha256).hexdigest()


def append(q, actor, kind, target='', context=('', '')):
    seq, prev = q('UPDATE audit_head SET seq=seq WHERE id=1 RETURNING seq,mac').fetchone()
    row = (seq+1, int(time()*1000), actor or 'unknown', kind, target, *context, prev)
    mac = sign(q.audit_key, row)
    q('INSERT INTO audit_chain VALUES (?,?,?,?,?,?,?,?,?)', *row, mac)
    q('UPDATE audit_head SET seq=?,mac=? WHERE id=1', seq+1, mac)


def verify(q):
    seq, prev = 0, 'genesis'
    head = q('SELECT seq,mac FROM audit_head WHERE id=1').fetchone()
    for row in q('SELECT * FROM audit_chain ORDER BY seq'):
        if row[0] != seq+1 or row[-2] != prev or not hmac.compare_digest(sign(q.audit_key, row[:-1]), row[-1]):
            return {'valid': False, 'checked': seq, 'first_invalid': row[0]}
        seq, prev = row[0], row[-1]
    return {'valid': tuple(head or ()) == (seq, prev), 'checked': seq}


def severity(kind):
    if 'lock' in kind.lower() or 'Unusual sign-in' in kind or '2FA disabled' in kind:
        return 'high'
    if 'denied' in kind.lower() or 'failed' in kind.lower() or 'revoked' in kind.lower():
        return 'medium'
    return 'info'
