"""Lager mysterieblokken for Barmysteriet («Siste runde») for én bar og legger den inn i script.js.

Bruk (fra Hotellmysteriet\\):
    python -X utf8 scripts\\barmysteriet_blokk.py Mysterier\\Barmysteriet\\barer\\test.json          # skriver blokken til skjermen
    python -X utf8 scripts\\barmysteriet_blokk.py Mysterier\\Barmysteriet\\barer\\test.json --insert # legger inn i script.js (erstatter hvis id finnes)

Felt i JSON-filen: BARNAVN, BAR_ID, HUSETS_DRIKK, VARIANTER (liste), SKJULESTED, STIKKORD (liste på 3), STAMME (valgfri liste), SKJUL_I_LISTE (valgfri true: bare nås via ?m=, vises ikke i arkivlisten).
Til regneoppgaven (oppgave 3): PRIS_VIN (ett glass), SPANDERT_DRIKK (Tommys drikk, ikke HUSETS_DRIKK), MENYPRISER (prisen på ALLE rader på menyen),
SPANDERT_VARIANTER og SPANDERT_STAMME (valgfrie, svaret på oppgave 3 er drikken).
Skriptet sjekker at beløpet bare kan settes sammen på én måte og skriver ut tallene til kassalappen.
Tekstene er hentet fra Mysterier\\Barmysteriet\\OPPGAVER-APP.md. Endrer du teksten der, endre den her også.
"""
import json
import re
import sys
from itertools import combinations_with_replacement
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT_JS = ROOT / "script.js"

INTRO = (
    "Sett dere godt inn i saken. Les gjennom alle sidene dere får utdelt, dere vil trenge dem.\n\n"
    "Natt til lørdag 14. november ble barsjef Kjell Aas funnet døende bak disken på {BARNAVN}. "
    "I 25 år hadde han stått her, husket hva alle drakk og visst hva alle skjulte. "
    "Nå er han død, og politiet mistenker gift.\n\n"
    "Fem personer var på stedet den kvelden. Alle hadde en grunn til å være lei av Kjell. "
    "Én av dem hadde en grunn til å drepe ham. Baren er stengt, glassene er tomme, "
    "og det er opp til dere å finne ut hva som skjedde i siste runde."
)

Q1 = (
    "Åpne konvolutt 1.\n\nKjell rakk å si noen få ord til Sara før han døde. "
    "Hun trodde han ville ha noe å drikke. Spill av lydopptaket av avhøret hennes. Hva mente han?\n\n"
    "Er det bråkete? Hold telefonen tett mot øret, eller bruk øretelefoner."
)
H1 = "Kjell snakket ikke i ørska. Ordene han sa var: «{STIKKORD_1}», «{STIKKORD_2}», «det var i den», «{STIKKORD_3}». Finn raden på menyen som passer best."

Q2 = (
    "Behold konvolutt 1.\n\nKjell sparte på alle kvitteringer. En kopi av rørleggerens arbeidsordre og to andre lapper fra den kvelden "
    "ligger {SKJULESTED}. Finn dem, ta med ett sett til bordet og la resten ligge til neste lag.\n\n"
    "Én av de avhørte lyver i avhøret sitt. Hvem?"
)
A2 = ["Tommy Lund", "Tommy", "Lund", "tommylund", "trubaduren", "Tommy Trubaduren Lund"]
# Fritekst: godta setninger som «Det er Tommy», avvis navn på andre og negasjoner («ikke Tommy»).
A2_CONTAINS = ["tommy", "lund", "trubadur"]
A2_REJECT = ["ikke", "line", "brekke", "sara", "moe", "adrian", "vik", "arne", "solberg", "fredrik", "kjell"]
H2 = "Sjekk hva alle sier de gjorde mellom 22:15 og 23:50, og sammenlign med arbeidsordren dere fant."

# Regneoppgaven: kassalappen og Kjells huskeliste ligger sammen med arbeidsordren. Teksten er lik for alle barer,
# bare tallene på lappen og drikkene på lista byttes (se PAKKEARK.md).
QS = (
    "Se på de to andre lappene fra Kjell.\n\n"
    "Line sendte tilbake to glass vin, og dem betalte hun ikke for. Det tredje drakk hun opp. "
    "Før hun gikk, betalte hun kontant for sitt eget glass og én drikk til. Hva var den andre drikken?"
)
# Svaret er drikken (SPANDERT_DRIKK), ikke personen: et navn kan gjettes, en menyrad må regnes ut.
AS_REJECT = ["ikke"]
HS = "Regn ut hva Line betalte til sammen, og trekk fra prisen på hennes eget glass. Finn raden på menyen som koster det som er igjen."

