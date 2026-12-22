# Portadisco 45 giri + QR Spotify: contesto

_Generato da `genera.py`: i numeri vengono dal modello. Tutti i controlli sono in `report.json`._

**Esito controlli: OK** (150 voci conformi su 150)

## Misure del disco: **DA MISURARE** (usati i valori standard)
- Diametro 175 mm, spessore massimo al bordo 2 mm.
- Misurare con un calibro, scrivere i valori in testa a `genera.py`, mettere `DISCO_MISURATO = True` e rilanciare: si adeguano scanalatura (spessore + 0,6 mm), posizione del logo e dima.

## Obiettivo
Portadisco per un 45 giri vero (Loretta Goggi, *Dispari*, WEA T 18098), nero + verde, che somigli a `riferimento.png`. Bambu Lab A1, ugello 0,4, **senza AMS**: ogni pezzo ha un solo colore. Il disco non si stampa. QR e adesivo si fanno in copisteria (`README_copisteria.md`).

## Regole
Pieno ≥ 1,2 mm, foro ≥ 1 mm, ponti ≥ 1,5 mm, gioco 0,2 mm per lato, nessun supporto, ribaltamento ≥ 15°, interferenza 0, scanalatura profonda al massimo 8 mm. Se una voce non è rispettata l'esito diventa NON CONFORME. Dietro il disco solo ali e sella: non aggiungere steli, blocchi o altri pezzi.

