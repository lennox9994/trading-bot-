# Wissen: Trading-Bots mit Claude bauen (Recherche vom 7.12.2026)

Quellen: YouTube (u. a. 3-Std.-Kurs von AI Pathways, vollständige Abschrift gelesen),
Posts auf X/TikTok/Instagram, Erfahrungsberichte, Alpaca-Dokumentation,
Ergebnisse der KI-Trading-Wettbewerbe (Alpha Arena), Studien auf arXiv.

## 1. Was in der Praxis funktioniert
- **Claude schreibt und testet den Bot, feste Regeln handeln.** Bei allen seriösen
  Quellen trifft Claude die Kauf- und Verkaufsentscheidungen nicht live.
  Claude ist der „Junior-Quant“: programmieren, testen, auswerten.
- **Erst Paper-Trading, dann klein.** Wird überall empfohlen. Paper-Ergebnisse sind
  meist besser als echte (Slippage, Teil-Ausführungen).
- **Feste Projektregeln in einer Datei** (CLAUDE.md): Daten, Broker, Risikogrenzen.
  Claude startet in jeder Sitzung ohne Gedächtnis.
- **Journal und Bericht** sind laut Praktikern das Wertvollste: Was hat der Bot getan
  und warum, und wie weicht Paper vom Backtest ab?
- **Sicherheitsnetz:** Kill-Linie pro Strategie (z. B. doppelter schlechtester
  Backtest-Verlust), Stopp bei Kreditnutzung, Benachrichtigung aufs Handy.

## 2. Wenn Claude selbst live handelt
- Alpha Arena Season 1 (Ende 2025, je 10.000 $ echtes Geld, Krypto): Claude Sonnet 4.5
  **ca. −31 % bis −42 %**, GPT-5 ca. −59 bis −63 %. Nur ein Modell lag deutlich im Plus.
  Die Hauptgründe waren zu viele Trades (Gebühren) und fehlende Absicherung.
- Fazit der Auswertungen: KI als Analyst ja, als freier Händler nein.

## 3. Virale Erfolgsgeschichten (TikTok, Instagram, X)
- „68 $ → 750.000 $“, „313 $ → 530.000 $“, „1 $ → 3,3 Mio. $ auf Polymarket“:
  **keine davon ist nachprüfbar belegt.** Mehrere sind Verkaufstrichter
  („kommentiere ‚Claude Bot‘, danach kostet es 499 $“).
- Warnsignale: Gewinne nur als Screenshot, Zeitdruck, Zugangsdaten oder Wallet
  verbinden lassen, „läuft 24/7 und druckt Geld“.

## 4. Backtest-Fallen
- **Zu kurzer Test:** Der AI-Pathways-Kurs testet nur 2025–2026. Ihre Kernregel
  brachte da 23 %/Jahr, 2011–2024 aber weniger als einfaches QQQ-Halten (eigener Nachtest).
- **Look-Ahead:** Sprachmodelle „kennen“ vergangene Kurse aus dem Training. Ein
  Backtest, bei dem Claude selbst Entscheidungen trifft, ist deshalb zu optimistisch.
  Eine Auswertung von 91 Studien fand, dass das kaum jemand kontrolliert.
- **Kosten vergessen:** In der Hälfte der untersuchten Studien fehlen sie.
- **Überanpassung:** Gute Strategien funktionieren auf einem „Plateau“ ähnlicher
  Einstellungen, nicht nur bei einem exakten Wert.

## 5. Angewendet auf unseren Bot (Stresstest 2011–2026)
| Test | steady | aggressive |
|---|---|---|
| normal (0,1 % Kosten) | 7,2 %/J, max. −15 % | 26,6 %/J, max. −48 % |
| Kosten verdreifacht | 6,0 %/J, max. −17 % | 23,8 %/J, max. −51 % |
| andere Einstellungen (9 Kombinationen) | 5,7–9,8 %/J | 23,3–27,0 %/J, max. −39 % bis −58 % |
| **neu: mit Volatilitätssteuerung (40 %)** | – | **22,6 %/J, max. −36 %** |

Die Rendite bleibt bei allen Einstellungen ähnlich. Das spricht gegen Überanpassung.
Das Risiko der aggressiven Strategie (bis −58 %) ist aber durchgehend hoch.

