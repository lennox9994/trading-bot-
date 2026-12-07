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
