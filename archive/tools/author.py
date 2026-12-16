"""Private, immutable Markdown revisions. Only a confirmed revision crosses into the public manifest."""
from pathlib import Path
import datetime as dt
import html
import json
import base64
import os
import re
import shutil
import subprocess
import sys
import uuid
from urllib.parse import unquote
import common as c
import editions as ed
import note_import as ni
import sanitize

ID = re.compile(r'j[0-9a-f]{32}')
TYPES = {'.png','.jpg','.jpeg','.webp','.gif','.pdf','.docx','.xlsx','.pptx','.txt','.csv'}
IMAGES = {'.png','.jpg','.jpeg','.webp','.gif'}

def store():
    home = c.private_dir(c.imports_dir()).resolve() / 'author'
    if c.REPO.resolve() in home.parents or any((p/'.git').exists() for p in [home,*home.parents]):
        raise ValueError('執筆データはGit管理外の保管庫に置いてください')
    return home

def folder(n):
    if not ID.fullmatch(n):
        raise ValueError('独自記事IDが不正です')
    path=store()/n
    if os.name=='nt' and len(str(path))>160 and not str(path).startswith('\\\\'):
        path=Path('\\\\?\\'+str(path))
    return path

def versions(n):
    return sorted(int(f.name) for f in folder(n).glob('[0-9]*') if (f/'version.json').is_file() and f.name.isdigit())

def revision(n, version=None):
    v = int(version) if version else max(versions(n))
    f = folder(n)/str(v)
    data=c.read_json(f/'version.json')
    if not data or data['record']['id']!=n or data['version']!=v:
        raise ValueError('保存版が見つかりません')
    if data['digest']!=ed.digest({k:x for k,x in data.items() if k!='digest'}):
        raise ValueError('保存版の整合性を確認できません')
    return data