## 6. Werkzeuge
- **Alpaca MCP-Server (offiziell):** Damit kann Claude dein Paper-Konto direkt
  abfragen und bedienen, z. B. „Wie steht der Bot?“. `ALPACA_PAPER_TRADE=true` lassen.
- **Installierte Skills** (`.claude/skills/`, MIT-Lizenz, geprüft, laufen nur lokal):
  `backtest-expert` (Prüfmethode für Strategien) und `volatility-target-sizer`
  (Positionsgröße nach Schwankung).

## 7. Zweite Recherche (7.12.2026): bekannte Strategien nachgetestet
Alle mit gleichen Regeln: 2011–2026, 0,1 % Kosten, Entscheidung am Schlusskurs, Handel am nächsten Tag.

| Strategie | 2011–18 | 2019–26 | gesamt | schlimmster Verlust |
|---|---|---|---|---|
| alte Steady (Momentum Top 3) | 4,2 % | 10,2 % | 7,2 % | −15 % |
| HAA (Keller & Keuning 2023; Studie: 15,9 %) | 5,4 % | 8,3 % | 6,8 % | −21 % |
| GEM (Antonacci) | 6,7 % | 8,2 % | 7,5 % | −34 % |
| QQQ oder Gold (AI-Pathways-Video) | 10,9 % | 18,5 % | 14,6 % | −32 % |
| **2× Trend + Vol 30 % (neu: medium)** | 14,6 % | 19,4 % | **17,0 %** | **−27 %** |
| 3× Trend + Vol 40 % (aggressive) | 20,1 % | 25,1 % | 22,6 % | −36 % |
| TQQQ Puffer +5/−3 % (Reddit, TradingView) | 25,8 % | 28,0 % | 26,9 % | −66 % |
| TQQQ nur 200-Tage-Linie | 20,0 % | 35,3 % | 27,4 % | −57 % |

Erkenntnisse:
- Strategien aus Studien liefern nachgetestet oft deutlich weniger (HAA: 15,9 % in der Studie, 6,8 % hier).
- Mehr Rendite gab es nur mit mehr Hebel, also auch mit tieferen Einbrüchen.
- Gewinne von Trading-Bots auf TikTok und Instagram sind nicht überprüfbar. Laut Untersuchungen
  sind 70–93 % der Trading-Videos irreführend.

## 8. Hebel und Lernen (7.12.2026)
Nasdaq-100 mit Hebel, nur im Aufwärtstrend investiert, 2011–2026, 6 %/J Kreditzins auf geliehenes Geld:

| Hebel | aus 25.000 $ | pro Jahr | schlimmster Verlust |
|---|---|---|---|
| 1× | 189.514 $ | 13,6 % | −19 % |
| 3× | 755.982 $ | 23,9 % | −52 % |
| 5× | 653.034 $ | 22,7 % | −74 % |
| 10× | 289 $ | −24 % | −99 % |
| 20× | 0 $ (Nov. 2011) | – | −100 % |

Am meisten wurde mit etwa 3× verdient. Darüber frisst die Schwankung den Gewinn.

**Automatisches Lernen** (jeden Monat beste von 36 Einstellungen aus den letzten 3 Jahren):
23,4–24,0 %/J bei max. −42 bis −44 %, gegenüber 22,6–22,8 %/J bei −36 % mit festen Einstellungen.
Das sind etwas mehr Rendite und tiefere Einbrüche. Auf Wunsch eingebaut.

## 9. Zwei aktive Bots statt Trend-Bot (8.12.2026)

Wunsch: aktiv handeln mit Einsatz, Hebel, Ziel und Stop statt Geld in SGOV
parken. Getestet mit genau den Live-Regeln (2 % Risiko pro Trade, Position
höchstens 4× das Bot-Kapital, long und short):

**Day-Trading ORB auf QQQ (2016–2026, 5-Minuten-Kerzen von Alpaca):**
| Kosten pro Seite | pro Jahr | schlimmster Verlust | Ø/Monat auf $50k |
|---|---|---|---|
| 0 | 24,3 % | −39 % | $3.735 |
| 0,005 % | 12,8 % | −44 % | $1.034 |
| 0,01 % | 2,3 % | −61 % | $105 |
| 0,02 % | −15,9 % | −89 % | Verlust |

