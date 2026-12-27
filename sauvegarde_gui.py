"""Local-only backup assistant. Runs separately from the stopped GED engine."""
import locale
import json
import queue
import threading
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from companion import companion as ui
from runtime_profile import installed_data, load_profile
from sauvegarde import backup, restore, verify
from activation import active_data, backup_active, rollback_offline, read_pointer
from backup_crypto import is_encrypted, available, password_bytes


class BackupWindow:
    def __init__(self, window, data=None, lang=None):
        self.window=window; self.lang=lang or ('fr' if (locale.getlocale()[0] or '').lower().startswith('fr') else 'en')
        self.busy=False;self.results=queue.Queue();self.buttons=[];self.inputs=[]
        self.data=tk.StringVar(value=str(data or installed_data())); self.root=tk.StringVar(); self.archive=tk.StringVar();self.destination=tk.StringVar();self.encrypted=tk.BooleanVar(value=False);self.profile_encrypted=False
        self.status=tk.StringVar(value=self.tr('Prêt.','Ready.'))
        self.load_root()
        window.title(self.tr('LibreGED NG : Sauvegarde et restauration','LibreGED NG: Backup and restore'))
        window.configure(bg=ui.PALETTE['bg']); window.protocol('WM_DELETE_WINDOW',self.close)
        try:
            window._logo=tk.PhotoImage(data=ui.LOGO_PNG);window.iconphoto(True,window._logo)
        except tk.TclError:window._logo=None
        header=ui._card(window,padx=12,pady=(10,4))
        if window._logo:tk.Label(header,image=window._logo,bg=ui.PALETTE['surface']).pack(side='left',padx=8)
        titles=ui._panel(header);titles.pack(side='left',fill='x',expand=True)
        ui._label(titles,'LibreGED NG',bold=True,size=15).pack(fill='x')
        ui._label(titles,self.tr('Sauvegarde et restauration','Backup and restore'),color=ui.PALETTE['muted']).pack(fill='x')
        # Footer reserved before the scrollable body.
        footer=ui._panel(window,bg=ui.PALETTE['bg']);footer.pack(side='bottom',fill='x',padx=14,pady=8)
        self.close_btn=ui._button(footer,self.tr('Fermer','Close'),self.close);self.close_btn.pack(side='right')
        self.progress=ttk.Progressbar(footer,mode='indeterminate',length=100);self.progress.pack(side='right',padx=8)
        tk.Label(footer,textvariable=self.status,bg=ui.PALETTE['bg'],fg=ui.PALETTE['muted'],anchor='w',wraplength=365,justify='left').pack(side='left',fill='x',expand=True)
        scrollwrap=ui._panel(window,bg=ui.PALETTE['bg']);scrollwrap.pack(fill='both',expand=True,padx=12,pady=4)
        canvas=tk.Canvas(scrollwrap,bg=ui.PALETTE['bg'],highlightthickness=0,bd=0);canvas.pack(side='left',fill='both',expand=True)
        bar=ttk.Scrollbar(scrollwrap,orient='vertical',command=canvas.yview);bar.pack(side='right',fill='y');canvas.configure(yscrollcommand=bar.set)
        body=ui._panel(canvas,bg=ui.PALETTE['bg']);item=canvas.create_window(0,0,anchor='nw',window=body)
        body.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')));canvas.bind('<Configure>',lambda e:canvas.itemconfigure(item,width=e.width))
        window.bind('<MouseWheel>',lambda e:canvas.yview_scroll(-int(e.delta/120) or (-1 if e.delta>0 else 1),'units'))
        window.bind('<Button-4>',lambda e:canvas.yview_scroll(-1,'units'));window.bind('<Button-5>',lambda e:canvas.yview_scroll(1,'units'))
        first=ui._card(body,pady=4)
        ui._label(first,self.tr('Créer une sauvegarde','Create a backup'),bold=True,size=12).pack(fill='x',pady=4)
        ui._label(first,self.tr('Arrêtez LibreGED et fermez les documents ouverts avant de sauvegarder. Les archives non chiffrées contiennent des données privées : conservez-les dans un endroit protégé.','Stop LibreGED and close all open documents before backing up. Unencrypted archives contain private data: keep them in a protected location.'),color=ui.PALETTE['muted'],wrap=580).pack(fill='x',pady=3)
        self.field(first,self.tr('Dossier du profil de lancement LibreGED','LibreGED launch profile folder'),self.data,self.choose_data)
        self.field(first,self.tr('Bibliothèque documentaire','Document library'),self.root,lambda:self.choose_dir(self.root))
        encryption=tk.Checkbutton(first,text=self.tr('Chiffrer la sauvegarde (AES-256)','Encrypt backup (AES-256)'),variable=self.encrypted,bg=ui.PALETTE['surface'],fg=ui.PALETTE['text'] if 'text' in ui.PALETTE else ui.PALETTE['muted'],anchor='w');encryption.pack(fill='x',pady=3);self.inputs.append(encryption)
        if not available():ui._label(first,self.tr('Pour chiffrer, installez Python cryptography.','Install Python cryptography to encrypt backups.'),color=ui.PALETTE['muted']).pack(fill='x')
        backup_actions=ui._panel(first);backup_actions.pack(fill='x',pady=5)
        self.action(backup_actions,self.tr('Sauvegarder…','Back up…'),self.start_backup,True)
        second=ui._card(body,pady=4)
        ui._label(second,self.tr('Vérifier ou restaurer une sauvegarde','Verify or restore a backup'),bold=True,size=12).pack(fill='x',pady=4)
        ui._label(second,self.tr('La restauration crée deux nouveaux dossiers (Documents et data) dans un nouveau dossier de récupération. Aucun fichier existant ne sera écrasé.','Restore creates two new folders (Documents and data) in a new recovery folder. Existing files are never overwritten.'),color=ui.PALETTE['muted'],wrap=580).pack(fill='x',pady=3)
        self.field(second,self.tr('Archive ZIP ou chiffrée','ZIP or encrypted archive'),self.archive,self.choose_archive)
        self.field(second,self.tr('Nouveau dossier de récupération','New recovery folder'),self.destination,self.choose_destination)
        actions=ui._panel(second);actions.pack(fill='x',pady=5)
        self.action(actions,self.tr('Vérifier','Verify'),self.start_verify,False,'left')
        self.action(actions,self.tr('Restaurer','Restore'),self.start_restore,True,'right')
        previous=ui._card(body,pady=4)
        ui._label(previous,self.tr('Retour au profil précédent','Return to the previous profile'),bold=True,size=12).pack(fill='x',pady=4)
        ui._label(previous,self.tr('Après un basculement, arrêtez LibreGED et sélectionnez le profil de lancement ci-dessus. Ce retour ne supprime aucun document. Le prochain démarrage retrouvera les anciens comptes et réglages.','After switching, stop LibreGED and select the launch profile above. Returning deletes no documents. The next launch uses the previous accounts and settings.'),color=ui.PALETTE['muted'],wrap=580).pack(fill='x',pady=3)
        previous_actions=ui._panel(previous);previous_actions.pack(fill='x',pady=5)
        self.action(previous_actions,self.tr('Réactiver le profil précédent…','Reactivate previous profile…'),self.start_rollback)
        window.geometry('730x730');window.minsize(580,420);self.poll_id=window.after(100,self.poll)
        window.bind('<Destroy>',self.on_destroy,add='+')

    def tr(self,fr,en):return fr if self.lang=='fr' else en
    def field(self,parent,label,var,command):
        ui._label(parent,label,size=10,bold=True).pack(fill='x',pady=(7,2))
        row=ui._panel(parent);row.pack(fill='x')
        entry=ui._entry(row,textvariable=var);entry.pack(side='left',fill='x',expand=True,ipady=8,padx=(0,8));self.inputs.append(entry)
        b=ui._button(row,self.tr('Choisir…','Browse…'),command);b.pack(side='right');self.buttons.append(b)
    def action(self,parent,label,command,primary=False,side='right'):
        b=ui._button(parent,label,command,primary=primary);b.pack(side=side,padx=2,pady=2);self.buttons.append(b)
    def load_root(self):
        try:
            data=active_data(Path(self.data.get()).expanduser())
            profile=load_profile(data)
            self.root.set(profile['root'] if profile else '')
        except Exception:
            self.root.set('');self.profile_encrypted=False;self.encrypted.set(False);return
        try:
            cfg=json.loads((data/'backup-settings.json').read_text(encoding='utf-8'));self.profile_encrypted=cfg.get('encrypted') is True
        except (OSError,ValueError,TypeError,AttributeError):self.profile_encrypted=False
        self.encrypted.set(self.profile_encrypted)
    def choose_dir(self,var):
        selected=filedialog.askdirectory(parent=self.window,mustexist=True)
        if selected:var.set(selected)
    def choose_data(self):
        old=self.data.get();self.choose_dir(self.data)
        if self.data.get()!=old:self.load_root()
    def choose_archive(self):
        selected=filedialog.askopenfilename(parent=self.window,filetypes=[('LibreGED','*.zip *.lgbak'),('All files','*')])
        if selected:self.archive.set(selected)
    def choose_destination(self):
        parent=filedialog.askdirectory(parent=self.window,mustexist=True)
        if parent:self.destination.set(str(Path(parent)/('LibreGED-Restauration-'+datetime.now().strftime('%Y%m%d-%H%M%S'))))
    def required(self,*vars):
        if not all(v.get().strip() for v in vars):
            messagebox.showwarning('LibreGED',self.tr('Renseignez les emplacements nécessaires.','Please choose the required locations.'),parent=self.window);return False
        return True
    def start_backup(self):
        if self.busy or not self.required(self.root,self.data):return
        root,data=self.root.get(),self.data.get()
        password=None
        if self.profile_encrypted and not self.encrypted.get():
            if not messagebox.askyesno('LibreGED',self.tr('Ce profil utilise normalement le chiffrement. Créer une sauvegarde non chiffrée ?','This profile normally uses encryption. Create an unencrypted backup?'),parent=self.window):return
        if self.encrypted.get():
            if not available():
                messagebox.showerror('LibreGED',self.tr('Installez Python cryptography.','Install Python cryptography.'),parent=self.window);return
            password=self.ask_password()
            if password is None:return
            try:password_bytes(password,new=True)
            except ValueError as exc:messagebox.showerror('LibreGED',str(exc),parent=self.window);return
            if password!=self.ask_password(confirm=True):
                messagebox.showwarning('LibreGED',self.tr('Les mots de passe diffèrent.','Passwords differ.'),parent=self.window);return
        ext='.lgbak' if password is not None else '.zip'
        out=filedialog.asksaveasfilename(parent=self.window,defaultextension=ext,filetypes=[('LibreGED','*'+ext)],initialfile='LibreGED-'+datetime.now().strftime('%Y%m%d-%H%M%S')+ext)
        if out:self.run_job(lambda: str(backup_active(data,root,out,password=password)))
    def start_rollback(self):
        if self.busy or not self.required(self.data):return
        anchor=Path(self.data.get()).expanduser().resolve()
        try:
            pointer=read_pointer(anchor)
            if not pointer:raise ValueError(self.tr('Aucun basculement pour ce profil.','No previous switch for this profile.'))
        except Exception as exc:
            messagebox.showerror('LibreGED',str(exc),parent=self.window);return
        if not messagebox.askyesno('LibreGED',self.tr('Réactiver le profil précédent au prochain démarrage ? Fermez LibreGED sur tous les postes. Les documents actuels seront conservés, mais les anciens comptes, mots de passe et réglages seront réactivés.\n','Reactivate the previous profile on next launch? Close LibreGED on all devices. Current documents will be retained, but previous accounts, passwords and settings will be reactivated.\n')+pointer['previous'],parent=self.window):return
        self.run_job(lambda: self.tr('Profil précédent réactivé. Redémarrez LibreGED avec le lanceur habituel.\n','Previous profile reactivated. Restart LibreGED with the usual launcher.\n')+str(rollback_offline(anchor)),refresh=True)
    def ask_password(self,confirm=False):
        return simpledialog.askstring('LibreGED',self.tr('Confirmez le mot de passe :','Confirm password:') if confirm else self.tr('Mot de passe de sauvegarde :','Backup password:'),show='*',parent=self.window)
    def archive_password(self,archive):
        try:encrypted=is_encrypted(archive)
        except (OSError,ValueError) as exc:messagebox.showerror('LibreGED',str(exc),parent=self.window);return False,None
        if not encrypted:return True,None
        if not available():messagebox.showerror('LibreGED',self.tr('Installez Python cryptography.','Install Python cryptography.'),parent=self.window);return False,None
        password=self.ask_password();return password is not None,password
    def start_verify(self):
        if self.busy or not self.required(self.archive):return
        archive=self.archive.get();ok,password=self.archive_password(archive)
        if ok:self.run_job(lambda:self.tr('Archive vérifiée : ','Archive verified: ')+str(verify(archive,password=password))+self.tr(' entrées.',' entries.'))
    def start_restore(self):
        if self.busy or not self.required(self.archive,self.destination):return
        archive=self.archive.get();dest=Path(self.destination.get()).expanduser().resolve()
        if dest.exists():
            messagebox.showerror('LibreGED',self.tr('Choisissez un nouveau dossier qui n’existe pas encore.','Choose a new folder that does not exist.'),parent=self.window);return
        if not messagebox.askyesno('LibreGED',self.tr('Restaurer dans ce nouveau dossier ?\n','Restore into this new folder?\n')+str(dest),parent=self.window):return
        ok,password=self.archive_password(archive)
        if not ok:return
        def work():
            restore(archive,dest/'Documents',dest/'data',password=password)
            return self.tr('Restauration terminée. Dossier des données :\n','Restore complete. Data folder:\n')+str(dest/'data')+self.tr('\nEn mode réseau, vérifiez les paramètres TLS avant le démarrage.','\nFor network mode, verify TLS settings before starting.')
        self.run_job(work)
    def run_job(self,job,refresh=False):
        self.busy=True;self.refresh_after_job=refresh
        for w in self.buttons+self.inputs+[self.close_btn]:w.configure(state='disabled')
        self.status.set(self.tr('Opération en cours…','Working…'));self.progress.start(14)
        def worker():
            try:self.results.put((True,job()))
            except Exception as exc:self.results.put((False,str(exc)))
        threading.Thread(target=worker,daemon=False).start()
    def poll(self):
        try:ok,result=self.results.get_nowait()
        except queue.Empty:pass
        else:
            self.busy=False;self.progress.stop()
            for w in self.buttons+self.inputs+[self.close_btn]:w.configure(state='normal')
            if ok and self.refresh_after_job:self.load_root()
            self.status.set(self.tr('Terminé.','Done.') if ok else self.tr('Échec. Aucun écrasement effectué.','Failed. No existing files overwritten.'))
            (messagebox.showinfo if ok else messagebox.showerror)('LibreGED',result,parent=self.window)
        self.poll_id=self.window.after(100,self.poll)
    def on_destroy(self,event):
        if event.widget is self.window:
            try:self.window.after_cancel(self.poll_id)
            except tk.TclError:pass
    def close(self):
        if self.busy:messagebox.showwarning('LibreGED',self.tr('Une opération est en cours.','An operation is running.'),parent=self.window)
        else:self.window.destroy()


def run(data=None):
    root=tk.Tk();BackupWindow(root,data);root.mainloop()

if __name__=='__main__':run()
