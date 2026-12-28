"""Baut dashboard.html neu (eine Datei, ohne Server). Coin-Namen kommen von Fremden und werden immer maskiert."""
import html, json, os, re, time
from config import ARME, START, URTEIL, TICKET
from konto import zeilen
import auswertung
E = lambda x: html.escape(str(x), quote=True)
def eur(x, vz=False): return (f'{x:+,.2f}' if vz else f'{x:,.2f}').replace(',', 'X').replace('.', ',').replace('X', '.').replace('-', '\u2212') + ' $'
def pz(x, vz=True, n=1): return (f'{x * 100:+.{n}f}' if vz else f'{x * 100:.{n}f}').replace('.', ',').replace('-', '\u2212') + ' %'
def sp(s): return f'{pz(s[0])} bis {pz(s[1])}' if s else 'zu wenig Daten'
def zeit(t): return f'<time data-t="{int(t)}">{time.strftime("%d.%m. %H:%M", time.gmtime(t))} UTC</time>'
def link(m, s): return f'<a href="https://dexscreener.com/solana/{m}">{E(s)}</a>' if re.fullmatch(r'[1-9A-HJ-NP-Za-km-z]{30,50}', m or '') else E(s)
def duenn(v, n=400): k = max(1, len(v) // n); return v[::k] + ([v[-1]] if v and (len(v) - 1) % k else [])
WORT = {'zu frueh': 'Zu früh', 'verliert': 'Verliert', 'bestanden': 'Bestanden', 'kein Vorteil': 'Kein Vorteil'}
def lage(ordner):
    """Alles, was Dashboard und GitHub-Statusseite gemeinsam brauchen."""
    z = json.load(open(f'{ordner}/zustand.json')); T = zeilen(f'{ordner}/trades.jsonl'); V = zeilen(f'{ordner}/verlauf.jsonl'); jetzt = time.time()
    haupt = [a for a in ARME if 'zwilling' in ARME[a]]; A = {a: auswertung.arm(T, a, z['start'], jetzt) for a in ARME}
    best = [a for a in haupt if A[a]['urteil'] == 'bestanden']; verl = [a for a in haupt if A[a]['urteil'] == 'verliert']; n = sum(A[a]['n'] for a in haupt)
    titel = f'{ARME[best[0]]["name"]} hat die Prüfung bestanden' if best else 'Keine Strategie hat bisher bestanden' if verl else f'Noch kein Urteil: {n} abgeschlossene Trades'
    return dict(z=z, T=T, V=V, G=z.get('gross', {}), jetzt=jetzt, haupt=haupt, A=A, letzte=V[-1] if V else {}, titel=titel)
def bauen(ordner):
    l = lage(ordner); z, T, V, G, jetzt, haupt, A, letzte, titel = (l[k] for k in ('z', 'T', 'V', 'G', 'jetzt', 'haupt', 'A', 'letzte', 'titel'))
    zl = ''
    for a in haupt:
        x, y = A[a], A[ARME[a]['zwilling']]; k = letzte.get(a, START); kz = letzte.get(ARME[a]['zwilling'], START)
        zl += (f'<tr><th scope=row>{E(ARME[a]["name"])}<small>{E(ARME[a]["vorbild"])}</small></th><td class=num data-l="Konto">{eur(k)}<small>Zufall {eur(kz)}</small></td><td class=num data-l="Trades">{x["n"]}<small>{len(z["arme"][a]["pos"])} offen</small></td>'
               f'<td class=num data-l="Treffer">{pz(x["treffer"], False, 0) if x["n"] else "–"}<small>Zufall {pz(y["treffer"], False, 0) if y["n"] else "–"}</small></td><td class=num data-l="Ø je Trade">{pz(x["mittel"]) if x["n"] else "–"}<small>{sp(x.get("spanne"))}</small></td>'
               f'<td class=num data-l="Vorsprung vor Zufall">{pz(x["vorsprung"]) if x.get("paare") else "–"}<small>{sp(x.get("vorsprung_spanne"))}</small></td><td><b class="u {E(x["urteil"].replace(" ", "-"))}">{WORT[x["urteil"]]}</b><small>{E(x["warum"])}</small></td></tr>')
    offen = [p | dict(arm=a) for a, k in z['arme'].items() for p in k['pos']]; offen.sort(key=lambda p: -p['zeit'])
    oz = ''.join(f'<tr><td>{link(p["mint"], p["sym"])}</td><td>{E(ARME[p["arm"]]["name"])}</td><td>{zeit(p["zeit"])}</td><td class=num>{pz(p["preis"] / p["ek"] - 1)}</td></tr>' for p in offen[:60]) or '<tr><td colspan=4>Gerade ist nichts offen.</td></tr>'
    tz = ''.join(f'<tr><td>{link(t["mint"], t["sym"])}</td><td>{E(ARME[t["arm"]]["name"])}</td><td>{zeit(t["verkauf"])}</td><td>{E(t["grund"])}</td><td class=num>{eur(t["gewinn"], True)}</td></tr>' for t in T[::-1][:60]) or '<tr><td colspan=5>Noch kein Trade abgeschlossen.</td></tr>'
    gp = ''.join(f'<tr><td>{E(c)}</td><td class=num>{eur(p["stk"] * p["kurs"])}</td><td class=num>{pz(G.get("ziel", {}).get(c, 0), False)}</td></tr>' for c, p in G.get('pos', {}).items()) or '<tr><td colspan=3>Kein Bestand.</td></tr>'
    ampel = 'noch nicht berechnet' if G.get('ampel') is None else 'grün, Käufe erlaubt' if G['ampel'] else 'rot, kein Bestand'
    D = duenn(V); reihen = [dict(t=ARME[a]['name'], a=a, b=ARME[a]['zwilling'], bn='Zufall') for a in haupt] + [dict(t='Große Memecoins (Perps)', a='gross', b='btc', bn='BTC halten')]
    daten = json.dumps(dict(v=[[d['zeit']] + [d.get(k, START) for r in reihen for k in (r['a'], r['b'])] for d in D], r=reihen), ensure_ascii=False).replace('<', '\\u003c')
    zk = z.get('zaehler', {}); alt = jetzt - z.get('zuletzt', jetzt)
    s = VORLAGE
    for k, v in dict(TITEL=E(titel), SEIT=zeit(z['start']), STAND=zeit(jetzt), ZEILEN=zl, OFFEN=oz, TRADES=tz, GP=gp, AMPEL=ampel, TOPF=E(', '.join(G.get('topf', [])) or 'keine'), GWERT=eur(G.get('wert', START)), BTC=eur(G.get('btc', START)), DATEN=daten, NO=str(len(offen)), NT=str(len(T)),
                     TICKET=f'{TICKET:.0f}', MT=str(URTEIL['min_trades']), MD=str(URTEIL['min_tage']), NETZ=str(zk.get('netzfehler', 0)), PF=str(zk.get('programmfehler', 0)), GRAD=str(z.get('strom', {}).get('jung', 0))).items(): s = s.replace('{{' + k + '}}', v)
    tmp = f'{ordner}/dashboard.tmp'; open(tmp, 'w').write(s); os.replace(tmp, f'{ordner}/dashboard.html')
VORLAGE = r'''<!DOCTYPE html><html lang=de><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><meta http-equiv=refresh content=120><title>Memecoin-Paper-Bot</title>
<link rel=stylesheet href="https://fonts.googleapis.com/css2?family=Schibsted+Grotesk:wght@400;500;700&display=swap"><style>
:root{color-scheme:light dark;--bg:light-dark(#e7e4df,#171513);--panel:light-dark(#fff,#211e1b);--ink:light-dark(#111,#f3efe9);--leise:light-dark(#5d5850,#aaa297);--linie:light-dark(#cfcac2,#3b3631);--rot:light-dark(#c8371e,#f0624a);--grau:light-dark(#8a847a,#8f887e);--gut:light-dark(#006b3c,#4cc38a)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 "Schibsted Grotesk",system-ui,sans-serif;overflow-x:clip}main{max-width:1240px;margin:auto;padding:28px max(16px,3vw) 56px}
h1{font-size:clamp(30px,5vw,48px);line-height:1.05;margin:0 0 10px;letter-spacing:-.02em;text-wrap:balance}h2{font-size:22px;line-height:1.2;margin:44px 0 12px}p{max-width:70ch;margin:0 0 12px}small{display:block;color:var(--leise);font-size:13px;font-weight:400;line-height:1.35}
.scroll{overflow-x:auto;background:var(--panel)}table{width:100%;border-collapse:collapse}th,td{text-align:left;vertical-align:top;padding:12px 14px;border-top:1px solid var(--linie)}thead th{border:0;font-size:13px;font-weight:500;color:var(--leise);white-space:nowrap}tbody th{min-width:170px}.gr{border-top:4px solid var(--ink)}
.num{text-align:right;white-space:nowrap}thead .num{text-align:right}.gr td.num{font-size:18px;font-weight:500}.u{display:block;font-size:18px}.u.verliert,.u.kein-Vorteil{color:var(--rot)}.u.bestanden{color:var(--gut)}.gr td:last-child{min-width:170px}a{color:inherit;text-underline-offset:3px}
.karten{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,270px),1fr));gap:2px;background:var(--linie)}figure{margin:0;background:var(--panel);padding:14px 14px 8px}figcaption{font-weight:700}svg{display:block;width:100%;height:170px;overflow:visible;touch-action:pan-y}text{font:13px "Schibsted Grotesk",system-ui,sans-serif;fill:var(--leise)}
.leg{display:flex;gap:14px;font-size:13px;color:var(--leise)}.leg i{display:inline-block;width:14px;height:3px;margin-right:5px;vertical-align:middle;background:var(--rot)}.leg span+span i{background:var(--grau)}.zwei{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:0 28px}.hoch{max-height:460px;overflow:auto}
#tip{position:fixed;pointer-events:none;background:var(--ink);color:var(--bg);padding:6px 9px;font-size:13px;line-height:1.35;display:none;z-index:9;white-space:pre}footer{margin-top:44px;padding-top:12px;border-top:1px solid var(--linie);color:var(--leise);font-size:14px}
@media(max-width:700px){.gr thead{display:none}.gr tr{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px 14px;padding:14px;border-top:1px solid var(--linie)}.gr tr:first-child{border:0}.gr th,.gr td,.gr td.num{border:0;padding:0;text-align:left;white-space:normal}.gr th,.gr td:last-child{grid-column:1/-1}.gr td.num::before{content:attr(data-l);display:block;font-size:13px;font-weight:400;color:var(--leise)}}</style></head><body><main>
<h1>{{TITEL}}</h1><p>Spielgeld, echte Kurse. Jede Strategie startete mit 1.000 $ und setzt {{TICKET}} $ je Coin. Läuft seit {{SEIT}}, Stand {{STAND}}.</p>
<div class="scroll gr"><table><thead><tr><th>Strategie<th class=num>Konto<th class=num>Trades<th class=num>Treffer<th class=num>Ø je Trade, 95-%-Spanne<th class=num>Vorsprung vor Zufall<th>Urteil</tr></thead><tbody>{{ZEILEN}}</tbody></table></div>
<p style="margin-top:12px"><small>Zu jedem Kauf wird zur selben Zeit blind ein zweiter Coin aus demselben Topf gekauft und nach denselben Regeln verkauft. Bestanden ist eine Strategie erst nach {{MT}} Trades und {{MD}} Tagen, wenn Gewinn und Vorsprung vor dem Zufall gesichert sind und das Plus auch ohne die 3 besten Trades bleibt.</small></p>
<h2>Kontoverlauf</h2><div class=karten id=k></div>
<h2>Große Memecoins</h2><div class=zwei><div><p>Marktampel: <b>{{AMPEL}}</b>. Konto {{GWERT}}, dasselbe Geld in BTC {{BTC}}.</p><p><small>Diese Regeln haben den versiegelten Rückblick (Juli 2025 bis Dezember 2026) mit −22,9 % nicht bestanden. Sie laufen nur zur Beobachtung mit. Handelbar heute: {{TOPF}}.</small></p></div><div class=scroll><table><thead><tr><th>Coin<th class=num>Wert<th class=num>Ziel</tr></thead><tbody>{{GP}}</tbody></table></div></div>
<div class=zwei><section><h2>Offen ({{NO}})</h2><div class="scroll hoch"><table><thead><tr><th>Coin<th>Strategie<th>Gekauft<th class=num>Kurs</tr></thead><tbody>{{OFFEN}}</tbody></table></div></section><section><h2>Abgeschlossen ({{NT}})</h2><div class="scroll hoch"><table><thead><tr><th>Coin<th>Strategie<th>Verkauft<th>Grund<th class=num>Gewinn</tr></thead><tbody>{{TRADES}}</tbody></table></div></section></div>
<footer>Netzfehler: {{NETZ}}. Programmfehler: {{PF}}. Coins, die in der letzten Stunde graduiert sind und gerade beobachtet werden: {{GRAD}}. Offene Coins sind mit 2 % Abschlag für den Verkauf bewertet. Dieses Programm kann keine echten Orders senden.</footer></main><div id=tip></div>
<script id=d type=application/json>{{DATEN}}</script><script>{
const D=JSON.parse(document.getElementById('d').textContent),K=document.getElementById('k'),tip=document.getElementById('tip'),N=x=>x.toLocaleString('de-DE',{minimumFractionDigits:2,maximumFractionDigits:2})+' $',Z=t=>new Date(t*1e3).toLocaleString('de-DE',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'});
document.querySelectorAll('time').forEach(e=>e.textContent=Z(+e.dataset.t));
K.innerHTML=D.r.map(r=>`<figure><figcaption>${r.t}</figcaption><div class=leg><span><i></i>Strategie</span><span><i></i>${r.bn}</span></div><svg role=img aria-label="Kontoverlauf ${r.t}"></svg></figure>`).join('');
const S=[...K.querySelectorAll('svg')];
function zeichne(){S.forEach((s,i)=>{const w=s.clientWidth,h=170,P=D.v.map(v=>[v[0],v[1+2*i],v[2+2*i]]);if(!w)return;if(P.length<2){s.innerHTML='<text x=0 y=80>Noch zu wenig Daten</text>';return}
const a=P.flatMap(p=>[p[1],p[2]]).concat(1000),lo=Math.min(...a),hi=Math.max(...a),pad=Math.max((hi-lo)*.12,2),y=v=>14+(hi+pad-v)/(hi-lo+2*pad)*(h-40),x=t=>(t-P[0][0])/(P.at(-1)[0]-P[0][0]||1)*(w-4)+2,L=k=>P.map((p,j)=>(j?'L':'M')+x(p[0]).toFixed(1)+' '+y(p[k]).toFixed(1)).join('');
s.innerHTML=`<line x1=0 x2=${w} y1=${y(1000)} y2=${y(1000)} stroke=var(--linie) /><path d="${L(2)}" fill=none stroke=var(--grau) stroke-width=2 /><path d="${L(1)}" fill=none stroke=var(--rot) stroke-width=2 /><text x=0 y=${y(1000)-5} style="paint-order:stroke;stroke:var(--panel);stroke-width:5px">1.000 $</text><line class=c y1=10 y2=${h-24} stroke=var(--ink) visibility=hidden /><text x=0 y=${h-4}>${Z(P[0][0])}</text><text x=${w} y=${h-4} text-anchor=end>${Z(P.at(-1)[0])}</text>`;
s.onpointermove=e=>{const b=s.getBoundingClientRect(),q=P.reduce((m,p)=>Math.abs(x(p[0])-e.clientX+b.left)<Math.abs(x(m[0])-e.clientX+b.left)?p:m),c=s.querySelector('.c');c.setAttribute('x1',x(q[0]));c.setAttribute('x2',x(q[0]));c.setAttribute('visibility','visible');tip.textContent=`${Z(q[0])}\nStrategie ${N(q[1])}\n${D.r[i].bn} ${N(q[2])}`;tip.style.display='block';tip.style.left=Math.min(e.clientX+12,innerWidth-190)+'px';tip.style.top=e.clientY+14+'px'};
s.onpointerleave=()=>{tip.style.display='none';s.querySelector('.c').setAttribute('visibility','hidden')}})}
const ro=new ResizeObserver(zeichne);ro.observe(K);zeichne()}</script></body></html>'''
if __name__ == '__main__':
    from config import DATEN; bauen(DATEN); print(f'{DATEN}/dashboard.html')