- Trefferquote nur 24 %: wenige große Gewinner tragen alles.
- 2 % Risiko bringt kaum mehr als 1 %, weil fast immer die 4×-Grenze greift,
  aber deutlich tiefere Verluste.
- 2026 war selbst ohne Kosten −20 %. Die Kosten (Spread + Ausrutscher der
  Stop-Orders) entscheiden alles → genau das misst jetzt das Paper-Konto.

**Swing RSI(2) auf SPY/IWM/DIA (2011–2026, Yahoo-Tageskurse):**
- 7,2 %/Jahr bei 0,02 % Kosten, schlimmster Verlust −50 %, 37 Trades/Jahr,
  68 % Treffer, Ø ~$270/Monat auf $25k. Beide Hälften (2011–18 7,6 %,
  2019–26 6,9 %) ähnlich → stabil, aber klein.
- Shorts bringen fast nichts (nur long: 7,3 %).
- Auf TQQQ/SQQQ (3×-ETFs) schlechter; 20-Tage-Ausbruch verliert.

**Fazit:** Zusammen im besten Fall ~$700–2.000/Monat, realistisch eher
weniger, und möglich ist auch ein Verlust. $5.000/Monat ist nicht belegt.

## 10. Harter Test und Wechsel zu zwei Dip-Bots (8.12.2026)
Harter Test mit echten Alpaca-Daten (`research/hard_test.py`): Entscheidung auf
dem Kurs um 15:49, Ausführung zum echten Geld-/Briefkurs, ganze Aktien, Gebühren.
- **ORB (Day-Trading QQQ):** +9,3 %/Jahr, schlechtester Rückgang −48 %, nur 25 %
  Gewinn-Trades (1.965 von 2.663 Trades endeten am Stopp). Abgeschaltet.
- **RSI(2)-Swing:** +5,1 %/Jahr, Rückgang −43 %, Leerverkäufe insgesamt im Minus.
  Abgeschaltet.

Neu ab 9.12.2026, je 50.000 $, nur long, eine Prüfung um 15:50 New York
(`research/dip_hard.py`, 2016–2026, echte Geld-/Briefkurse 5 s nach 15:50,
SEC/FINRA-Gebühren, 7 %/Jahr Kreditzins):

| Bot | pro Jahr | 2022–26 | schlechtester Rückgang | Gewinn-Trades | schlechtester Trade |
|---|---|---|---|---|---|
| dip_idx: QQQ+SPY, 3 Tage gefallen, 2x, Stopp −5 % | +13,6 % | +23,1 % | −18,4 % | 91 % | −17.367 $ |
| dip_3x: TQQQ/UPRO/SOXL/TECL, RSI(2)<20, 1x, Stopp −10 % | +25,4 % | +19,7 % | −36,6 % | 83 % | −71.521 $ |
| beide zusammen | +20,9 % | +20,5 % | −31,0 % | | |

- Verkauft wird beim ersten Schlusskurs über dem Kaufpreis, am Stopp oder nach 20 Tagen.
- Hohe Trefferquote heißt nicht wenig Risiko: ein Verlust ist im Schnitt etwa 4x so
  groß wie ein Gewinn (dip_idx 1.046 $ zu −4.068 $, dip_3x 2.729 $ zu −10.009 $).
- dip_idx war 2016–2020 schwach (+2 bis +8 %/Jahr) und erst ab 2021 stark.
  dip_3x hatte Verlustjahre 2018, 2022 und 2026 (bis 8.12.).
- Bei rund 20 %/Jahr bringen 100.000 $ etwa 1.700 $/Monat: ein Drittel des Ziels
  von 5.000 $.

## 11. Die sieben Prüf-Tore (21.12.2026)
Aus dem Paper "How to Build a One-Person Hedge Fund on Claude" (Tabelle IV), umgesetzt
in `research/gates.py`, Skill `.claude/skills/backtest-gates`. Yahoo-Tagesdaten
2011-01-03 bis 2026-12-18, Kosten 0,01 % je Seite (gemessen im harten Test), 7 % Kreditzins.

