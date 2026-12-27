"""Exécute les nouveaux dialogues Tk (Xvfb possible) sans données utilisateur."""
import gc
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
import tkinter as tk

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from companion import companion as c


def main():
    def widgets(root):
        for child in root.winfo_children():
            yield child
            yield from widgets(child)
    root=tk.Tk();root.withdraw();errors=[]
    root.report_callback_exception=lambda *exc: (errors.append(exc[1]),root.destroy())
    def click(text, prepare=None):
        def action():
            btn=next((w for w in widgets(root) if getattr(w,"is_libreged_button",False) and w.cget('text')==text),None)
            if btn is None:
                root.after(100,action);return
            if prepare:prepare()
            btn.invoke()
        root.after(150,action)
    root.after(30000,lambda: (errors.append(RuntimeError('Délai dépassé')),root.destroy()))
    origin='https://ged.example.test:8765'
    with tempfile.TemporaryDirectory() as tmp, patch.object(c,'_config_root',return_value=Path(tmp)):
        with patch.object(c,'LANG','fr'):
            click('Cette fois')
            assert c._trust_dialog(root,origin,{'version':'0.5.3'})=='once'
            click('Annuler')
            assert c._trust_dialog(root,origin,{'version':'0.5.3'}) is None
            print('PASS: vrai dialogue FR, consentement ponctuel et annulation',flush=True)
        with patch.object(c,'LANG','en'):
            click('Remember')
            assert c._trust_dialog(root,origin,{'version':'0.5.3'})=='always'
            print('PASS: vrai dialogue EN, consentement mémorisable',flush=True)
        with patch.object(c,'LANG','fr'),patch.object(c,'configure_ca') as configure:
            def fill_certificate():
                entries=[w for w in widgets(root) if isinstance(w,tk.Entry)]
                assert len(entries)==2,len(entries)
                entries[0].insert(0,'/tmp/public-cert.pem');entries[1].insert(0,'ab'*32)
            click('Vérifier et enregistrer',fill_certificate)
            assert c._certificate_setup(root,origin)
            configure.assert_called_once_with(origin,Path('/tmp/public-cert.pem'),'ab'*32)
            print('PASS: vrai formulaire certificat et transmission de l’empreinte',flush=True)
        c.trust_origin(origin)
        with patch.object(c,'LANG','en'):
            def select_origin():
                listbox=next(w for w in widgets(root) if isinstance(w,tk.Listbox));listbox.selection_set(0)
                click('Yes')
                root.after(800,lambda: click('Close'))
            click('Remove',select_origin)
            c._settings(root)
            assert origin not in c.trusted_origins()
            print('PASS: vrais paramètres et retrait d’une bibliothèque',flush=True)
        for lang, close in [('fr','Fermer'), ('en','Close')]:
            with patch.object(c,'LANG',lang):
                def inspect_layout():
                    win=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel))
                    win.update_idletasks()
                    button=next(w for w in widgets(win) if getattr(w,"is_libreged_button",False) and w.cget('text')==close)
                    assert button.winfo_height() >= button.winfo_reqheight(), 'Close button clipped'
                    assert button.winfo_rooty()+button.winfo_height() <= win.winfo_rooty()+win.winfo_height()
                    next(w for w in widgets(win) if getattr(w,'is_libreged_button',False) and w.cget('text')=='English').invoke();win.update()
                    theme=next(w for w in widgets(win) if getattr(w,'is_libreged_button',False) and w.cget('text') in ('Sombre','Dark'))
                    assert theme.winfo_ismapped() and theme.winfo_height()>=theme.winfo_reqheight(), 'Theme button clipped'
                    assert theme.winfo_rooty()+theme.winfo_height()<=win.winfo_rooty()+win.winfo_height()
                    theme.invoke();win.update()
                    assert c._theme_preference()=='dark'
                    assert c._language_preference()=='en'
                    button.invoke()
                root.after(200,inspect_layout)
                c._settings(root)
                print('PASS: paramètres '+lang+', bouton entier et langue persistante',flush=True)
        # Mouse and keyboard dispatch, plus disabled-state guard (not just invoke()).
        w=tk.Toplevel(root); w.configure(bg=c.PALETTE['surface'])
        actions=[]
        button=c._button(w,'Action',lambda: actions.append('called'),primary=True)
        button.pack(); w.update(); button.focus_force(); w.update()
        button.event_generate('<ButtonPress-1>',x=15,y=15)
        button.event_generate('<ButtonRelease-1>',x=15,y=15); w.update()
        assert actions==['called'],actions
        button.event_generate('<KeyPress-space>'); w.update()
        assert actions==['called','called'],actions
        button.configure(state='disabled'); button.invoke()
        button.event_generate('<ButtonPress-1>',x=15,y=15)
        button.event_generate('<ButtonRelease-1>',x=15,y=15); w.update()
        assert actions==['called','called'],actions
        w.destroy()
        print('PASS: boutons arrondis, clic, clavier, état désactivé',flush=True)
        # Display the dark palette with real Tk widgets and verify theme persisted.
        original=dict(c.PALETTE)
        try:
            c.PALETTE.update(c.DARK_PALETTE)
            def inspect_dark():
                win=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel))
                assert win.cget('bg')==c.DARK_PALETTE['bg']
                btn=next(w for w in widgets(win) if getattr(w,'is_libreged_button',False) and w.cget('text')==c.tr('Fermer','Close'))
                assert btn.winfo_height()>=btn.winfo_reqheight()
                btn.invoke()
            root.after(200,inspect_dark); c._settings(root)
            print('PASS: affichage du thème sombre dans les paramètres',flush=True)
        finally: c.PALETTE.update(original)
    assert not errors,errors
    root.destroy();gc.collect()

if __name__=='__main__':main()