def render(md):
    runtime=Path(os.environ.get('JINN_MARKDOWN_DIR',store().parent/'markdown-runtime')).resolve()
    proc=subprocess.run(['node',str(Path(__file__).parent/'markdown/render.mjs'),str(runtime)],
        input=json.dumps({'markdown':md}).encode(),capture_output=True,timeout=120,
        creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if proc.returncode:
        raise ValueError('Markdown描画に失敗しました\n'+proc.stderr.decode('utf8','replace')[:700])
    result=json.loads(proc.stdout)
    return result['html'],{k:base64.b64decode(v,validate=True) for k,v in result['files'].items()}

def split_title(md, fallback=''):
    found=re.match(r'^\s*#\s+([^\r\n]+)(?:\r?\n|$)',md)
    return (found[1].strip(),md[found.end():]) if found else (fallback,md)

def now():
    utc=dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    return utc.strftime('%Y-%m-%dT%H:%M:%SZ'),utc.astimezone(dt.timezone(dt.timedelta(hours=9))).isoformat()

def save(title,markdown,attachments=(),n=None,expected=None):
    n=n or 'j'+uuid.uuid4().hex
    dest=folder(n)
    title=title.strip()
    if not title:
        title,markdown=split_title(markdown)
    if not title or not markdown.strip():
        raise ValueError('題名とMarkdown本文を入力してください')
    if len(markdown)>2000000:
        raise ValueError('本文は200万文字以内です')
    markup,assets=render(markdown)
    names={}
    for name,path in attachments:
        suffix=Path(name).suffix.lower()
        if Path(name).name!=name or suffix not in TYPES or name in names:
            raise ValueError('添付名の重複または未対応形式です。'+name)
        if Path(path).stat().st_size>40*1024*1024:
            raise ValueError('添付は1点40MB以内です')
        b=Path(path).read_bytes()
        key=c.sha256_bytes(b)+suffix
        assets[key]=b
        names[name]=key
    def replace(m):
        name=unquote(html.unescape(m[2]))
        if name.startswith('attachment:'):name=name[11:]
        if name.startswith('./'):name=name[2:]
        if name in names:
            key=names[name]
            if m[1]=='src' and Path(key).suffix not in IMAGES:
                raise ValueError('画像用の添付ではありません。'+name)
            return m[1]+'="'+('/assets/' if m[1]=='src' else 'archive-media:')+key+'"'
        if m[1]=='src' and name.startswith('/assets/') and name[8:] in assets:return m[0]
        if m[1]=='href' and re.match(r'^(?:https?://|mailto:|#)',name,re.I):return m[0]
        raise ValueError('参照先の添付を追加するか、完全なURLを入力してください。'+name)
    markup=re.sub(r'\b(src|href)="([^"]*)"',replace,markup)
    if names:
        markup+='<h2>添付資料</h2><ul>'+''.join('<li><a href="archive-media:'+key+'">'+html.escape(name)+'</a></li>' for name,key in names.items())+'</ul>'
    # Allow only opaque, content-addressed local filenames in downloadable links.
    markup=markup.replace('href="archive-media:', 'href="/__local_attachment__/')
    clean=sanitize.sanitize(markup)
    if not clean['text_preserved'] or not (clean['text'].strip() or clean['images']):
        raise ValueError('本文を安全に変換できませんでした')
    clean['html']=clean['html'].replace('href="/__local_attachment__/', 'href="archive-media:')
    if any(k.startswith('url:') for k in clean['removed']):raise ValueError('安全でないリンクです')
    hashes={name:c.sha256_bytes(b) for name,b in assets.items()}
    digest=ed.digest([title,markdown,names,clean['html'],hashes])
    with c.import_lock(store()/'author.lock'):
        current=max(versions(n),default=0)
        if current!=(expected or 0):raise ValueError('別の版が保存されました。最新の版を開いてください')
        if current and revision(n)['record']['source_hash']==digest:return n,current
        first=revision(n,1)['record'] if current else {}
        stamp,local=now()
        data=dict(id=n,title=title,source_url=c.config()['site_base']+'archive/articles/'+n+'/',
                  published=first.get('published',stamp),published_local=first.get('published_local',local),
                  modified=stamp,modified_local=local,access_basis='private_candidate',source_hash=digest,clean=clean)
        r=ni.article_record(data)
        r.update(managed='markdown',images=sorted(hashes),attachments=names)
        r['links']=[a.replace('/__local_attachment__/','archive-media:') for a in r['links']]
        version=current+1
        tmp=dest/('.s'+uuid.uuid4().hex[:6])
        (tmp/'files').mkdir(parents=True)
        for filename,blob in assets.items():
            if not re.fullmatch(r'[0-9a-f]{64}\.[a-z0-9]+',filename):raise ValueError('Invalid media name')
            (tmp/'files'/filename).write_bytes(blob)
        payload=dict(record=r,markdown=markdown,version=version,hashes=hashes)
        payload['digest']=ed.digest(payload)
        ed.atomic(tmp/'version.json',payload)
        tmp.rename(dest/str(version))
        return n,version

def preview(n,v):
    r=revision(n,v)['record']
    f=folder(n)/str(v)/'preview.html'
    content=r['html'].replace('archive-media:','files/')
    c.write_text(f,'<!doctype html><meta charset="utf-8"><meta name="robots" content="noindex"><meta http-equiv="Content-Security-Policy" content="default-src \'none\';style-src \'unsafe-inline\';img-src \'self\' file:"><style>body{max-width:850px;margin:3em auto;padding:1em;line-height:1.8;font:18px/1.85 sans-serif}td,th{border:1px solid #aaa;padding:.4em}table{border-collapse:collapse}img{max-width:100%;vertical-align:middle}pre{white-space:pre-wrap}</style><h1>'+html.escape(r['title'])+'</h1>'+content)
    return f

def launch():
    root=store()
    root.mkdir(exist_ok=True,parents=True)
    with (root/'worker.log').open('ab') as f:
        return subprocess.Popen([sys.executable,'-B','-X','utf8',str(Path(__file__).with_name('author_worker.py'))],
            stdin=subprocess.DEVNULL,stdout=f,stderr=f,cwd=c.REPO,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)).pid

def enqueue(n,v,astra=False,launch_now=True):
    rev=revision(n,v)
    ed.atomic(folder(n)/str(v)/'job.json',dict(status='待機',digest=rev['digest'],astra=astra))
    if launch_now:return launch()

def attach_public_cache(n,v):
    rev=revision(n,v)
    area=folder(n)/str(v)/'processing'
    for name in ['direct','abstracts']:
        src=area/name/(n+'.json')
        if src.is_file():
            current=c.read_json(src)
            dst=ed.CACHE/name/src.name
            old=c.read_json(dst,{})
            if old.get('source_hash',old.get('hash'))!=rev['record']['source_hash']:
                ed.atomic(dst,current)

