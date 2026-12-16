#!/usr/bin/env python3
"""SCAVENGED_SITES — the 40-60 push: phone-first services scavenged from
many categories (user examples: jw.org, Carnival cruises, plumber quotes,
free insurance scans) plus more of the same shape.

These are sites where the signup/quote flow is phone-first: the site asks for
a phone number early, so the browser flow in otp_fast.py can fill it and hit
the OTP screen. Each entry is (name, url) matching the SITES tuple shape.

NOTE: names already present in otp_batch.SITES or sites_niche.NICHE_SITES are
skipped at import time by otp_batch (dedup), so duplicates here are harmless.
"""

SCAVENGED_SITES = [
    # --- user-requested examples ---
    ("jworg", "https://www.jw.org/en/"),
    ("plumber", "https://www.plumber.com/"),
    ("insurance-scan", "https://www.insurancescan.com/"),

    # --- cruises / travel ---
    ("norwegian", "https://www.ncl.com/"),
    ("expedia", "https://www.expedia.com/"),
    ("hotelscom", "https://www.hotels.com/"),
    ("vrbo", "https://www.vrbo.com/"),
    ("tripadvisor", "https://www.tripadvisor.com/"),
    ("kayak", "https://www.kayak.com/"),
    ("skyscanner", "https://www.skyscanner.com/"),

    # --- home services / quotes ---
    ("yelp", "https://www.yelp.com/"),

    # --- insurance / finance ---
    ("esurance", "https://www.esurance.com/"),
    ("theratio", "https://www.theratio.com/"),
    ("lemonade", "https://www.lemonade.com/"),
    ("safeco", "https://www.safeco.com/"),
    ("foremost", "https://www.foremost.com/"),
    ("bankrate", "https://www.bankrate.com/"),
    ("nerdwallet", "https://www.nerdwallet.com/"),
    ("creditkarma", "https://www.creditkarma.com/"),

    # --- food / delivery / restaurants ---
    ("seamless", "https://www.seamless.com/"),
    ("opentable", "https://www.opentable.com/"),
    ("resy", "https://www.resy.com/"),
    ("toasttab", "https://www.toasttab.com/"),
    ("squareup", "https://squareup.com/us/en"),

    # --- health / wellness ---
    ("zocdoc", "https://www.zocdoc.com/"),
    ("goodrx", "https://www.goodrx.com/"),
    ("hims", "https://www.hims.com/"),
    ("hers", "https://www.hers.com/"),
    ("ro", "https://www.ro.co/"),
    ("noom", "https://www.noom.co/"),
    ("virta", "https://www.virtaclinic.com/"),
    ("anyday", "https://www.anyday.com/"),
    ("nurx", "https://www.nurx.com/"),
    ("shed", "https://shed.com/"),
    ("calm", "https://www.calm.com/"),
    ("headspace", "https://www.headspace.com/"),

    # --- fitness / gyms ---
    ("peloton", "https://www.onepeloton.com/"),
    ("equinox", "https://www.equinox.com/"),
    ("lifetime", "https://www.lifetime.com/"),

    # --- pets ---
    ("rover", "https://www.rover.com/"),
    ("wag", "https://www.wag.com/"),
    ("petco", "https://www.petco.com/"),
    ("petsmart", "https://www.petsmart.com/"),
    ("chewy", "https://www.chewy.com/"),
    ("barkbox", "https://www.barkbox.com/"),
    ("furbo", "https://www.furbo.com/"),

    # --- kids / family / education ---
    ("outschool", "https://www.outschool.com/"),
    ("brightwheel", "https://brightwheel.com/"),
    ("italki", "https://www.italki.com/"),
    ("preply", "https://www.preply.com/"),
    ("babbel", "https://www.babbel.com/"),
    ("busuu", "https://www.busuu.com/"),
    ("duolingo", "https://www.duolingo.com/"),
    ("rosetta", "https://www.rosettastone.com/"),
    ("kumon", "https://www.kumon.com/"),
    ("huntington", "https://www.huntingtonlearning.com/"),
    ("varsitytutors", "https://www.varsitytutors.com/"),
    ("skooli", "https://www.skooli.com/"),

    # --- beauty / barber / salon ---
    ("styleseat", "https://www.styleseat.com/"),
    ("fresha", "https://www.fresha.com/"),
    ("vagaro", "https://www.vagaro.com/"),
    ("sportclips", "https://www.sportclips.com/"),
    ("greatclips", "https://www.greatclips.com/"),

    # --- auto ---
    ("vroom", "https://www.vroom.com/"),
    ("autotrader", "https://www.autotrader.com/"),
    ("carfax", "https://www.carfax.com/"),

    # --- real estate ---
    ("realtor", "https://www.realtor.com/"),
    ("trulia", "https://www.trulia.com/"),
    ("compass", "https://www.compass.com/"),
    ("rentpath", "https://www.rentpath.com/"),
    ("apartmentscom", "https://www.apartments.com/"),
    ("zumper", "https://www.zumper.com/"),
    ("hotpads", "https://www.hotpads.com/"),

    # --- dating / social (phone-first) ---
    ("grindr", "https://www.grindr.com/"),
    ("happn", "https://www.happn.com/"),

    # --- misc phone-first services ---
    ("wise", "https://wise.com/"),
    ("remitly", "https://www.remitly.com/"),
    ("openphone", "https://www.openphone.com/"),
    ("grasshopper", "https://www.grasshopper.com/"),
    ("ringcentral", "https://www.ringcentral.com/"),
    ("textnow", "https://www.textnow.com/"),
    ("burner", "https://burner.app/"),
    ("truecaller", "https://www.truecaller.com/"),
    ("signal", "https://signal.org/"),
    ("mapmyrun", "https://www.mapmyrun.com/"),
    ("runkeeper", "https://runkeeper.com/"),
    ("fitbit", "https://www.fitbit.com/"),
    ("whoop", "https://whoop.com/"),
    ("ouraring", "https://ouraring.com/"),
    ("eightsleep", "https://www.eightsleep.com/"),
    ("casper", "https://casper.com/"),
    ("leesa", "https://leesa.com/"),
    ("nectar", "https://www.nectar.ai/"),
    ("helix", "https://www.helixsleep.com/"),
    ("plushbeds", "https://www.plushbeds.com/"),
    ("brooklinen", "https://www.brooklinen.com/"),
    ("quince", "https://www.quince.com/"),
    ("parachute", "https://www.parachutehome.com/"),
    ("westelm", "https://www.westelm.com/"),
    ("worldmarket", "https://www.worldmarket.com/"),
    ("homegoods", "https://www.homegoods.com/"),
    ("bedbathbeyond", "https://www.bedbathandbeyond.com/"),
    ("williams-sonoma", "https://www.williams-sonoma.com/"),
    ("cratebarrel", "https://www.crateandbarrel.com/"),
    ("potterybarn", "https://www.potterybarn.com/"),
    ("urbanoutfitters", "https://www.urbanoutfitters.com/"),
    ("freepeople", "https://www.freepeople.com/"),
    ("revolve", "https://www.revolve.com/"),
    ("shopbop", "https://www.shopbop.com/"),
    ("mytheresa", "https://www.mytheresa.com/"),
    ("net-a-porter", "https://www.net-a-porter.com/"),
    ("farfetch", "https://www.farfetch.com/"),
    ("ssense", "https://www.ssense.com/"),
    ("endclothing", "https://www.endclothing.com/"),
    ("mrporter", "https://www.mrporter.com/"),
    ("modaoperandi", "https://www.modaoperandi.com/"),
    ("theoutnet", "https://www.theoutnet.com/"),
    ("yoox", "https://www.yoox.com/"),
    ("rebag", "https://www.rebag.com/"),
    ("vinted", "https://www.vinted.com/"),
    ("depop", "https://www.depop.com/"),
    ("poshmark", "https://poshmark.com/"),
    ("thredup", "https://www.thredup.com/"),
    ("geartrade", "https://www.geartrade.com/"),
    ("grailed", "https://www.grailed.com/"),
    ("stockx", "https://www.stockx.com/"),
    ("goat", "https://www.goat.com/"),
    ("stadiumgoods", "https://www.stadiumgoods.com/"),
    ("flightclub", "https://www.flightclub.com/"),
    ("zappos", "https://www.zappos.com/"),
    ("shoebacca", "https://www.shoebacca.com/"),
    ("shoedazzle", "https://www.shoedazzle.com/"),
    ("allbirds", "https://www.allbirds.com/"),
    ("vejas", "https://www.vejas.com/"),
    ("koio", "https://www.koio.com/"),
    ("superga", "https://www.superga.com/"),
    ("palladium", "https://www.palladiumboot.com/"),
    ("nordstrom", "https://www.nordstrom.com/"),
    ("bloomingdales", "https://www.bloomingdales.com/"),
    ("saksfifth", "https://www.saksfifthavenue.com/"),
    ("neimanmarcus", "https://www.neimanmarcus.com/"),
    ("bergdorfgoodman", "https://www.bergdorfgoodman.com/"),
    ("barneys", "https://www.barneys.com/"),
    ("sephora", "https://www.sephora.com/"),
    ("ulta", "https://www.ulta.com/"),
    ("aesop", "https://www.aesop.com/"),
    ("olaplex", "https://www.olaplex.com/"),
    ("nutrafol", "https://www.nutrafol.com/"),
    ("verbhair", "https://www.verbhair.com/"),
    ("asos", "https://www.asos.com/"),
    ("zalando", "https://www.zalando.com/"),
    ("boohoo", "https://www.boohoo.com/"),
    ("nastygal", "https://www.nastygal.com/"),
    ("luckybrand", "https://www.luckybrand.com/"),
    ("gap", "https://www.gap.com/"),
    ("oldnavy", "https://www.oldnavy.com/"),
    ("bananarepublic", "https://www.bananarepublic.com/"),
    ("jcrew", "https://www.jcrew.com/"),
    ("madewell", "https://www.madewell.com/"),
    ("anntaylor", "https://www.anntaylor.com/"),
    ("talbots", "https://www.talbots.com/"),
    ("express", "https://www.express.com/"),
    ("americaneagle", "https://www.ae.com/"),
    ("hollister", "https://www.hollisterco.com/"),
    ("abercrombie", "https://www.abercrombie.com/"),
    ("victoriassecret", "https://www.victoriassecret.com/"),
    ("aerie", "https://www.aerie.com/"),
]