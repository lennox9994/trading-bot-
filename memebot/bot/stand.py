"""Statusseite fuer GitHub: README.md und Bilder im Daten-Zweig. Coin-Namen kommen von Fremden und werden Zeichen fuer Zeichen maskiert."""
import datetime as dt, os, re
from zoneinfo import ZoneInfo
from config import ARME, START, TICKET, URTEIL
from dashboard import lage, eur as _eur, pz, sp, duenn, WORT
ORT = ZoneInfo('Europe/Berlin')
def eur(x, vz=False): return _eur(x, vz).replace(' $', '\u00a0$')
def zeit(t): return dt.datetime.fromtimestamp(t, ORT).strftime('%d.%m. %H:%M')
def M(x): return ''.join(c if c.isalnum() else f'&#{ord(c)};' for c in str(x) if c.isprintable())
def coin(m, s): n = f'<code>{M(s)[:200]}</code>'; return f'[{n}](https://dexscreener.com/solana/{m})' if re.fullmatch(r'[1-9A-HJ-NP-Za-km-z]{30,50}', m or '') else n
def bild(V, a, b, bn, dunkel, w=420, h=210):
    bg, ink, leise, linie, rot, grau = ('#211e1b', '#f3efe9', '#aaa297', '#3b3631', '#f0624a', '#8f887e') if dunkel else ('#ffffff', '#111111', '#5d5850', '#cfcac2', '#c8371e', '#8a847a')
    P = [(v['zeit'], v.get(a, START), v.get(b, START)) for v in duenn(V, 300)]; kopf = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" font-family="system-ui,sans-serif" font-size="14"><rect width="{w}" height="{h}" fill="{bg}"/>'
    if len(P) < 2: return kopf + f'<text x="14" y="{h // 2}" fill="{leise}">Noch zu wenig Daten</text></svg>'
    al = [x for p in P for x in p[1:]] + [START]; lo, hi = min(al), max(al); pad = max((hi - lo) * .12, 2); r = w - 104
    X = lambda t: 14 + (t - P[0][0]) / ((P[-1][0] - P[0][0]) or 1) * (r - 14); Y = lambda v: 16 + (hi + pad - v) / (hi - lo + 2 * pad) * (h - 56); L = lambda k: 'M' + 'L'.join(f'{X(p[0]):.1f} {Y(p[k]):.1f}' for p in P)
    ya, yb = Y(P[-1][1]), Y(P[-1][2]); m = (ya + yb) / 2; oben = ya <= yb
    if abs(ya - yb) < 36: ya, yb = (m - 18, m + 18) if oben else (m + 18, m - 18)
    v = max(0, 14 - min(ya, yb)); ya += v; yb += v; v = max(0, max(ya, yb) - (h - 52)); ya -= v; yb -= v
    ende = lambda y, name, wert, f: f'<text x="{r + 8}" y="{y:.1f}" fill="{ink}" font-weight="600">{eur(wert)}</text><text x="{r + 8}" y="{y + 15:.1f}" fill="{leise}" font-size="12"><tspan fill="{f}">\u25cf</tspan> {name}</text>'
    return (kopf + f'<line x1="14" x2="{r}" y1="{Y(START):.1f}" y2="{Y(START):.1f}" stroke="{linie}"/><path d="{L(2)}" fill="none" stroke="{grau}" stroke-width="2"/><path d="{L(1)}" fill="none" stroke="{rot}" stroke-width="2.5"/>'
            + ende(ya, 'Strategie', P[-1][1], rot) + ende(yb, bn, P[-1][2], grau) + f'<text x="14" y="{h - 12}" fill="{leise}" font-size="12">{zeit(P[0][0])}</text><text x="{r}" y="{h - 12}" fill="{leise}" font-size="12" text-anchor="end">{zeit(P[-1][0])}</text></svg>')
