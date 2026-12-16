# MORE3_SITES — loyalty/QSR phone-auth batch (2026-12-10, final push).
# Hypothesis: bojangles (confirmed OTP screen, "code sent to +15551234567")
# is a Spendgo/Paytronix loyalty login; that platform family uses phone-code
# sign-in across restaurant brands. This batch tests the same platform pattern
# on brands not yet in the pool. Format: (name, url).

MORE3_SITES = [
    # Spendgo / Paytronix-style loyalty brands
    ("jimmyjohns", "https://www.jimmyjohns.com/"),
    ("einsteinbros", "https://www.einsteinbros.com/"),
    ("smashburger", "https://smashburger.com/"),
    ("quiznos", "https://www.quiznos.com/"),
    ("yogurtland", "https://www.yogurt-land.com/"),
    ("bostonmarket", "https://www.bostonmarket.com/"),
    ("whitecastle", "https://www.whitecastle.com/"),
    ("noodles", "https://www.noodles.com/"),
    ("potbelly", "https://www.potbelly.com/"),
    ("churchs", "https://www.churchs.com/"),
    ("arbys", "https://www.arbys.com/"),
    ("papaginos", "https://www.papaginos.com/"),
    ("villageinn", "https://www.villageinn.com/"),
    ("barlouie", "https://www.barlouie.com/"),
    ("famousdaves", "https://www.famousdaves.com/"),
    ("smoothieking", "https://www.smoothieking.com/"),
    ("jerseymikes", "https://www.jerseymikes.com/"),
    ("firehousesubs", "https://www.firehousesubs.com/"),
    ("moes", "https://www.moes.com/"),
    ("zpizza", "https://www.zpizza.com/"),
    ("freshii", "https://www.freshii.com/"),
    ("raisingcanes", "https://www.raisingcanes.com/"),
    ("daveshotchicken", "https://www.daveshotchicken.com/"),
    ("tacobueno", "https://www.tacobueno.com/"),
    ("garbanzos", "https://www.garbanzos.com/"),
    ("tokyojoe", "https://www.tokyojoe.com/"),
    ("wahoos", "https://www.wahoos.com/"),
    ("schlotzskys", "https://www.schlotzskys.com/"),
    ("jasonsdeli", "https://www.jasonsdeli.com/"),
    ("cheddars", "https://www.cheddars.com/"),
    ("panera", "https://www.panera.com/"),
    # remaining QSR brands absent from the pool
    ("hardees", "https://www.hardees.com/"),
    ("braums", "https://www.braums.com/"),
    ("cookout", "https://www.cookout.com/"),
]
