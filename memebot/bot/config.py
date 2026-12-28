"""Alle Zahlen an einer Stelle. Dieser Bot kann NUR Papierhandel: kein Wallet, kein Schluessel, keine Sende-Funktion."""
import os
BASIS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATEN = os.environ.get('MEMEBOT_DATEN', os.path.join(BASIS, 'daten'))
START = 1000.0          # Spielgeld je Strategie in $
TICKET = 25.0           # Einsatz je Coin in $ (wie im Vorbild von 0xboan)
MAX_POS = 15            # offene Positionen je Strategie
TX_SOL = 0.001          # Annahme: Netzwerk- und Vorrang-Gebuehr je Transaktion in SOL
LATENZ = 2.0            # Sekunden zwischen Signal und Kaufangebot
SPERRE_H = 24           # denselben Coin erst nach so vielen Stunden wieder kaufen
SPIEGEL_MIN = 10        # so oft wird der Stand hochgeladen (nur mit --spiegel)
TAKT = 12.0             # Sekunden zwischen zwei Durchlaeufen
SOL = 'So11111111111111111111111111111111111111112'

# Jede Strategie hat einen Zufalls-Zwilling: gleicher Coin-Topf, gleicher Zeitpunkt, gleiche Ausstiege, aber blind gekauft.
ARME = {
    'welle':  dict(name='Volumen-Welle', vorbild='Parasol "whale_watch" (17.723 Trades, eigene Angaben des Anbieters)', zwilling='welle_z'),
    'frisch': dict(name='Frisch graduiert', vorbild='Rug-Filter und Ausstiege von @0xboan auf X', zwilling='frisch_z'),
    'kurve':  dict(name='Vor dem Bonding', vorbild='"Mimic" aus dem YouTube-Video eDU-DXR-D0I (Näherung, ohne Telegram-Gruppen)', zwilling='kurve_z'),
    'welle_z':  dict(name='Zufall zu Volumen-Welle', von='welle'),
    'frisch_z': dict(name='Zufall zu Frisch graduiert', von='frisch'),
    'kurve_z':  dict(name='Zufall zu Vor dem Bonding', von='kurve'),
}
WELLE = dict(mcap=(2e6, 100e6), beschl=3.0, kaufquote=0.58, liq=50e3, vol5m=2000.0,
             stop=-0.11, trail_ab=0.20, trail=0.25, max_h=24)
FRISCH = dict(alter_min=(5, 60), liq=8e3, top=30.0, dev=5.0, halter=100, verkaeufe=10, kaufquote=0.5, dev_muenzen=5,
              stop=-0.35, tp1=1.0, tp2=2.0, trail=0.30, zeit_h=6, zeit_min=0.20, liq_weg=0.40)
KURVE = dict(mcap=(5e3, 24e3), alter_max_min=120, stop=-0.40, max_min=12)

# Grosse Memecoins (Perps auf OKX), Tagesregeln aus research/EINGEFROREN.md
GROSS = dict(gebuehr=0.0005, adv=5e6, alter=20, max_w=0.15, max_brutto=2.0)
GROSS_COINS = ('DOGE SHIB PEPE BONK FLOKI WIF POPCAT MEW BRETT PNUT MOODENG GOAT TURBO MOG FARTCOIN TRUMP MELANIA SPX PENGU USELESS NEIRO CHILLGUY '
               'MEME BOME NOT TST HMSTR ANIME JELLYJELLY VINE PEOPLE ORDI SATS GRIFFAIN ZEREBRO ACT PIPPIN MUBARAK GIGGLE BAN DEGEN DOGS CAT RATS '
               'CHEEMS BABYDOGE SIREN KOMA HIPPO PONKE MYRO SLERF TUT BANANAS31 BROCCOLI').split()

# Urteil: vorher festgelegt, damit niemand die Latte nachtraeglich verschiebt
URTEIL = dict(min_trades=200, min_tage=30)