def bauen(ordner, ziel):
    l = lage(ordner); z, T, V, G, A, letzte, jetzt = (l[k] for k in ('z', 'T', 'V', 'G', 'A', 'letzte', 'jetzt')); os.makedirs(f'{ziel}/bilder', exist_ok=True)
    s = [f'# {l["titel"]}', '', f'Spielgeld, echte Kurse. Jede Strategie startete mit 1.000 $ und setzt {TICKET:.0f} $ je Coin. Läuft seit {zeit(z["start"])}.', f'**Stand: {zeit(jetzt)} Uhr deutscher Zeit.** Liegt das über eine Stunde zurück, steht der Bot gerade.', '',
         '| Strategie | Konto | Zufall | Trades |', '|---|--:|--:|--:|']; urteile = ['']
    for a in l['haupt']:
        x = A[a]; n = ARME[a]["name"]; s.append(f'| **{n}** | {eur(letzte.get(a, START))} | {eur(letzte.get(ARME[a]["zwilling"], START))} | {x["n"]} |')
        schnitt = f' Im Schnitt {pz(x["mittel"])} je Trade, 95-%-Spanne: {sp(x.get("spanne"))}.' if x['n'] else ''; urteile.append(f'- **{n}: {WORT[x["urteil"]]}.** {x["warum"]}{schnitt}')
    s += urteile + ['', f'„Zufall“ kauft zur selben Zeit blind einen anderen Coin und verkauft nach denselben Regeln. Bestanden ist eine Strategie erst nach {URTEIL["min_trades"]} Trades und {URTEIL["min_tage"]} Tagen, wenn Gewinn und Vorsprung vor dem Zufall gesichert sind und das Plus auch ohne die 3 besten Trades bleibt.', '', '## Kontoverlauf']
    for a, b, bn, name in [(a, ARME[a]['zwilling'], 'Zufall', ARME[a]['name']) for a in l['haupt']] + [('gross', 'btc', 'BTC', 'Große Memecoins')]:
        for d in (0, 1): open(f'{ziel}/bilder/{a}-{("hell", "dunkel")[d]}.svg', 'w').write(bild(V, a, b, bn, d))
        s += ['', f'**{name}**', '', f'<picture><source media="(prefers-color-scheme: dark)" srcset="bilder/{a}-dunkel.svg"><img src="bilder/{a}-hell.svg" width="420" alt="Kontoverlauf {name}: {eur(letzte.get(a, START))}, {bn} {eur(letzte.get(b, START))}"></picture>']
    ampel = 'noch nicht berechnet' if G.get('ampel') is None else 'grün, Käufe erlaubt' if G['ampel'] else 'rot, kein Bestand'
    s += ['', f'Die großen Memecoins folgen eigenen Regeln, die den Rückblick (Juli 2025 bis Dezember 2026) mit −22,9 % nicht bestanden haben. Sie laufen nur zur Beobachtung mit. Marktampel: {ampel}. Bestand: {", ".join(M(c) for c in G.get("pos", {})) or "keiner"}.', '', f'## Abgeschlossene Trades ({len(T)}, davon {sum(t["arm"].endswith("_z") for t in T)} Zufall)', '']
    s += (['| Coin | Strategie | Verkauft | Grund | Gewinn |', '|---|---|---|---|--:|'] + [f'| {coin(t["mint"], t["sym"])} | {ARME[t["arm"]]["name"]} | {zeit(t["verkauf"])} | {M(t["grund"])} | {eur(t["gewinn"], True)} |' for t in T[::-1][:40]]) if T else ['Noch keiner.']
    offen = sorted((p | dict(arm=a) for a, k in z['arme'].items() for p in k['pos']), key=lambda p: -p['zeit']); s += ['', f'## Offen ({len(offen)})', '']
    s += (['| Coin | Strategie | Gekauft | Kurs |', '|---|---|---|--:|'] + [f'| {coin(p["mint"], p["sym"])} | {ARME[p["arm"]]["name"]} | {zeit(p["zeit"])} | {pz(p["preis"] / p["ek"] - 1)} |' for p in offen[:60]]) if offen else ['Gerade nichts.']
    zk = z.get('zaehler', {}); s += ['', '---', f'Netzfehler: {zk.get("netzfehler", 0)}. Programmfehler: {zk.get("programmfehler", 0)}. Pausen bei Neustarts: {z.get("pause", 0) / 60:.0f} Minuten. Offene Coins sind mit 2 % Abschlag für den Verkauf bewertet. Dieses Programm kann keine echten Orders senden.', '']
    open(f'{ziel}/README.md', 'w').write('\n'.join(s))
