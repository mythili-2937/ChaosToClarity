"""One-off synthetic PDF integration check. No account or user documents accessed."""
import hashlib
import os
import logging
from .config import ROOT
from .services.parser_worker import process_upload
from .services.document_store import DocumentStore
from .services.ai_analyzer import analyze
from .services.eligibility_engine import evaluate

def run(db):
    if os.getenv("RENDER_SERVICE_ID")!="srv-dcqio73l550s73bv6qg0":
        return
    log=logging.getLogger("uvicorn.error")
    try:
        with db.transaction(True) as q:
            if not q("""INSERT INTO usage_counts VALUES (?,1,4102444800)
                       ON CONFLICT(bucket) DO NOTHING""","qa:scholarship:v1").rowcount:
                return
            db.count(q,"site","analyses",1)
        data=(ROOT/"sample_documents/scholarship.pdf").read_bytes()
        if hashlib.sha256(data).hexdigest()!="c7b937911158c83e879e68ea825ff49df6d6586da3174c25ea1ab800733d7ce5":
            raise ValueError
        store=DocumentStore(5)
        info,owner=store.save(None,"sample.pdf",data,*process_upload("sample.pdf",data,db.settings))
        log.info("PDFCHECK started pages=%s",info.page_count)
        a=analyze(db.settings,store.get(info.document_id,owner))
        ev={e.id:e for e in a.evidence if e.verified}
        def cited(x,word,page):
            return any(i in ev and ev[i].page_number==page and word in ev[i].original_text.lower() for i in x.evidence_ids)
        def rule(word,value,op):
            return next((r for r in a.requirements if r.mandatory and r.operator==op and r.expected_value==value and cited(r,word,1)),None)
        cg=rule("cgpa",7.5,"gte")
        inc=rule("income",250000,"lte")
        checks=dict(live=not a.demo,title="bright horizons" in a.title.lower(),cgpa=bool(cg),income=bool(inc),
            deadline=any(str(d.date_value)=="2030-08-31" and cited(d,"2030",2) for d in a.deadlines),
            certificate=any(cited(d,"certificate",2) for d in a.required_documents),
            transcript=any(cited(d,"transcript",2) for d in a.required_documents),
            exclusion=any(cited(d,"combined",2) for d in a.hidden_conditions+a.requirements))
        if cg and inc:
            for label,g,i in [("boundary",7.5,250000),("low",7.4,250000),("high",8,250001)]:
                checks[label]=evaluate(a,{cg.field:g,inc.field:i}).overall_status
        log.info("PDFCHECK done verified=%d total=%d rules=%d questions=%d %s",len(ev),len(a.evidence),len(a.requirements),len(a.profile_questions),checks)
    except Exception as e:
        log.warning("PDFCHECK failed %s",type(e).__name__)
