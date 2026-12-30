import sqlite3
from backend.services import audit


def test_chain_detects_edits_and_truncation():
    con=sqlite3.connect(':memory:')
    def q(sql,*args): return con.execute(sql,args)
    q.audit_key=b'test-key'*4
    for sql in audit.DDL: q(sql)
    audit.append(q,'user','Signed in')
    audit.append(q,'user','Signed out')
    assert audit.verify(q)=={'valid':True,'checked':2}
    q('UPDATE audit_chain SET kind=? WHERE seq=1','changed')
    assert not audit.verify(q)['valid']
    q('UPDATE audit_chain SET kind=? WHERE seq=1','Signed in')
    q('DELETE FROM audit_chain WHERE seq=2')
    assert not audit.verify(q)['valid']