Wichtig: In diesem Projekt wurden bisher rund **800 Strategie-Varianten** getestet
(allein `grid.csv` hat 720 Dip-Varianten). Je mehr man testet, desto höher die Hürde,
weil die beste von vielen zufälligen Strategien auch ohne echten Vorteil gut aussieht.

| Tor | dip_idx (QQQ+SPY, 2x) | dip_3x (TQQQ/UPRO/SOXL/TECL, 1x) |
|---|---|---|
| Basis | +10,1 %/Jahr, Sharpe 0,73, Rückgang −24 %, 91 % Gewinn-Trades | +26,2 %/Jahr, Sharpe 0,89, Rückgang −47 %, 86 % Gewinn-Trades |
| 1 Kauf erst am nächsten Morgen | +6,4 %/Jahr ✔ | +14,5 %/Jahr ✔ |
| 2 Anzahl Trades | 382 ✔ | 1.574 ✔ |
| 3 doppelte Kosten | +9,6 %/Jahr ✔ | +25,6 %/Jahr ✔ |
| 4 letzte 30 % | Sharpe 1,15 ✔ | Sharpe 0,87 ✔ |
| 5 Walk-forward | 6/6 ✔ | 6/6 ✔ |
| 6 Signifikanz t > 3 | 2,90 ✘ | 3,56 ✔ |
| 7 Deflated Sharpe, N=50/200/800 | 0,963 ✔ / 0,939 ✘ / 0,909 ✘ | 0,987 ✔ / 0,971 ✔ / 0,946 ✘ |

- **dip_3x** besteht alles außer Tor 7 bei N=800, und das knapp (0,946 statt 0,95).
- **dip_idx** ist schwächer belegt: t = 2,90 und bei N ≥ 200 durchgefallen.
- **Kauf um 15:50 statt am nächsten Morgen ist entscheidend:** mit Kauf zur Eröffnung
  fällt dip_3x von +26 % auf +15 %/Jahr, dip_idx von +10 % auf +6 %.
- Tor 4 ist nicht wirklich "ungesehen": die Regeln wurden mit Blick auf alle Daten
  bis 2026 gewählt. Wirklich ungesehen ist nur das Paper-Trading seit 9.12.2026.
- Beide zusammen 2011–2026: +21,7 %/Jahr, Sharpe 0,88, t = 3,51, Rückgang −44 %.

### Einmalige Suche für die 50.000 $ von dip_idx (21.12.2026)
Vier Kandidaten, jeder vorher mit genau EINER Regel festgelegt (`research/candidates.py`),
alle 2x wie dip_idx. N steigt damit auf 804. Tor 7 mit der strengeren Streuung von dip_3x.

| Kandidat | %/Jahr | Rückgang | Gewinn-Trades | t | DSR N=804 | Tore |
|---|---|---|---|---|---|---|
| Monatswechsel (SPY+QQQ, 2 Tage vor bis 3. Tag nach Monatsende) | +4,6 | −24 % | 58 % | 1,46 | 0,29 | 3/7 |
| Über Nacht halten (SPY+QQQ, Kauf Schluss, Verkauf Eröffnung) | +2,1 | −53 % | 54 % | 0,83 | 0,12 | 2/7, mit doppelten Kosten −7,7 % |
| dip_idx nur über 200-Tage-Schnitt | +3,5 | −34 % | 91 % | 1,57 | 0,33 | 5/7 |
| Trend über Anlageklassen (SPY/TLT/GLD/DBC, 12 Monate positiv) | +7,8 | −22 % | 33 % | 2,40 | 0,65 | 4/7, nur 45 Trades |
| zum Vergleich: dip_idx heute | +10,1 | −24 % | 91 % | 2,90 | 0,91 | 5/7 |

- **Keiner schlägt dip_idx.** Alle vier sind schwächer als der Bot, den sie ersetzen sollten.
- Zusammen mit dip_3x: dip_idx +21,7 %/Jahr (Sharpe 0,88), die Kandidaten +21,1 bis +21,4 %
  (Sharpe 0,81 bis 0,87). Geringere Korrelation (0,21 bis 0,40 statt 0,57) hilft nicht,
  weil die Kandidaten selbst zu wenig verdienen.
