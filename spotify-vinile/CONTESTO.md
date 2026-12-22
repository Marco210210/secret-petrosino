# Portadisco 45 giri + QR Spotify: contesto

_Generato da `genera.py`: i numeri vengono dal modello. Tutti i controlli, voce per voce, sono in `report.json`._

**Esito controlli: OK** (125 voci conformi su 125)

## Misure del disco: **DA MISURARE**: usati i valori standard
- Diametro 175 mm, spessore massimo al bordo 2 mm.
- Misurare con un calibro, scrivere i valori in testa a `genera.py`, mettere `DISCO_MISURATO = True` e rilanciare. La scanalatura si adegua (spessore + 0,6 mm).

## Obiettivo
Portadisco stampato in 3D per un 45 giri vero (Loretta Goggi, *Dispari*, WEA T 18098), nero + verde, ispirato a `riferimento.png`. Bambu Lab A1, ugello 0,4, **senza AMS**: ogni pezzo ha un solo colore. Il disco non si stampa. Il QR è stampato in copisteria (`README_copisteria.md`).

## Regole
Pieno ≥ 1,2 mm, foro ≥ 1 mm, ponti ≥ 1,5 mm (bloccante su tutti i verdi), fessure del logo ≥ 0,6 mm, gioco 0,2 mm per lato, nessun supporto, ribaltamento ≥ 15°, interferenza 0. Se una voce non è rispettata l'esito diventa NON CONFORME.

## Pezzi e orientazione
| Pezzo | Colore | Ingombro sul piatto (mm) | Orientazione | Massa stimata (g) |
|---|---|---|---|---|
| `base` | nero | 155,9 × 75,9 × 75 | fondo sul piatto | 89,4 |
| `stelo` | nero | 203,9 × 22,3 × 10 | sul fianco (profilo a gancio sul piatto, strati lungo l'asta) | 17 |
| `tondo` | nero | 59,9 × 44 × 2 | di piatto | 4,4 |
| `logo_spotify` | verde | 99,8 × 30,5 × 3 | retro sul piatto, faccia a vista in alto | 4 |
| `cornice_qr` | verde | 54,4 × 64,4 × 3 | faccia frontale sul piatto (tasca del foglio verso l'alto) | 3,9 |
| `nota_sx` | verde | 13,4 × 16,9 × 2 | retro sul piatto, faccia a vista in alto | 0,2 |
| `nota_dx` | verde | 13,4 × 16,9 × 2 | retro sul piatto, faccia a vista in alto | 0,2 |
| `play` | verde | 21,9 × 13,4 × 2 | retro sul piatto, faccia a vista in alto | 0,3 |
| `our` | verde | 17 × 7,9 × 2 | retro sul piatto, faccia a vista in alto | 0,2 |
| `song` | verde | 25,2 × 11,7 × 2 | retro sul piatto, faccia a vista in alto | 0,4 |
| `cuore` | verde | 8,3 × 6,6 × 2 | retro sul piatto, faccia a vista in alto | 0,1 |

STL e 3MF sono già orientati così.

## Come funziona
- **Disco:** appoggia sul fondo della scanalatura (2,6 mm, profonda al massimo 7,5 mm) fra due ali alte 55 mm e una sella centrale nascosta dietro il QR. Oscilla al massimo di 0,83° per verso.
- **Stelo a gancio:** non è incollato alla base. Sale dietro il disco, lo scavalca e scende dietro il simbolo Spotify. La sede è lunga 66,2 mm.
- **Tondo nero:** incollato davanti allo stelo, chiude la vista dal foro. Ha una linguetta perché lo stelo sta a sinistra (x = -32,9 mm), dietro il simbolo.
- **Aria disco-stelo** con le inclinazioni estreme sommate: 1,46 mm; disco-logo 5,23 mm; disco-tondo 2,08 mm.
- **Stabilità:** ribaltamento minimo 30,3°, 24,2° nel caso sfavorevole. PLA 1.24 g/cm3, base al 15%, disco 42.0 g; sfavorevole: base -40%, disco 55 g. Masse stimate, non pesate.

## Togliere il disco
1. Sfilare verso l'alto lo stelo, con logo e tondo, tenendolo dal ponticello o dal simbolo, **mai dalle lettere**. Dopo 66 mm la sede è libera; continuare finché il tondo ha superato il disco.
2. Sollevare il disco.

Con lo stelo montato il disco è bloccato: non forzarlo.

## Non conformità
- nessuna

## Scelte da conoscere
- Lo stelo è dietro il simbolo e non al centro: è il punto in cui il logo arriva più vicino al bordo. Resta scoperto per 3,1 mm fra simbolo e bordo, più il ponticello (6,7 mm sopra il bordo). Al centro sarebbe rimasto scoperto per oltre 20 mm.
- A destra c'è un blocco basso simmetrico alla sede dello stelo: è solo estetico.
- Il cielo delle sedi della scritta è una mensola di 1 mm: si stampa senza supporti. Tenerli **disattivati** anche se lo slicer li propone.
- Il bordo luminoso del riferimento non è riprodotto.

## Correzioni automatiche dello script
- play: fessure sotto 0,2 mm chiuse (0.09 mm²)
- play: punte vive arrotondate a raggio 0.6 mm (0.92 mm² in tutto)
- our: punte vive arrotondate a raggio 0.6 mm (0.40 mm² in tutto)
- song: fessure sotto 0,2 mm chiuse (0.10 mm²)
- song: punte vive arrotondate a raggio 0.6 mm (0.79 mm² in tutto)
- nota: punte vive arrotondate a raggio 0.6 mm (0.20 mm² in tutto)

## Stampa (punto di partenza, da confermare nello slicer)
| | Nero | Verde |
|---|---|---|
| Materiale | PLA nero | PLA verde |
| Strato | 0,20 mm | 0,16-0,20 mm |
| Pareti | 3 (stelo: 5) | 4 |
| Riempimento | 15% gyroid (stelo e tondo: 100%) | 100% |
| Supporti | no | no |
| Brim | no (stelo: 3 mm se si solleva) | no |
| Piatto | PEI, 60-65 °C | PEI, 60-65 °C |

I 3MF contengono geometria, posizione e colore, **non** il profilo di stampa: in Bambu Studio scegliere A1 0,4 e il filamento. Non attivare "disponi automaticamente".

## Montaggio
1. Provare tutto **a secco**, disco compreso. Lo stelo deve scorrere senza forzare: se è duro, carteggiarlo.
2. Incollare il foglio QR nella cornice, poi la cornice nella fessura anteriore.
3. Incollare "Play", "our", "song", il cuore e le due note.
4. Con lo stelo nella sede e il disco montato, segnare a matita dove vanno tondo (centrato sul foro) e logo (simbolo centrato sulla gamba anteriore, bordo alto 1,6 mm dentro il bordo del disco).
5. **Togliere il disco**, poi incollare tondo e logo allo stelo. Non incollare lo stelo alla base.
6. Rimettere il disco solo a colla asciutta: i vapori di cianoacrilato possono lasciare un velo bianco.

## Punti aperti
- Disco: **DA MISURARE**: usati i valori standard.
- Il logo è fissato allo stelo solo dal simbolo (162 mm²) e le lettere sono unite da ponti spessi 1,2 mm: è la parte più delicata, non va usata come maniglia.
- Non provato nello slicer né stampato. Consigliata prima una prova della parola "song", il pezzo più fine.
- Link del brano da scegliere e QR da creare.
- Nome e logo Spotify sono marchi registrati: per uso personale o regalo, non per la vendita.
