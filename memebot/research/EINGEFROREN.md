# Eingefrorene Regeln (geschrieben am 2026-12-28, VOR dem Oeffnen des Holdouts)

Entwicklungsdaten: 2021-01-01 bis 2025-06-30. Holdout: 2025-07-01 bis 2026-12-27, bis hier fuer keine Strategie angesehen.
Auf den Entwicklungsdaten wurden rund 125 Varianten gerechnet (21 Familien, 56 Trend, 30 Klimax, 17 Kombination). Der Entwicklungs-Sharpe ist deshalb nach oben verzerrt.

**Universum:** Memecoin-Perps, 20-Tage-Median-Umsatz > 5 Mio. $, mindestens 20 Tage gelistet. Nur Long.
**Markt-Ampel:** Gleichgewichteter Meme-Index (Log-Renditen der handelbaren Coins) ueber seinem 30-Tage-Schnitt. Sonst kein Bestand.
**Baustein T (Trend):** Mittel aus 3 Donchian-Signalen (10/20/30 Tage): an bei neuem n-Tage-Schlusshoch, aus unter der Kanalmitte.
**Baustein K (Klimax):** Tagesumsatz > 3x 20-Tage-Median (des Vortags) UND Log-Tagesrendite > 10% -> 5 Tage halten.
**Groesse je Coin:** (0.5*T + 0.75*K) * (0.40 / max(Vola, 0.40)) / Wurzel(max(N,4)), hoechstens 15% je Coin, hoechstens 200% gesamt.
**Ausfuehrung:** Signal am Tagesschluss (00:00 UTC), Handel zum naechsten Open. Gebuehr 0.045% + Slippage 0.03-0.30% je Seite, echtes Funding.

**Bestanden nur, wenn im Holdout:** Nettorendite > 0 UND Sharpe >= 0.5.
Sonst: nicht bestanden, und das steht so im Bericht. Der Holdout wird einmal geoeffnet. Danach werden keine Regeln so lange geaendert, bis er passt.