- Der 200-Tage-Filter schadet dip_idx: +10,1 % → +3,5 %/Jahr. Die besten Dips kommen
  gerade unter dem 200-Tage-Schnitt (2011, 2020, 2022).
- Entscheidung: dip_idx bleibt, bis das Paper-Trading etwas anderes zeigt.

### Ersatz für dip_idx mit mehr Trades (21.12.2026)
dip_idx hat seit dem Start am 9.12. keinen Trade gemacht. Vier Ersatz-Regeln mit gleichen
Ausstiegen (`research/replacements.py`), N jetzt 808. Beträge auf 50.000 $ umgerechnet.

| Regel | %/Jahr | Rückgang | Gewinn | Trades/Jahr | Tore | mit dip_3x |
|---|---|---|---|---|---|---|
| dip_idx heute (3 Minus-Tage) | +10,1 | −24 % | 91 % | 24 | 5/7 | +21,7 %, −44 % |
| R1 QQQ+SPY 2x, RSI(2) < 20 | **+16,1** | −28 % | 90 % | 46 | **6/7** (nur Tor 7 nicht, DSR 0,89) | +22,6 %, −41 % |
| R2 QQQ+SPY 2x, 2 Minus-Tage | +6,7 | −43 % | 88 % | 50 | 3/7 | +21,4 %, −45 % |
| R3 QQQ+SPY 2x, RSI(2) < 10 | +8,0 | −28 % | 88 % | 26 | 5/7 | +21,5 %, −45 % |
| R4 TNA/FAS/CURE 1x, RSI(2) < 20 | +10,6 | −55 % | 86 % | 72 | 3/7 | +22,1 %, −43 % |

- R1 ist die einzige Regel, die besser ist als dip_idx. Sie hätte seit 9.12. zwei Trades
  gemacht (QQQ 10.→11.12. ca. +600 $, QQQ 15.→16.12. ca. +970 $).
- Nachteil: Korrelation 0,87 mit dip_3x, beide Bots kaufen fast immer am selben Tag.
  Schlimmster Trade im Test −8 % des Bots (ca. −4.000 $), z. B. 16.→20.11.2026 zusammen −7.400 $.
- Noch nicht im harten Test mit echten Alpaca-Kursen (keine Schlüssel im Container).
- **Entscheidung 21.12.2026:** dip_idx wechselt auf R1 (RSI(2) < 20), aktiv ab dem ersten Lauf nach dem Push.

## 12. Die Ein-Personen-Fonds-Struktur (21.12.2026)
Nach dem Paper "How to Build a One-Person Hedge Fund on Claude" (6 Seiten, @RohOnChain).
Gebaut wurde die Forschungs-Ebene; die Ausführung bleibt der getestete Python-Bot auf
GitHub Actions (Rust/FPGA aus dem Paper ist für einen Handel pro Tag überflüssig).

- **Sechs Rollen** (`.claude/agents/`): Orchestrator, Alpha-Researcher (Ideen, nutzt
  TradingAgents mit Tauric-Daten), Quant-Developer (Idee -> `strategies/H-xxxx.py`),
  Validator (die sieben Tore), Risk-Officer, Ops-Monitor. Modelle wie im Paper:
  Fable 5.2 für Urteile, Opus 5.5 für Code, Sonnet 5.5 / Haiku 5.5 für Kontrollen.
- **Ablauf über Dateien:** `journal/ideas/` -> `strategies/` -> `research/check_strategy.py`
  (Format + Blick-in-die-Zukunft-Test) -> `research/validate.py` -> `journal/H-xxxx.json`
  -> nur bei 7/7 `registry/approved.json` -> `research/brief.py` (Morgen-Bericht).
- **Versuchszähler N** steht im Journal (808 vor dem Journal + jeder neue Eintrag).
- **Aufstiegs-Leiter:** Backtest -> Paper (60 Tage) -> Pilot (1-2 % Kapital) -> Skalieren.
  Nur der Betreiber befördert (`research/promote.py`).
- **Risiko-Grenzen** (`risk/limits.toml`, nur der Betreiber ändert sie; ein Hook blockt
  Claude): erlaubte Symbole, max. 75 % des Kontos pro Kauf, max. 2x Gesamt-Engagement,
  -15 % an einem Tag -> keine Käufe, -50 % vom Höchststand -> alles verkaufen, Daten älter
  als 5 Tage -> keine Käufe. Datei `KILL` im Repository -> nächster Lauf verkauft alles.
  `bot/risk.py` prüft jeden Kauf vor dem Senden; getestet in `tests/test_bot.py`.
