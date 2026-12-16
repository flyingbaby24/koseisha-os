"""Run the existing candidate generators against one private revision per process."""
from pathlib import Path
import os
import subprocess
import sys
import time
import traceback
import author
import common as c
import editions as ed

def worker(n,v,embed=False):
    r=author.revision(n,v)['record']
    dest=author.folder(n)/str(v)
    area=dest/'processing'
    # Only this subprocess sees this one-record input. Never point a site builder here.
    public=c.CONTENT
    meta=c.META
    if os.name=='nt' and not str(area).startswith('\\\\'):
        area=Path('\\\\?\\'+str(area.resolve()))
    ed.CACHE=area
    c.CONTENT=area/'content'
    c.ARTICLES=c.CONTENT/'articles'
    ed.atomic(c.CONTENT/'edition-glossary.json',c.read_json(public/'edition-glossary.json',{}))
    ed.atomic(c.ARTICLES/(n+'.json'),r)
    ed.atomic(c.CONTENT/'manifest.json',dict(private_only=True,articles={n:{k:r[k] for k in ['source_hash','access_basis']}}))
    import edition_tracks as tr,edition_direct as direct,edition_abstracts as ab
    import analyze,sanitize
    tr.SELECTION=area/'extracts.json'
    if embed:
        from edition_relations import analyze as vectors
        encoder=Path(os.environ.get('JINN_ENCODER','D:/AI/Shared/Models/Embedding/paraphrase-multilingual-MiniLM-L12-v2-onnx'))
        vectors([n],encoder,prepare=True)
        tr.select_extracts([n],area/'embedding')
        return
    r['text']=sanitize.html_to_text(r['html'])
    tags=analyze.analyze([r],c.read_json(meta/'taxonomy.json'),{},[],{})
    kind,rows,_,_=direct.prepare(r)
    info=dict(topics=tags['topics'][n],concepts=tags['concepts'][n],genre=kind)
    py=Path(os.environ.get('JINN_EMBED_PYTHON','D:/AI/JinnHarness/backend/.venv/Scripts/python.exe'))
    if py.exists():
        subprocess.run([py,'-B','-X','utf8',__file__,n,str(v),'embed'],check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    selection=c.read_json(tr.SELECTION,{}).get(n)
    if selection:info['selection']=selection
    info['summary']=tr.summary(r,kind,selection,rows)
    ed.atomic(dest/'analysis.json',info)
    progress={n:dict(hash=r['source_hash'],genre=kind,summary=info['summary'])}
    if not info['summary']:raise ValueError('日本語の要旨に使える本文がありません')
    from edition_gui import ensure_ollama
    ensure_ollama()
    ab.generate([r],progress)
    ab.validate([r],progress)
    result=direct.run(n,candidate_only=True)
    ed.atomic(dest/'job.json',dict(status='要確認' if result=='review' else '対照済・承認待ち',
             full=result,abstract=ab.read(r,progress)['status']))
    # A source may have been published while translation was running.
    with c.import_lock():
        actual=c.read_json(public/'manifest.json',{}).get('articles',{}).get(n,{})
        if actual.get('source_hash')==r['source_hash']:
            ed.CACHE=c.REPO/'_archive_private/edition-work'
            author.attach_public_cache(n,v)

def drain():
    root=author.store()
    try:
        with c.import_lock(root/'processor.lock'):
            while True:
                pending=[]
                for d in root.glob('j*'):
                    if not author.ID.fullmatch(d.name):continue
                    ids=author.versions(d.name)
                    if not ids:continue
                    path=d/str(ids[-1])/'job.json'
                    if c.read_json(path,{}).get('status') in {'待機','処理中'}:
                        pending.append((d.name,ids[-1],path))
                if not pending:return
                for n,v,path in pending:
                    ed.atomic(path,dict(status='処理中',start=time.time()))
                    try:
                        subprocess.run([sys.executable,'-B','-X','utf8',__file__,n,str(v)],check=True,
                                       creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                    except Exception:
                        traceback.print_exc()
                        ed.atomic(path,dict(status='エラー・再開可'))
    except SystemExit:
        # The active worker re-scans for newly queued revisions after each pass.
        return

if __name__=='__main__':
    if len(sys.argv)==1:drain()
    else:worker(sys.argv[1],int(sys.argv[2]),len(sys.argv)>3)