def change(n,v,expected,public,build=None):
    """Called after an explicit GUI confirmation bound to the selected version."""
    import manage_import
    private=c.private_dir(c.imports_dir())
    build=build or (lambda:manage_import.build(shutil.which('node') or 'node'))
    with c.import_lock(), c.import_lock(store()/'author.lock'):
        rev=revision(n,v)
        if rev['digest']!=expected or v!=max(versions(n)):raise ValueError('最新の版を確認してください')
        r=dict(rev['record'])
        manifest=c.read_json(c.CONTENT/'manifest.json')
        entries=manifest['articles']
        existing=entries.get(n)
        if existing and existing.get('managed')!='markdown':raise ValueError('既存IDとは統合できません')
        if not public and not existing:return
        if public and existing and existing['source_hash']==r['source_hash']:return
        old=ed.article(n) if existing else {}
        sources=folder(n)/str(v)/'files'
        for name,h in rev['hashes'].items():
            if public and (c.sha256_file(sources/name)!=h or ((c.MEDIA/name).exists() and c.sha256_file(c.MEDIA/name)!=h)):
                raise ValueError('添付資料のハッシュが一致しません')
        used={f for k in entries if k!=n for f in c.read_json(c.ARTICLES/(k+'.json'))['images']}
        wanted=set(r['images']) if public else set()
        drop=set(old.get('images',[]))-used-wanted
        add=[f for f in wanted if not (c.MEDIA/f).exists()]
        stamp=ni.now_stamp()
        backup=ni.snapshot(dict(updated=[n],remove=[],media_add=add,media_remove=sorted(drop),media_update=[],
                                summary=dict(zip_sha256=manifest.get('source',{}).get('zip_sha256',''))),private,stamp)
        selection=c.META/'edition-extracts.json'
        oldsel=c.read_json(selection,{})
        ed.atomic(backup/'extracts.json',oldsel)
        prior=c.read_json(c.META/'classification.json',{})
        try:
            if existing:
                for name in ['editions','copyedits','direct-english','direct-english/published','english-abstracts']:
                    (c.CONTENT/name/(n+'.json')).unlink(missing_ok=True)
                path=c.CONTENT/'edition-relations.json'
                links=c.read_json(path,{})
                if links:
                    links['edges']=[e for e in links['edges'] if n not in (e['source'],e['target'])]
                    ed.atomic(path,links)
            selected={k:x for k,x in oldsel.items() if k!=n}
            if public:
                info=c.read_json(folder(n)/str(v)/'analysis.json',{})
                if info.get('selection',{}).get('hash')==r['source_hash']:selected[n]=info['selection']
                first=old or c.read_json(folder(n)/'first.json',{})
                if not first:
                    when,local=now()
                    first=dict(published=when,published_local=local)
                r.update(access_basis='approved_by_owner',published=first['published'],published_local=first['published_local'])
                if r['modified']<r['published']:r.update(modified=r['published'],modified_local=r['published_local'])
                entries[n]={k:r[k] for k in ('source_hash','published','modified','managed','access_basis')}
                entries[n]['revision']=v
                c.MEDIA.mkdir(exist_ok=True,parents=True)
                for filename in add:shutil.copyfile(sources/filename,c.MEDIA/filename)
                ed.atomic(c.ARTICLES/(n+'.json'),r)
            else:
                entries.pop(n)
                (c.ARTICLES/(n+'.json')).unlink()
            ed.atomic(selection,selected)
            for name in drop:(c.MEDIA/name).unlink()
            ed.atomic(c.CONTENT/'manifest.json',manifest)
            build()
            if not public and any((c.OUT/d/n).exists() for d in ('articles','en/articles','en/summaries')):
                raise ValueError('取り下げ後も記事が残っています')
            if public:
                ed.atomic(folder(n)/'first.json',{k:r[k] for k in ('published','published_local')})
                attach_public_cache(n,v)
            ed.atomic(folder(n)/'events'/(stamp+'.json'),dict(public=public,version=v,digest=expected))
        except (Exception,SystemExit):
            ni.rollback(private,stamp)
            ed.atomic(selection,oldsel)
            ed.atomic(c.META/'classification.json',prior)
            build()
            raise