- **Zweite Meinung NautilusTrader:** dip_3x 2011-2026 mit Kauf zum Schlusskurs:
  eigener Backtester 2.054.792 $, NautilusTrader 2.054.223 $ (0,03 % Unterschied), beide
  1.574 Trades an denselben Tagen, 86 % Gewinn-Trades (`research/nautilus_check.py`).
  NautilusTrader kann nicht mit Alpaca handeln (kein Adapter), daher nur zum Gegenprüfen.
- **Erste Hypothese H-0001** (Sektor-ETF-Umkehr, die 2 schwächsten von 9 über 5 Tage):
  +7,7 %/Jahr, Rückgang -44 %, t = 1,85 -> **abgelehnt** (Tor 4: Sharpe 0,23 auf den
  letzten 30 %; auch Tore 5, 6, 7 nicht bestanden).
- **Hummingbot** (installiert in der Cloud-Sitzung, Version 2.18.0): nur Krypto, kein
  Alpaca; Binance aus der US-Cloud gesperrt (451). Nicht angebunden.

## 13. GitHub startet geplante Läufe stundenlang zu spät (Dezember 2026)
- Am 22. und 23.12.2026 kamen alle vier Nachmittags-Starts erst nach 16:00 New York
  (16:22 bis 19:33 NY, also 4 bis 5 Stunden zu spät). Der Bot schrieb "Outside the trading
  window" und prüfte nichts. Verpasst: SOXL am 22.12. (15:50 bei 37,66, RSI(2) unter 20),
  am 23.12. um 15:50 bei 39,38 wieder verkauft -> etwa +$600 entgangen (Yahoo 1-Minuten-Kurse).
- Reparatur (Regeln unverändert): Starts alle 30 Minuten 12:07-20:37 UTC. Vor dem Bot läuft
  `scripts/gate.py`: im Zeitfenster (ab 5 Stunden vor Börsenschluss) geht es sofort los; etwas
  früher wartet der Lauf; viel früher schläft er bis zu 5,5 Stunden und startet dann selbst einen
  frischen Lauf (workflow_dispatch, GitHub erlaubt das mit GITHUB_TOKEN), weil ein Job höchstens
  6 Stunden laufen darf. Sobald einer der 18 Starts vor 15:47 New York ankommt, wartet um 15:50 einer.
  Mehrere Läufe am selben Tag sind harmlos: heute gekauft -> halten, heute verkauft -> kein neuer Kauf.

## 14. Memecoins: kein nachweislich profitabler Bot gefunden (Dezember 2026)
- **Eigene Regeln** (Trend und Umsatzspitzen, 66 Memecoin-Perps, auch gelöschte, nach Gebühren und Funding):
  2021 bis Juni 2025 +43,9 %/Jahr, Sharpe 1,23. Im versiegelten Test (Juli 2025 bis 27.12.2026, einmal geöffnet)
  **-22,9 %**, Rückgang -49,5 % (BTC im selben Zeitraum -57,0 %). Nicht bestanden, Regeln danach nicht geändert.
  Dieser Zeitraum ist verbraucht und taugt nicht mehr als sauberer Test. Details: `memebot/research/ERGEBNIS.md`.
- **Stunden-Daten:** 26 Ereignis-Arten mal 5 Haltedauern, nach Kosten kein verlässlicher Vorteil (`memebot/research/hourly.py`).
- **Live-Test mit Spielgeld** (`memebot/`): drei kopierte Strategien, jede gegen blind gekaufte Zufalls-Coins. Die Latte
  (200 Trades, 30 Tage, gesicherter Gewinn und Vorsprung) steht seit dem Start fest. Stand: Zweig `memebot-daten`.
- **Unverkäufliche Coins:** Haben auf der Bonding-Kurve alle verkauft, liefert Jupiter keine Route, weil der Papierkauf
  kein SOL in die Kurve gelegt hat. Das ist kein Totalverlust; gebucht wird der Kurs minus 1,25 % Gebühr.
