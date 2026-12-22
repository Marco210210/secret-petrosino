# Portadisco 45 giri + QR Spotify: contesto

_Generato da `genera.py`: i numeri vengono dal modello. Dati completi in `report.json`. Esito controlli: **OK**._

## Obiettivo
Portadisco stampato in 3D per un 45 giri vero (Loretta Goggi, *Dispari*, WEA T 18098), nero + verde, ispirato a `riferimento.png`. Bambu Lab A1, ugello 0,4, **senza AMS**: ogni pezzo ha un solo colore e i pezzi si incollano. Il disco non si stampa. Il QR è stampato in copisteria (`README_copisteria.md`).

## Regole
Pieno ≥ 1,2 mm, foro ≥ 1 mm, ponti ≥ 1,5 mm, gioco 0,2 mm per lato, nessun supporto, ribaltamento ≥ 15°, un solo corpo chiuso per pezzo.

## Pezzi e orientazione
| Pezzo | Colore | Ingombro sul piatto (mm) | Orientazione | Massa stimata (g) |
|---|---|---|---|---|
| `base` | nero | 156 × 76 × 94,1 | fondo sul piatto | 80,2 |
| `stelo` | nero | 24 × 231,5 × 6 | sdraiato, faccia posteriore sul piatto (strati lungo l'asta) | 10,2 |
| `cornice_qr` | verde | 58,4 × 66,4 × 3 | faccia frontale sul piatto (tasca del foglio verso l'alto) | 5,3 |
| `logo_spotify` | verde | 109,7 × 31 × 3 | retro sul piatto, faccia a vista in alto | 5,6 |
| `targhetta` | verde | 72,2 × 9,1 × 2 | retro sul piatto, faccia a vista in alto | 0,8 |
| `nota_sx` | verde | 15,2 × 19,2 × 2 | retro sul piatto | 0,3 |
| `nota_dx` | verde | 15,2 × 19,2 × 2 | retro sul piatto | 0,3 |

STL e 3MF sono già orientati così.

## Parametri principali (in testa a `genera.py`)
- Disco 175 × 2 mm, scanalatura 2,6 mm, profondità effettiva 22,3 mm.
- Base 156 × 76 × 14 mm. Altezza totale montato: 238 mm.
- Cornice QR 58,4 mm di lato, finestra 46 mm, foglio 50 mm, codice 36 mm.
- Logo 109,7 mm, font Poppins Bold; targhetta 72,2 × 9,1 mm, font Poppins SemiBold Italic. Licenza OFL, file in `font/`.

## Risultati
- Interferenza massima fra 36 coppie di pezzi (disco e foglio QR compresi): 0 mm³.
- I supporti restano a 20,2 mm dall'etichetta. La cornice QR, vista di fronte, non la copre.
- Il disco si sfila verso l'alto senza smontare nulla. Nella scanalatura oscilla al massimo di ±0,8 mm in cima e non tocca stelo, logo o cornice.
- Baricentro a 62,2 mm di altezza. Ribaltamento minimo **30,1°**; 24° nel caso sfavorevole (base più leggera del 40%, disco da 55 g). Masse stimate, non pesate: nessuna zavorra necessaria.

## Scelte rispetto alla richiesta
- Base 156 × 76 invece di 150 × 75, per dare alla targhetta un tratto frontale piano.
- Disco rialzato (16,5 mm sopra la base): così la cornice QR non copre l'etichetta. I supporti sono quindi più alti che nel riferimento.
- Fessura dello stelo prolungata da un collare alto 16 mm: nei soli 14 mm di base un'asta così lunga ballerebbe.
- Logo sopra il disco e dietro il suo piano, non appoggiato sul vinile come nel riferimento.

## Correzioni automatiche dello script
- targhetta: fessure sotto 0,4 mm chiuse (1.06 mm2)
- targhetta: foro da 0.70 mm (< 1.0) chiuso
- targhetta: foro da 0.70 mm (< 1.0) chiuso
- targhetta: punte vive arrotondate a raggio 0.6 mm (2.07 mm2 in tutto)
- logo: fessure sotto 0,4 mm chiuse (2.15 mm2)
- logo: foro da 0.62 mm (< 1.0) chiuso
- logo: punte vive arrotondate a raggio 0.6 mm (1.68 mm2 in tutto)
- nota: punte vive arrotondate a raggio 0.6 mm (0.17 mm2 in tutto)

## Stampa (punto di partenza, da confermare nello slicer)
| | Nero | Verde |
|---|---|---|
| Materiale | PLA nero | PLA verde |
| Strato | 0,20 mm | 0,16-0,20 mm |
| Pareti | 3 (stelo: 5) | 4 |
| Riempimento | 15% gyroid (stelo: 100%) | 100% |
| Supporti | no | no |
| Brim | no (stelo: 3 mm se si solleva) | no |
| Piatto | PEI, 60-65 °C | PEI, 60-65 °C |

I 3MF contengono geometria, posizione e colore, **non** il profilo di stampa: in Bambu Studio scegliere A1 0,4 e il filamento. Non attivare "disponi automaticamente".

## Montaggio
1. Provare tutto **a secco**, anche il disco.
2. Incollare il foglio QR nella cornice, poi la cornice nella fessura anteriore.
3. Incollare lo stelo nel collare posteriore, a piombo.
4. Incollare il logo in cima allo stelo: il cerchio deve stare 1,5 mm sopra il bordo del disco. Usare il disco come riferimento e toglierlo prima della colla.
5. Incollare targhetta e note.
6. Rimettere il disco solo a colla asciutta: i vapori di cianoacrilato possono lasciare un velo bianco.

## Punti aperti
- **Misurare il disco vero**: spessore e diametro sono valori standard. Se il bordo supera 2,2 mm, aumentare `LARGH_SCANALATURA`.
- Le pareti della scanalatura arrivano a 22 mm dal bordo, quindi sulla zona incisa: il disco può strisciare quando lo si infila. Se lo si ascolta ancora, foderare con feltro sottile e allargare la scanalatura.
- Lo stelo nero si intravede dal foro centrale del disco.
- Il logo è incollato su 102,2 mm²: basta per 5,6 g, ma non va usato come maniglia.
- Non provato nello slicer né stampato: controllare l'anteprima strati. Consigliata prima una prova della sola targhetta, il pezzo più fine.
- Link del brano da scegliere e QR da creare.
- Nome e logo Spotify sono marchi registrati: per uso personale o regalo, non per la vendita.
