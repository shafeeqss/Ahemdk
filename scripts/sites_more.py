#!/usr/bin/env python3
"""More phone-first candidates (2026-12-09, overnight hunt).

Gap categories the existing six site files under-cover: restaurant chains with
phone ordering/loyalty, auto-service appointment booking, salon/barber booking,
babysitting + senior-care intake, tutoring/language, laundry/dry-cleaning pickup,
event ticketing, grocery chains, flower delivery, alcohol delivery, cannabis
dispensing, music lessons, and plant-based DTC food.

Same (name, url) shape as the other sites_*.py files; otp_batch.py dedupes by
name, so overlap with the base pool is harmless.
"""

MORE_SITES = [
    # --- restaurant chains: phone ordering / loyalty ---
    ("starbucks", "https://www.starbucks.com/"),
    ("dunkin", "https://www.dunkindonuts.com/"),
    ("chipotle", "https://www.chipotle.com/"),
    ("fiveguys", "https://www.fiveguys.com/"),
    ("shakeshack", "https://www.shakeshack.com/"),
    ("wingstop", "https://www.wingstop.com/"),
    ("popeyes", "https://www.popeyes.com/"),
    ("qdoba", "https://www.qdoba.com/"),
    ("tacobell", "https://www.tacobell.com/"),
    ("tacocat", "https://www.tacocat.com/"),
    ("deltaco", "https://www.deltaco.com/"),
    ("carlsjr", "https://www.carlsjr.com/"),
    ("jackinthebox", "https://www.jackinthebox.com/"),
    ("wendys", "https://www.wendys.com/"),
    ("sonic", "https://www.soniceats.com/"),
    ("whataburger", "https://www.whataburger.com/"),
    ("in-n-out", "https://www.in-n-out.com/"),
    ("culvers", "https://www.culvers.com/"),
    ("peets", "https://www.peets.com/"),
    ("coffeebean", "https://www.coffeebean.com/"),
    ("chatime", "https://www.chatime.com/"),
    ("gongcha", "https://www.gongcha.com/"),

    # --- auto service: appointment booking ---
    ("jiffylube", "https://www.jiffylube.com/"),
    ("firestone", "https://www.firestonecompleteautocare.com/"),
    ("discounttire", "https://www.discounttire.com/"),
    ("pennzoil", "https://www.pennzoil.com/"),
    ("valvoline", "https://www.valvoline.com/"),
    ("meineke", "https://www.meineke.com/"),
    ("take5", "https://www.take5oilchange.com/"),
    ("bigotires", "https://www.bigotires.com/"),

    # --- salon / barber booking ---
    ("supercuts", "https://www.supercuts.com/"),
    ("sallybeauty", "https://www.sallybeauty.com/"),
    ("fantasticsams", "https://www.fantasticsams.com/"),
    ("regissalons", "https://www.regissalons.com/"),

    # --- babysitting / senior care / pet ---
    ("urbansitter", "https://www.urbansitter.com/"),
    ("winnersoncall", "https://www.winnersoncall.com/"),
    ("homerhood", "https://www.homerhood.com/"),
    ("care-com", "https://www.care.com/"),
    ("petriage", "https://www.petriage.com/"),

    # --- laundry / dry cleaning pickup ---
    ("rinse", "https://www.rinselaundry.com/"),
    ("sudz", "https://www.sudz.com/"),

    # --- event ticketing ---
    ("stubhub", "https://www.stubhub.com/"),
    ("seatgeek", "https://www.seatgeek.com/"),
    ("goldstar", "https://www.goldstar.com/"),
    ("todaytix", "https://www.todaytix.com/"),
    ("vividseats", "https://www.vividseats.com/"),

    # --- grocery chains ---
    ("wegmans", "https://www.wegmans.com/"),
    ("publix", "https://www.publix.com/"),
    ("sprouts", "https://www.sprouts.com/"),
    ("winco", "https://www.wincofoods.com/"),
    ("heb", "https://www.heb.com/"),
    ("thrivemarket", "https://www.thrivemarket.com/"),

    # --- flower delivery ---
    ("1800flowers", "https://www.1800flowers.com/"),
    ("teleflora", "https://www.teleflora.com/"),
    ("proflowers", "https://www.proflowers.com/"),
    ("ftd", "https://www.ftd.com/"),

    # --- alcohol / cannabis delivery ---
    ("drizly", "https://drizly.com/"),
    ("weedmaps", "https://www.weedmaps.com/"),
    ("leafly", "https://www.leafly.com/"),

    # --- tutoring / language / music lessons ---
    ("cambly", "https://www.cambly.com/"),
    ("vipkid", "https://www.vipkid.com/"),
    ("studypool", "https://www.studypool.com/"),
    ("tutoringclub", "https://www.tutoringclub.com/"),
    ("takelessons", "https://www.takelessons.com/"),
    ("lessonface", "https://www.lessonface.com/"),

    # --- plant-based / DTC food ---
    ("beyondmeat", "https://www.beyondmeat.com/"),
    ("impossiblefoods", "https://www.impossiblefoods.com/"),
    ("gobble", "https://www.gobble.com/"),
    ("misfitsmarket", "https://www.misfitsmarket.com/"),
    ("bluedome", "https://www.bluedome.com/"),
    ("oddseed", "https://www.oddseed.com/"),
]