Q3 = (
    "Åpne konvolutt 2.\n\nTommy løy for å skjule noe. Én av de avhørte vet noe ingen andre kunne vite. "
    "Hvem drepte Kjell Aas?"
)
A3 = ["Line Brekke", "Line", "Brekke", "linebrekke"]
A3_CONTAINS = ["line"]
A3_REJECT = ["tommy", "lund", "trubadur", "ikke", "fredrik", "sara", "moe", "adrian", "vik", "arne", "solberg", "kjell"]
H3 = "Se på datoene. Hva visste politiet, og når visste de det?"
# Telefonsvareren som ringer før siste oppgave (blindspor mot Adrian). Lik for alle barer, ingen barnavn i opptaket.
CALL3 = 'call: { title: "Telefonsvareren", context: "Politiet har fått låst opp Kjells telefon. Én beskjed fra natt til lørdag kl. 01:32 er ikke avspilt.", ring: "audio/barmysteriet/felles/ringetone.mp3" },'
AUDIO3 = 'audio: { src: "audio/barmysteriet/felles/adrian-beskjed.mp3?v=2", label: "Hør beskjeden", divider: "Kjells telefon · 01:32", transcript: "Det er Adrian. Du svarte ikke da jeg sa ha det, så du får det her i stedet. Suppe, sa du. Foran hele baren. Det var siste gang. For på mandag har jeg snakket med Fredrik. Og da er det jeg som står bak den disken. Din bitre gamle drittsekk." }'

FINAL = (
    "Mysteriet er løst: Gratulerer, etterforskere!\n\n"
    "Den skyldige er Line Brekke, kona til eieren av {BARNAVN}. Siden i sommer hadde hun et hemmelig forhold til "
    "trubaduren Tommy Lund, som selv har kone hjemme. Onsdag kveld kom Kjell inn på bakrommet og så dem sammen. "
    "Han var Fredrik Brekkes bestevenn og forlover, og han ga Line et valg: enten fortalte hun det selv når Fredrik "
    "kom hjem lørdag, eller så gjorde Kjell det. Ektepakten betydde at Line ville sitte igjen uten noe.\n\n"
    "Fredag kveld lot hun som hun gikk hjem 22:40, men kom inn igjen bakveien og møtte Tommy på bakrommet i pausen hans. "
    "Da Tommy gikk tilbake på scenen, listet hun seg inn på Kjells kontor og dryppet ekstrakt av stormhatt fra sin egen "
    "hage i glasset hans. Etter stengetid skjenket Kjell seg sin faste {HUSETS_DRIKK} i glasset, som han hadde gjort "
    "hver kveld i årevis. Hans siste ord var et forsøk på å si hva han hadde drukket.\n\n"
    "Tommy løy om herretoalettet for å skjule forholdet for kona si, ikke for å dekke over et drap. "
    "Men Line var ikke forsiktig nok. I tilleggsavhøret søndag sa hun ordet «stormhatt», mer enn et døgn før politiet "
    "selv fikk vite hva giften var. Det kunne bare den som ga ham den vite.\n\n"
    "Sara lånte fra tipskrukka, Adrian ville ha jobben, og Arne skyldte for mye. Men ingen av dem drepte Kjell.\n\n"
    "Skål for Kjell, og takk for strålende etterforskning!"
)


def js(s):
    return json.dumps(s, ensure_ascii=False)


def fyll(tekst, f):
    for k in ("BARNAVN", "HUSETS_DRIKK", "SKJULESTED", "BAR_ID"):
        tekst = tekst.replace("{" + k + "}", f[k])
    for i, ord_ in enumerate(f.get("STIKKORD", []), start=1):
        tekst = tekst.replace("{STIKKORD_" + str(i) + "}", ord_)
    return tekst


def regnestykke(f):
    """Kassalappen: Line betaler 500 kontant. Vekslepengene må gi nøyaktig én løsning på menyen."""
    for k in ("PRIS_VIN", "SPANDERT_DRIKK", "MENYPRISER"):
        if k not in f:
            sys.exit(f"Mangler felt i JSON: {k}")
    priser = f["MENYPRISER"]
    if f["SPANDERT_DRIKK"] == f["HUSETS_DRIKK"]:
        sys.exit("SPANDERT_DRIKK kan ikke være HUSETS_DRIKK")
    if f["SPANDERT_DRIKK"] not in priser:
        sys.exit("SPANDERT_DRIKK må stå i MENYPRISER, skrevet likt")
    vin, spandert = f["PRIS_VIN"], priser[f["SPANDERT_DRIKK"]]
    sum_ = vin + spandert
    if vin not in priser.values():
        sys.exit("PRIS_VIN finnes ikke i MENYPRISER")
    like = [navn for navn, pris in priser.items() if pris == spandert]
    if len(like) != 1:
        sys.exit(f"Flere drikker koster {spandert}: {like}. Velg en annen SPANDERT_DRIKK")
    for antall in range(1, 5):
        for valg in combinations_with_replacement(priser, antall):
            if sum(priser[v] for v in valg) == sum_ and not (antall == 2 and spandert in [priser[v] for v in valg] and vin in [priser[v] for v in valg]):
                sys.exit(f"{sum_} kr kan også bli {list(valg)}. Velg en annen SPANDERT_DRIKK")
    if sum_ >= 500:
        sys.exit("Vin og spandert drikk må koste under 500 kr til sammen")
    return 500 - sum_


