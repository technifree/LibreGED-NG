"""Ouvre le navigateur par défaut sans mélanger ses journaux et ceux du moteur."""
import logging
import os
import shutil
import subprocess
import sys
import webbrowser
from distribution_runtime import external_environment


def open_browser(url):
    log = logging.getLogger('LibreGED')
    try:
        if sys.platform == 'win32':
            os.startfile(url)
            return True
        executable = shutil.which('open' if sys.platform == 'darwin' else 'xdg-open')
        if executable:
            subprocess.Popen([executable, url], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True, env=external_environment())
            return True
        # Repli pour les systèmes sans lanceur standard.
        if webbrowser.open(url):
            return True
    except (OSError, webbrowser.Error) as exc:
        log.warning('Ouverture du navigateur impossible : %s', exc)
    print('Ouvrez cette adresse dans votre navigateur : ' + url, flush=True)
    return False
