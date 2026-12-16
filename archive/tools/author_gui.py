"""Desktop workspace for private composition and explicit publication."""
from pathlib import Path
import os
import sys
import tkinter as tk
from tkinter import filedialog as fd, messagebox as box, ttk
from concurrent.futures import ThreadPoolExecutor
import subprocess
import webbrowser
import author as a
import editions as ed
import common as c

class AuthorWindow:
    def __init__(self,parent):
        w=self.w=tk.Toplevel(parent)
        w.title('Knowledge Archive  |  直接登録・下書き・版管理')
        w.geometry('1110x735')
        w.minsize(875,580)
        self.executor=ThreadPoolExecutor(max_workers=1)
        self.busy=False
        self.id=None
        self.v=0
        self.files={}
        self.status=tk.StringVar()
        self.title=tk.StringVar()
        self.version=tk.StringVar()
        self.filter=tk.StringVar()
        def bar(parent):
            row=ttk.Frame(parent)
            row.pack(fill='x',pady=4)
            return row
        def button(row,text,cmd):
            ttk.Button(row,text=text,command=cmd).pack(side='left',padx=2)
        top=bar(w)
        for name,cmd in [('新規',self.clear),('ファイルを開く',self.open_file),('複数ファイルを一括登録',self.bulk),
                         ('非公開で保存',self.save),('保存版をプレビュー',self.preview),('処理再開',self.resume),
                         ('note候補と進捗',self.note_candidates)]:
            button(top,name,cmd)
        ttk.Label(w,text='保存時に体裁・要旨・分類と英訳候補の生成を開始します。公開対象の変更はこの端末の生成物に適用されます。',padding=(8,3)).pack(anchor='w')
        parts=ttk.Panedwindow(w,orient='horizontal')
        parts.pack(expand=True,fill='both',padx=8)
        left=ttk.Frame(parts)
        right=ttk.Frame(parts,padding=(10,0))
        parts.add(left,weight=2)
        parts.add(right,weight=5)
        ttk.Label(left,text='直接登録の記事を検索').pack(anchor='w')
        ttk.Entry(left,textvariable=self.filter).pack(fill='x',pady=4)
        self.table=ttk.Treeview(left,columns=('state','name'),show='headings',selectmode='browse')
        for key,label,width in [('state','状態',95),('name','題名',215)]:
            self.table.heading(key,text=label)
            self.table.column(key,width=width)
        self.table.pack(fill='both',expand=True)
        self.table.bind('<Double-1>',lambda e:self.open_selected())
        self.filter.trace_add('write',lambda *args:self.refresh())
        b=bar(left)
        button(b,'開く',self.open_selected)
        button(b,'一覧更新',self.refresh)
        b=bar(right)
        ttk.Label(b,text='題名　').pack(side='left')
        ttk.Entry(b,textvariable=self.title).pack(expand=True,fill='x',side='left')
        b=bar(right)
        self.identity=ttk.Label(b,text='未登録')
        self.identity.pack(side='left')
        self.history=ttk.Combobox(b,textvariable=self.version,width=6,state='readonly')
        self.history.pack(side='left',padx=4)
        button(b,'この版を読み込む',self.load_version)
        ttk.Label(right,text='Markdown本文　Ctrl+V で貼り付け。題名が空欄のときは先頭の # 見出しを使用します。').pack(anchor='w')
        mid=ttk.Frame(right)
        mid.pack(fill='both',expand=True)
        self.text=tk.Text(mid,undo=True,wrap='word',padx=12,pady=10,font=('Yu Gothic UI',11))
        scroll=ttk.Scrollbar(mid,command=self.text.yview)
        scroll.pack(side='right',fill='y')
        self.text.configure(yscrollcommand=scroll.set)
        self.text.pack(fill='both',expand=True)
        self.list=tk.Listbox(right,height=3,exportselection=False)
        self.list.pack(fill='x',pady=(6,0))
        b=bar(right)
        button(b,'添付を追加',self.add)
        button(b,'本文に挿入',self.insert)
        button(b,'添付を外す',self.remove)
        button(b,'処理結果',self.analysis)
        b=bar(right)
        button(b,'公開対象に反映',lambda:self.publish(True))
        button(b,'公開対象から外す',lambda:self.publish(False))
        ttk.Label(w,textvariable=self.status,padding=8,wraplength=970).pack(fill='x')
        w.protocol('WM_DELETE_WINDOW',self.close)
        self.set_editor('','')
        self.refresh()

    def run(self,fn,done):
        if self.busy:return
        self.busy=True
        self.status.set('処理中です。完了するまでお待ちください。')
        task=self.executor.submit(fn)
        def poll():
            if not task.done():return self.w.after(180,poll)
            self.busy=False
            try:done(task.result())
            except (Exception,SystemExit) as e:
                self.status.set('処理を完了できませんでした')
                box.showerror('登録・変更エラー',str(e),parent=self.w)
        self.w.after(180,poll)

    def snapshot(self):
        return self.title.get(),self.text.get('1.0','end-1c'),tuple(self.files.items())

    def can_leave(self):
        return not self.busy and (self.snapshot()==self.original or box.askyesno('未保存','未保存の編集を破棄しますか？',parent=self.w))

    def close(self):
        if self.can_leave():
            self.executor.shutdown(wait=False)
            self.w.destroy()

    def set_editor(self,title,body,n=None,v=0,files=None):
        self.id=n
        self.v=v
        self.files=files or {}
        self.title.set(title)
        self.identity.configure(text=(n or '新規・非公開')+'　版')
        self.history.configure(values=a.versions(n) if n else [])
        self.version.set(str(v) if n else '')
        self.text.delete('1.0','end')
        self.text.insert('1.0',body)
        self.text.edit_reset()
        self.show_files()
        self.original=self.snapshot()
        self.status.set('以前の版を保存すると新版として追加されます。既存の版は残ります。')

    def clear(self):
        if self.can_leave():self.set_editor('','')

    def open_file(self):
        if not self.can_leave():return
        f=fd.askopenfilename(parent=self.w,filetypes=[('Markdown','*.md *.markdown *.txt')])
        if f:
            path=Path(f)
            self.set_editor(*a.split_title(path.read_text('utf-8-sig'),path.stem))
            self.original=None

    def refresh(self):
        self.table.delete(*self.table.get_children())
        active=ed.manifest()
        for d in a.store().glob('j*'):
            n=d.name
            if not a.ID.fullmatch(n) or not a.versions(n):continue
            data=a.revision(n)
            title=data['record']['title']
            if self.filter.get().casefold() not in (title+n).casefold():continue
            label='非公開' if n not in active else '公開対象' if active[n]['source_hash']==data['record']['source_hash'] else '旧版が対象'
            self.table.insert('','end',iid=n,values=(label,title))

    def open_selected(self):
        if self.table.selection() and self.can_leave():self.load(self.table.selection()[0])

    def load_version(self):
        if self.id and self.version.get() and self.can_leave():self.load(self.id,int(self.version.get()))

    def load(self,n,v=None):
        d=a.revision(n,v)
        v=d['version']
        self.set_editor(d['record']['title'],d['markdown'],n,v,
            {name:a.folder(n)/str(v)/'files'/key for name,key in d['record']['attachments'].items()})
        self.latest=max(a.versions(n))
        self.status.set(c.read_json(a.folder(n)/str(v)/'job.json',{}).get('status','保存済み'))

    def show_files(self):
        self.list.delete(0,'end')
        for name in self.files:self.list.insert('end',name)

    def add(self):
        for f in fd.askopenfilenames(parent=self.w):
            name=Path(f).name
            if name in self.files and not box.askyesno('添付','同名の添付を置き換えますか？',parent=self.w):continue
            self.files[name]=Path(f)
        self.show_files()

    def remove(self):
        if self.list.curselection():
            self.files.pop(self.list.get(self.list.curselection()[0]))
            self.show_files()

    def insert(self):
        if self.list.curselection():
            from urllib.parse import quote
            name=self.list.get(self.list.curselection()[0])
            self.text.insert('insert',('!' if Path(name).suffix.lower() in a.IMAGES else '')+'['+name+'](attachment:'+quote(name)+')')

    def saved(self):
        if not self.id or self.snapshot()!=self.original:
            self.status.set('先に非公開で保存してください。')
            return False
        return True

    def consent(self, count=1):
        return box.askyesno('Astra で翻訳・原文対照',f'今回の{count}件の題名と本文をChatGPTログインのAstraに送信しますか？\n添付ファイル本体は送りません。公開は別の操作です。\n「いいえ」でも非公開で保存し、日本語要旨と分類を作成します。',default='no',parent=self.w)

    def save(self):
        fields=self.snapshot()
        send=self.consent()
        n=self.id
        expected=self.latest if n else None
        def process():
            key,v=a.save(*fields,n=n,expected=expected)
            a.enqueue(key,v,astra=send)
            return key,v
        def done(value):
            self.refresh()
            if self.snapshot()==fields:self.load(*value)
            else:
                self.id,self.latest=value
                self.status.set('保存中の追加入力は未保存です。もう一度保存してください。')
        self.run(process,done)

    def bulk(self):
        paths=fd.askopenfilenames(parent=self.w,filetypes=[('Markdown','*.md *.markdown *.txt')])
        if not paths:return
        send=self.consent(len(paths))
        def process():
            errors=[]
            for name in paths:
                f=Path(name)
                try:
                    n,v=a.save(*a.split_title(f.read_text('utf-8-sig'),f.stem))
                    a.enqueue(n,v,astra=send,launch_now=False)
                except Exception as exc:errors.append(f.name+' '+str(exc))
            if len(errors)<len(paths):a.launch()
            return errors
        def done(errors):
            self.refresh()
            self.status.set(f'{len(paths)-len(errors)}件を非公開で登録。エラー {len(errors)}件')
            if errors:box.showwarning('未登録','\n'.join(errors),parent=self.w)
        self.run(process,done)

    def preview(self):
        if self.saved():webbrowser.open(a.preview(self.id,self.v).as_uri())

    def resume(self):
        if self.saved():a.enqueue(self.id,self.v,astra=self.consent());self.status.set('処理待ちに追加しました。')

    def analysis(self):
        if not self.saved():return
        path=a.folder(self.id)/str(self.v)
        status=c.read_json(path/'job.json',{}).get('status','未処理')
        info=c.read_json(path/'analysis.json',{})
        ab=c.read_json(path/'processing/abstracts'/(self.id+'.json'),{}).get('candidate') or {}
        box.showinfo('処理結果',status+'\n'+' / '.join(x['id'] for x in info.get('topics',[])+info.get('concepts',[]))+
          '\n\n'+'\n'.join(x['text'] for x in info.get('summary',[]))+'\n\n'+ab.get('title','')+'\n'+'\n'.join(ab.get('passages',[])),parent=self.w)

    def publish(self,public):
        if not self.saved():return
        n,v=self.id,self.v
        digest=a.revision(n,v)['digest']
        action='本文・添付の権利と個人情報を確認し、この版を公開対象に反映' if public else '公開対象から記事と派生版を取り下げ'
        if not box.askyesno('Owner確認',f'{self.title.get()}\n{n}  第{v}版\n{action}ますか？\n公開用ファイルを再生成します。本番昇格は別操作です。',parent=self.w):return
        def done(_):
            self.refresh()
            self.status.set('公開対象を変更しました。StagingとOwner承認を経て本番に反映してください。')
        self.run(lambda:a.change(n,v,digest,public),done)

    def note_candidates(self):
        from candidate_status import open_status
        open_status(self.w)