## Pezzi e orientazione
| Pezzo | Colore | Ingombro sul piatto (mm) | Orientazione | Massa stimata (g) |
|---|---|---|---|---|
| `base` | nero | 146,5 × 78,5 × 60 | fondo sul piatto | 56,7 |
| `fondello` | nero | 147,8 × 79,8 × 5 | faccia inferiore sul piatto | 26,9 |
| `cornice_qr` | nero | 55 × 65 × 4 | faccia frontale sul piatto (tasca del foglio verso l'alto) | 5,1 |
| `dima_logo` | nero | 47 × 110,5 × 2,8 | faccia esterna sul piatto, bordino verso l'alto | 4,8 |
| `anello_verde` | verde | 147,1 × 79,1 × 2 | di piatto | 4,3 |
| `filetto_qr` | verde | 52,1 × 52,1 × 1,4 | di piatto | 0,5 |
| `nota_sx` | verde | 15,2 × 19,2 × 2 | di piatto | 0,3 |
| `nota_dx` | verde | 15,2 × 19,2 × 2 | di piatto | 0,3 |
| `logo_simbolo` | verde | 28 × 28 × 3 | di piatto | 1,9 |
| `logo_S` | verde | 9,7 × 13,6 × 3 | di piatto | 0,3 |
| `logo_p` | verde | 11,3 × 15,7 × 3 | di piatto | 0,4 |
| `logo_o` | verde | 10,2 × 10,9 × 3 | di piatto | 0,3 |
| `logo_t` | verde | 6,5 × 13,5 × 3 | di piatto | 0,2 |
| `logo_i` | verde | 4,2 × 10,8 × 3 | di piatto | 0,1 |
| `logo_puntino` | verde | 3,7 × 3,7 × 3 | di piatto | 0 |
| `logo_f` | verde | 6,4 × 14,6 × 3 | di piatto | 0,2 |
| `logo_y` | verde | 10,8 × 15,9 × 3 | di piatto | 0,3 |

STL e 3MF sono già orientati così. La dima è un attrezzo: qualunque colore va bene.

## Come funziona
- **Disco:** appoggia in una scanalatura da 2,6 mm, profonda al massimo 5 mm, fra due ali alte 45 mm e una sella bassa nascosta dal QR. Oscilla al massimo di 1,11° per verso. Si sfila verso l'alto con logo e note incollati.
- **Base:** fondello nero, anello verde da 2 mm e corpo ovale, impilati e incollati. Altezza totale 20 mm.
- **Cornice QR:** nera, 55 mm di lato, con filetto verde da 1,6 mm incollato in una sede frontale da 1 mm.
- **Stabilità:** ribaltamento minimo 37,8°, 29,2° nel caso sfavorevole (PLA 1.24 g/cm3, base al 15%, disco 42.0 g; sfavorevole: base -40%, disco 55 g. Masse stimate, non pesate).

## Montaggio
**Attenzione: logo e note si incollano sul vinile vero.** La colla può rovinare il disco **in modo permanente**, e la cianoacrilato può lasciare aloni bianchi anche lontano dal punto incollato. Quella facciata non si potrà più ascoltare. Provare prima su un disco senza valore.

1. **Prova a secco** di tutto, disco compreso, senza colla.
2. **Base:** incollare l'anello verde e il corpo sul fondello, allineando i bordi. Poca colla, lontana dal bordo esterno.
3. **Cornice:** incollare il filetto nella sede davanti e il foglio QR nella tasca dietro; infilare il piede nella base.
4. **Dima:** togliere il disco dalla base e appoggiarlo in piano su un panno pulito. Posare `dima_logo` con il bordino contro il bordo del disco e la tacca in basso sull'asse verticale dell'etichetta (il centro della scritta "wea").
5. **Logo:** provare i nove pezzi nelle finestre. Il simbolo è tondo e può ruotare: le due tacche della sua finestra indicano gli estremi dell'arco più lungo.
6. **Fissaggio:** meglio **biadesivo sottile** ritagliato più piccolo del pezzo; in alternativa colla in **quantità minima**, una goccia al centro, che non deve arrivare alla dima.
7. Sollevare la dima **dalla faccia del disco** (non farla scorrere di lato) prima che un'eventuale sbavatura asciughi.
8. **Note:** centro a 41,5 mm a sinistra e a destra dell'asse e 61,9 mm sotto il centro del disco. Il punto più basso resta a 1,6 mm dal bordo. Non hanno una dima.
9. Rimettere il disco sulla base solo a colla del tutto asciutta.
10. Facoltativo: adesivo "Play our song ♥" sul frontale.

## Non conformità
- nessuna

## Scelte da conoscere
- Le lettere del logo distano almeno 2,15 mm, più che nella foto: servono 1,5 mm di dima fra due finestre.
- Il simbolo è a 34 mm a sinistra e 62,8 mm sopra il centro: poco più in basso che nella foto, per stare a 2,1 mm dal bordo del disco.
- Le note sono qualche millimetro più in alto che nella foto, dove escono dal bordo del disco.
- La sede del filetto si stampa verso il piatto: il suo cielo è un ponte di 2 mm appoggiato ai due lati. Tenere i supporti **disattivati**.
- La riga verde non è luminosa.

## Correzioni automatiche dello script
- nota: punte vive arrotondate a raggio 0.6 mm (0.20 mm² in tutto)

## Stampa (punto di partenza, da confermare nello slicer)
| | Nero | Verde |
|---|---|---|
| Materiale | PLA nero | PLA verde |
| Strato | 0,20 mm | 0,16-0,20 mm |
| Pareti | 3 | 4 |
| Riempimento | 15% gyroid | 100% |
| Supporti | no | no |
| Brim | no | 2-3 mm solo su "i" e puntino, se si staccano |
| Piatto | PEI, 60-65 °C | PEI, 60-65 °C |

I 3MF contengono geometria, posizione e colore, **non** il profilo di stampa: in Bambu Studio scegliere A1 0,4 e il filamento. Non attivare "disponi automaticamente".

## Punti aperti
- Disco: **DA MISURARE** (usati i valori standard).
- Non provato nello slicer né stampato.
- Link del brano da scegliere e QR da creare: quello nelle anteprime è un segnaposto illeggibile.
- Nome e logo Spotify sono marchi registrati: per uso personale o regalo, non per la vendita.
