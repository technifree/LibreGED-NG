import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import tempfile
import tkinter as tk
import logging
import time
from unittest.mock import patch
from storage import Store
from runtime_profile import save_profile
from sauvegarde_gui import BackupWindow
from backup_crypto import available, is_encrypted
from activation import commit_pointer,active_data

with tempfile.TemporaryDirectory() as work:
    b=Path(work);docs=b/'docs';data=b/'data';out=b/'backup.zip'
    store=Store(docs,data,logging.getLogger('gui'));(docs/'example.txt').write_text('Test');save_profile(data,docs,{'mode':'local'})
    root=tk.Tk();gui=BackupWindow(root,data,lang='fr');root.update();assert gui.root.get()==str(docs)
    def finish():
        end=time.monotonic()+15
        while gui.busy and time.monotonic()<end:root.update();time.sleep(.03)
        assert not gui.busy
    with patch('sauvegarde_gui.messagebox.showinfo'),patch('sauvegarde_gui.messagebox.showerror') as error,patch('sauvegarde_gui.filedialog.asksaveasfilename',return_value=str(out)):
        gui.start_backup();finish();assert out.is_file();assert not error.called
        gui.archive.set(str(out));gui.start_verify();finish();assert not error.called
        dest=b/'recovery';gui.destination.set(str(dest))
        with patch('sauvegarde_gui.messagebox.askyesno',return_value=True):gui.start_restore();finish()
        assert (dest/'Documents'/'example.txt').read_text()=='Test';assert not error.called
        print('PASS: assistant graphique FR, sauvegarde, vérification, restauration')
    if available():
        encrypted=b/'encrypted.lgbak';password='Test-password-2026'
        gui.encrypted.set(True)
        with patch('sauvegarde_gui.messagebox.showinfo'),patch('sauvegarde_gui.messagebox.showerror') as error,patch('sauvegarde_gui.filedialog.asksaveasfilename',return_value=str(encrypted)),patch('sauvegarde_gui.simpledialog.askstring',return_value=password):
            gui.start_backup();finish();assert encrypted.is_file() and is_encrypted(encrypted);assert not error.called
            gui.archive.set(str(encrypted));gui.start_verify();finish();assert not error.called
            dest=b/'encrypted-recovery';gui.destination.set(str(dest))
            with patch('sauvegarde_gui.messagebox.askyesno',return_value=True):gui.start_restore();finish()
            assert (dest/'Documents'/'example.txt').read_text()=='Test';assert not error.called
        print('PASS: assistant graphique FR, sauvegarde chiffrée, vérification, restauration')
    # A previous online activation is represented by a selector. Exercise the
    # actual independent recovery window and its confirmation/refresh flow.
    recovered=b/'recovery'/'data';commit_pointer(data,recovered,data,out)
    gui.load_root();assert gui.root.get()==str(b/'recovery'/'Documents')
    with patch('sauvegarde_gui.messagebox.showinfo'),patch('sauvegarde_gui.messagebox.showerror') as error,patch('sauvegarde_gui.messagebox.askyesno',return_value=True):
        gui.start_rollback();finish();assert not error.called
        assert active_data(data)==data and gui.root.get()==str(docs)
        assert (b/'recovery'/'Documents'/'example.txt').read_text()=='Test'
    print('PASS: retour graphique hors ligne au profil précédent, copie intacte')
    root.destroy()
    root=tk.Tk();gui=BackupWindow(root,data,lang='en');root.update();assert 'Backup and restore' in root.title();root.destroy();print('PASS: assistant graphique EN')