def lag_blokk(f):
    for k in ("BARNAVN", "BAR_ID", "HUSETS_DRIKK", "VARIANTER", "SKJULESTED", "STIKKORD"):
        if k not in f:
            sys.exit(f"Mangler felt i JSON: {k}")
    if len(f["STIKKORD"]) != 3:
        sys.exit("STIKKORD må være tre ord")
    if not re.fullmatch(r"[a-z0-9-]+", f["BAR_ID"]):
        sys.exit("BAR_ID: bare små bokstaver, tall og bindestrek")
    svar1 = [f["HUSETS_DRIKK"]] + list(f["VARIANTER"])
    # STAMME (valgfri): ord som skal godtas når de står hvor som helst i svaret («drinken Bivokteren»).
    # Velg stammer som ikke finnes i navnet på andre rader på menyen. Standard: drikkens eget navn i små bokstaver.
    stamme = [s.lower() for s in f.get("STAMME", [f["HUSETS_DRIKK"]])]
    lyd = f"audio/barmysteriet/{f['BAR_ID']}/sara-siste-ord.mp3"
    rader = [
        "        {",
        f'            id: {js("barmysteriet-" + f["BAR_ID"])},',
        f'            name: {js("Siste runde på " + f["BARNAVN"])},',
        *(["            unlisted: true,"] if f.get("SKJUL_I_LISTE") else []),
        "            hideCardPhoto: true,",
        "            penaltyPerWrong: 60000,",
        f"            intro: {js(fyll(INTRO, f))},",
        "            tasks: [",
        "                {",
        f"                    question: {js(Q1)},",
        f"                    answer: {js(svar1)},",
        f"                    answerContains: {js(stamme)},",
        '                    rejectContains: ["ikke"],',
        f"                    hint: {js(fyll(H1, f))},",
        f'                    audio: {{ src: {js(lyd)}, label: "Spill av lydopptaket", playingLabel: "Spiller av...", divider: "Lydopptak: Sara Moe" }}',
        "                },",
        "                {",
        f"                    question: {js(fyll(Q2, f))},",
        f"                    answer: {js(A2)},",
        f"                    answerContains: {js(A2_CONTAINS)},",
        f"                    rejectContains: {js(A2_REJECT)},",
        f"                    hint: {js(H2)}",
        "                },",
        "                {",
        f"                    question: {js(QS)},",
        f"                    answer: {js([f['SPANDERT_DRIKK']] + list(f.get('SPANDERT_VARIANTER', [])))},",
        f"                    answerContains: {js([s.lower() for s in f.get('SPANDERT_STAMME', [f['SPANDERT_DRIKK']])])},",
        f"                    rejectContains: {js(AS_REJECT)},",
        f"                    hint: {js(HS)}",
        "                },",
        "                {",
        f"                    question: {js(Q3)},",
        f"                    answer: {js(A3)},",
        f"                    answerContains: {js(A3_CONTAINS)},",
        f"                    rejectContains: {js(A3_REJECT)},",
        f"                    hint: {js(H3)},",
        f"                    {CALL3}",
        f"                    {AUDIO3}",
        "                }",
        "            ],",
        f"            finalMessage: {js(fyll(FINAL, f))}",
        "        }",
    ]
    return rader


def sett_inn(rader, bar_id):
    linjer = SCRIPT_JS.read_text(encoding="utf-8").split("\n")
    id_linje = f'            id: "barmysteriet-{bar_id}",'
    if id_linje in linjer:
        i = linjer.index(id_linje)
        start = i - 1
        slutt = next(j for j in range(i, len(linjer)) if linjer[j] in ("        }", "        },"))
        komma = linjer[slutt].endswith(",")
        ny = rader[:-1] + ["        }," if komma else "        }"]
        linjer[start:slutt + 1] = ny
        handling = "erstattet"
    else:
        start_arr = next(i for i, l in enumerate(linjer) if l.strip() == "mysteries: [")
        slutt_arr = next(i for i in range(start_arr, len(linjer)) if linjer[i] == "    ],")
        siste = slutt_arr - 1
        if linjer[siste] != "        }":
            sys.exit(f"Uventet slutt på mysteries-listen: {linjer[siste][:60]!r}")
        linjer[siste] = "        },"
        linjer[slutt_arr:slutt_arr] = rader
        handling = "lagt inn"
    SCRIPT_JS.write_text("\n".join(linjer), encoding="utf-8")
    return handling


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    f = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    tilbake = regnestykke(f)
    rader = lag_blokk(f)
    print(f"Kassalapp: Betalt kontant 500, tilbake {tilbake}. Huskeliste: Tommy = {f['SPANDERT_DRIKK']}", file=sys.stderr)
    if "--insert" in sys.argv:
        print(f"barmysteriet-{f['BAR_ID']}: {sett_inn(rader, f['BAR_ID'])} i script.js")
    else:
        print("\n".join(rader))


if __name__ == "__main__":
    main()
