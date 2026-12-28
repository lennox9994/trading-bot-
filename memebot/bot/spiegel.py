"""Sichert den Stand in einen Git-Ordner (eigener Zweig memebot-daten) und laedt ihn hoch. Je Lauf entsteht ein Commit, der laufend ersetzt wird.
Aufruf am Ende eines Laufs: python3 bot/spiegel.py DATEN ZIEL"""
import os, shutil, subprocess, sys, time
DATEIEN = ('zustand.json', 'trades.jsonl', 'verlauf.jsonl', 'gross_trades.jsonl', 'fehler.jsonl', 'vorrat.json', 'dashboard.html')
def kopieren(ord, ziel):
    """Schneller, in sich stimmiger Abzug: laeuft zwischen zwei Durchlaeufen des Bots, nie waehrend eines Uploads."""
    if not os.path.exists(f'{ord}/zustand.json'): raise FileNotFoundError(f'{ord}/zustand.json fehlt, es wird nichts ueberschrieben')
    for f in DATEIEN:
        if os.path.exists(f'{ord}/{f}'): shutil.copyfile(f'{ord}/{f}', f'{ziel}/{f}')
    import stand; stand.bauen(ord, ziel)
def git(ziel, *a): return subprocess.run(['git', '-C', ziel, *a], capture_output=True, text=True, timeout=100, check=True).stdout.strip()
def hochladen(ziel, lauf=None):
    """--force-with-lease: Hat inzwischen jemand anderes in den Zweig geschrieben (zweiter Bot), schlaegt der Upload fehl, statt fremde Daten zu loeschen."""
    lauf = f'Lauf {lauf or os.environ.get("GITHUB_RUN_ID", "lokal")}-{os.environ.get("GITHUB_RUN_ATTEMPT", "1")}'; git(ziel, 'add', '-A'); neu = lauf not in git(ziel, 'log', '-1', '--format=%B').split('\n')
    wer = ['-c', 'user.name=github-actions[bot]', '-c', 'user.email=41898282+github-actions[bot]@users.noreply.github.com']; text = f'Stand {time.strftime("%Y-%m-%d %H:%M", time.gmtime())} UTC\n\n{lauf}'
    git(ziel, *wer, 'commit', '-q', '--allow-empty', '-m', text, *([] if neu else ['--amend'])); zweig = git(ziel, 'branch', '--show-current')
    git(ziel, 'push', '-q', '--force-with-lease', 'origin', f'HEAD:{zweig}')
if __name__ == '__main__':
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); ord, ziel = sys.argv[1:3]; kopieren(ord, ziel)
    for i in range(5):
        try: hochladen(ziel); print('Stand gesichert.'); break
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e: print('Upload fehlgeschlagen:', (getattr(e, 'stderr', '') or str(e))[-300:].replace('::', ': :'), flush=True); time.sleep(10 * (i + 1))
    else: sys.exit(1)
