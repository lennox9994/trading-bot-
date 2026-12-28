# Memecoin-Paper-Bot

Handelt Memecoins mit Spielgeld zu echten Live-Kursen und prüft, welche kopierte Strategie wirklich Geld verdient.
**Der Bot kann kein echtes Geld bewegen.** Er kennt kein Wallet und keinen Schlüssel und hat keine Funktion, die Orders sendet (Test `test_kein_echtgeld_code`).

## Läuft auf GitHub
- **Ergebnisse ansehen:** Zweig [`memebot-daten`](https://github.com/lennox9994/trading-bot-/tree/memebot-daten). Die Seite dort wird etwa alle 10 Minuten neu geschrieben.
- **Ablauf:** `memebot.yml` läuft 5,5 Stunden, sichert den Stand und startet den nächsten Lauf. `memebot-waechter.yml` startet den Bot neu, falls keiner mehr läuft.
- **Ausschalten:** Actions → „Memebot Papierhandel“ → „…“ → *Disable workflow*, danach den laufenden Lauf abbrechen. *Enable workflow* und *Run workflow* schalten ihn wieder ein.
- Der Bot braucht keine Zugangsdaten und fasst die Alpaca-Bots nicht an. Den Zweig `memebot-daten` bitte nicht von Hand ändern.

## Auf dem eigenen Computer starten
Der Bot zu Hause läuft unabhängig vom GitHub-Bot, mit eigenem Spielgeld und eigenen Ergebnissen.
```bash
pip install -r requirements.txt
```
```bash
python3 bot/bot.py
```
Der Bot läuft, bis du Strg+C drückst, und macht beim nächsten Start am selben Punkt weiter. Die Ergebnisse stehen in `daten/dashboard.html` (alle 2 Minuten neu).
Mit `--minuten 60` hört er nach 60 Minuten auf.

## Was läuft
| Strategie | Vorbild | Kauf | Verkauf |
|---|---|---|---|
| Volumen-Welle | Parasol "whale_watch" | Marktwert 2 bis 100 Mio. $, Umsatz der letzten 5 Minuten über 3x Stundentempo, Kaufquote über 58 % | Stop bei −11 %, Nachzieh-Stop 25 % ab +20 %, spätestens nach 24 Std. |
| Frisch graduiert | @0xboan auf X | 5 bis 60 Minuten nach dem Bonding, nur wenn der Rug-Filter nichts findet | −35 %; Hälfte bei +100 %, ein Viertel bei +200 %, Rest 30 % unter dem Hoch; Liquidität −40 %; 6 Std. ohne +20 % |
| Vor dem Bonding | "Mimic", YouTube eDU-DXR-D0I | Marktwert 5.000 bis 24.000 $, sobald ein bezahltes DexScreener-Profil auftaucht (Ersatz für die Telegram-Gruppen des Vorbilds) | direkt nach dem Bonding, −40 %, spätestens nach 12 Minuten |
| Große Memecoins | eigene Regeln, `research/EINGEFROREN.md` | Trend und Umsatzspitzen, einmal am Tag | Trendbruch oder Marktampel rot |

Zu jedem Kauf der ersten drei kauft der Bot zur selben Zeit blind einen **Zufalls-Coin** aus demselben Topf und verkauft ihn nach denselben Regeln. Nur wer den Zufall schlägt, kann etwas.

Nicht vom Vorbild veröffentlicht und deshalb selbst gesetzt: Nachzieh-Stop und Mindestumsatz der Volumen-Welle, die Grenzwerte des Rug-Filters, Stop und Marktwert-Untergrenze bei "Vor dem Bonding".

## Wie gerechnet wird
- Solana-Käufe und -Verkäufe: echtes Jupiter-Angebot für genau diese Menge, 2 Sekunden nach dem Signal, inklusive Pool-Gebühr und eigenem Preiseinfluss. Dazu 0,001 SOL Netzwerkkosten je Transaktion (Annahme).
- Unverkäufliche Coins werden nach 10 Minuten mit 0 $ abgeschrieben. Ein Netzausfall zählt nie als Totalverlust.
- Haben alle anderen einen Coin vor dem Bonding schon verkauft, gibt es kein Angebot, weil der Papierkauf kein Geld in die Kurve gelegt hat. Dann bucht der Bot den aktuellen Kurs minus 1,25 % Gebühr.
- Große Memecoins: OKX-Geld-/Briefkurs, 0,05 % Gebühr, echtes Funding.

## Wann eine Strategie bestanden hat
Mindestens 200 Trades und 30 Tage, **und** die 95-%-Spanne je Trade liegt über 0, **und** der Vorsprung vor dem Zufall ist gesichert, **und** ohne die 3 besten Trades bleibt ein Gewinn. Diese Latte steht seit dem Start fest.

## Grenzen
- Echte Orders sind etwas schlechter als Papier: Transaktionen scheitern und Sandwich-Bots stören. Das Papierergebnis ist die Obergrenze.
- Der Bot fragt alle 12 Sekunden ab. Ein Rug in Sekunden erwischt ihn trotz Stop.
- Die kostenlosen Schnittstellen können sich ändern. Fehler zählt das Dashboard unten mit.

## Prüfen
```bash
pip install pytest
```
```bash
python3 -m pytest -q tests
```
`research/` enthält den Rückblick mit 66 Memecoins. `holdout.py` wurde genau einmal ausgeführt, das Ergebnis steht in `research/ERGEBNIS.md`.
