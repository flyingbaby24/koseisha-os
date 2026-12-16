"""Private candidate status. Copy only exact, unmodified matching drafts into the review queue."""
import sys
import subprocess
import re
import tkinter as tk
from tkinter import ttk,messagebox
import common as c
import editions as ed

def find():
    vault=c.private_dir(c.imports_dir()).resolve()
    paths=sorted(vault.glob('phase3-*/candidates'),key=lambda p:p.stat().st_mtime,reverse=True)
    return next((p for p in paths if p.resolve().is_relative_to(vault)
                 and c.read_json(p/'archive/content/manifest.json',{}).get('private_only')),None)

def sync(pool):
    source=pool/'_archive_private/edition-work'
    copy=0
    manifest=ed.manifest()
    for n,j in c.read_json(pool/'archive/content/manifest.json')['articles'].items():
        if not re.fullmatch('n[0-9a-f]{6,20}',n) or manifest.get(n,{}).get('source_hash')!=j['source_hash']:continue
        for stream in ('abstracts','direct'):
            file=source/stream/(n+'.json')
            dest=ed.CACHE/stream/file.name
            if not file.exists() or dest.exists():continue
            candidate=c.read_json(file)
            if candidate.get('hash',candidate.get('source_hash'))!=j['source_hash']:continue
            if stream=='direct' and any(u['state'] in {'pending','structure','translated','fixed'} for u in candidate['units'].values()):continue
            with c.import_lock(dest.with_suffix('.lock')):
                if not dest.exists():
                    ed.atomic(dest,candidate)
                    copy+=1
    return copy

def open_status(parent):
    pool=find()
    if not pool:
        messagebox.showinfo('note候補','非公開の候補が見つかりません。',parent=parent)
        return
    if (pool.parent/'astra/events.jsonl').is_file():
        from astra_status import open_astra
        return open_astra(parent,pool)
    area=pool/'_archive_private/edition-work'
    root=tk.Toplevel(parent)
    root.title('note 差分の翻訳・確認状況')
    root.geometry('990x620')
    text=tk.StringVar()
    ttk.Label(root,textvariable=text,padding=10).pack(anchor='w')
    table=ttk.Treeview(root,columns=['id','state','abstract','full','title'],show='headings')
    for key,title,width in zip(table['columns'],['記事ID','掲載','英語要旨','全文区間','原題'],[125,100,110,110,510]):
        table.heading(key,text=title)
        table.column(key,width=width)
    table.pack(expand=True,fill='both')
    def refresh():
        manifest=ed.manifest()
        state=c.read_json(area/'queue/progress.json',{})
        totals=done=ab=0
        table.delete(*table.get_children())
        for n,j in c.read_json(pool/'progress-ja.json',{}).items():
            if not re.fullmatch('n[0-9a-f]{6,20}',n):continue
            r=c.read_json(pool/'archive/content/articles'/(n+'.json'))
            match=manifest.get(n,{}).get('source_hash')==r['source_hash']
            a=c.read_json(area/'abstracts'/(n+'.json'),{})
            u=c.read_json(area/'direct'/(n+'.json'),{}).get('units',{})
            count=sum(bool(x.get('en')) for x in u.values())
            totals+=j['units']
            done+=count
            ab+=bool(a.get('candidate'))
            article='公開対象' if match else '非公開'
            label={'review':'要確認','machine':'機械照合済'}.get(a.get('status'),'待機')
            if match and (c.CONTENT/'english-abstracts'/(n+'.json')).is_file():label='確認済'
            table.insert('','end',iid=n,values=(n,article,label,f"{count}/{j['units']}",r['title']))
        text.set(f"非公開処理  {state.get('status','待機')}　要旨候補 {ab}件　英訳候補 {done:,} / {totals:,}区間　ダブルクリックで原文を表示")
    def detail(*_):
        if not table.selection():return
        n=table.selection()[0]
        import sanitize
        f=c.read_json(pool/'archive/content/articles'/(n+'.json'))
        issues=c.read_json(pool.parent/'approved.json',{}).get('review_required',{})
        win=tk.Toplevel(root)
        win.title(n)
        body=tk.Text(win,wrap='word',font=('Yu Gothic UI',11))
        body.pack(expand=True,fill='both')
        body.insert('1.0',f['title']+'\n\n'+' '.join(issues.get(n,[]))+'\n\n'+sanitize.html_to_text(f['html']))
        body.configure(state='disabled')
    table.bind('<Double-1>',detail)
    def retrieve():
        count=sync(pool)
        messagebox.showinfo('候補の同期',f'{count}件の候補ファイルを追加しました。整理・翻訳管理で対照してください。',parent=root)
    def resume():
        with (pool/'worker.log').open('ab') as f:
            subprocess.Popen([sys.executable,'-B','-X','utf8','-u','candidate_worker.py'],cwd=pool,
                             stdout=f,stderr=f,stdin=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    row=ttk.Frame(root)
    row.pack(fill='x',pady=8)
    for label,cmd in [('更新',refresh),('掲載対象の候補を対照画面に取り込む',retrieve),
                      ('中断',lambda:(area/'queue/pause').touch()),('再開',resume)]:
        ttk.Button(row,text=label,command=cmd).pack(side='left',padx=6)
    refresh()
