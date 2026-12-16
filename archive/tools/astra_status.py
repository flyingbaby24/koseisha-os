"""Local read-only comparison of the private note migration results."""
import re
import tkinter as tk
from tkinter import ttk
import common as c
import editions as ed

def candidate(pool,n,private):
    folder=pool.parent/('astra-held' if private else 'astra')
    r=c.read_json(pool/'archive/content/articles'/(n+'.json'))
    if private:
        orig=c.read_json(folder/'english-checked.json',{})
        if orig.get('id')==n and orig.get('source_hash')==r['source_hash']:
            review=c.read_json(folder/'english-review.json',{})
            ready=review.get('source_hash')==r['source_hash'] and review.get('unresolved')==[]
            return '和訳対照済' if ready else '和訳確認中',len(orig['paragraphs'])+1,orig
    record=folder/'articles'/n
    for name in ['editorial','result']:
        d=c.read_json(record/(name+'.json'),{})
        if not d:continue
        if (d.get('source_hash')!=r['source_hash'] or d.get('id')!=n or
            ed.digest({k:v for k,v in d.items() if k!='digest'})!=d.get('digest')):
            return '原文・候補の再確認',0,{}
        label='全文対照済' if d['status']=='pass' else '再確認中' if name=='editorial' else '一次対照済'
        return label,len(d['units']),d
    count=sum(len(c.read_json(f,{}).get('units',{})) for f in record.glob('block-*.json'))
    return '一時停止' if (folder/'pause').exists() else '処理中' if record.is_dir() else '待機',count,{}

def open_astra(parent,pool):
    win=tk.Toplevel(parent)
    win.title('note 移行原稿  |  Astra 翻訳・原文対照')
    win.geometry('1010x610')
    info=tk.StringVar()
    ttk.Label(win,textvariable=info,padding=10).pack(anchor='w')
    held=c.read_json(pool.parent/'approved.json',{}).get('review_required',{})
    progress=c.read_json(pool/'progress-ja.json')
    frame=ttk.Frame(win)
    frame.pack(expand=True,fill='both')
    table=ttk.Treeview(frame,columns=['id','release','check','units','title'],show='headings')
    for k,s,w in zip(table['columns'],['記事ID','原文の扱い','Astra','訳文区間','原題'],[125,96,135,95,530]):
        table.heading(k,text=s)
        table.column(k,width=w)
    scroll=ttk.Scrollbar(frame,command=table.yview)
    table.configure(yscrollcommand=scroll.set)
    scroll.pack(side='right',fill='y')
    table.pack(expand=True,fill='both')
    def refresh():
        active=ed.manifest()
        total=done=ready=0
        for n,j in progress.items():
            if not re.fullmatch('n[0-9a-f]{6,20}',n):continue
            r=c.read_json(pool/'archive/content/articles'/(n+'.json'))
            same=active.get(n,{}).get('source_hash')==r['source_hash']
            label,count,data=candidate(pool,n,n in held)
            ready+=label in {'全文対照済','和訳対照済'}
            total+=j['units']
            done+=count
            values=(n,'公開保留' if n in held else '掲載対象' if same else '版を再確認',label,f"{count}/{j['units']}",r['title'])
            if table.exists(n):table.item(n,values=values)
            else:table.insert('','end',iid=n,values=values)
        info.set(f'Astra　訳文 {done:,} / {total:,}区間　全文対照済 {ready} / {len(progress)}件　公開保留 {len(held)}件　　ダブルクリックで原文と訳文を確認')
    def detail(*_):
        if not table.selection():return
        n=table.selection()[0]
        state,count,data=candidate(pool,n,n in held)
        r=c.read_json(pool/'archive/content/articles'/(n+'.json'))
        view=tk.Toplevel(win)
        view.title(n+'　'+state)
        text=tk.Text(view,wrap='word',padx=16,pady=16,font=('Yu Gothic UI',11))
        scroll=ttk.Scrollbar(view,command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right',fill='y')
        text.pack(expand=True,fill='both')
        text.tag_configure('en',foreground='#075c5a')
        text.tag_configure('warn',foreground='#8d3f05')
        if n in held:text.insert('end','公開保留　'+'　'.join(held[n])+'\n\n','warn')
        if 'paragraphs' in data:
            text.insert('end',data['title_ja']+'\n'+data['summary_ja']+'\n')
            text.insert('end',r['title']+'\n'+data['summary_en']+'\n\n','en')
            for x in data['paragraphs']:
                text.insert('end',x['ja']+'\n')
                text.insert('end',x['source']+'\n\n','en')
        elif data:
            import edition_direct as direct
            notes=dict(data.get('remaining',{}))
            for x in data.get('issues',[]):notes[str(x['index'])]=x['reason']
            for i,row in enumerate(direct.prepare(r)[1]):
                text.insert('end',row['source']+'\n')
                unit=data['units'].get(row['id'])
                value=data.get('display',{}).get(str(i)) or (direct.accept_shape(row,unit) if unit else '版の再確認が必要です')
                text.insert('end',value+'\n','en')
                if str(i) in notes:text.insert('end',notes[str(i)]+'\n','warn')
                text.insert('end','\n')
        else:
            import sanitize
            text.insert('end',r['title']+'\n\n'+sanitize.html_to_text(r['html']))
        text.configure(state='disabled')
    table.bind('<Double-1>',detail)
    bar=ttk.Frame(win,padding=8)
    bar.pack(fill='x')
    ttk.Button(bar,text='更新',command=refresh).pack(side='left')
    ttk.Label(bar,text='　この画面は閲覧専用です。対照が済んでも自動では公開されません。').pack(side='left')
    refresh()
