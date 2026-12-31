"""Costume roles. Hand-mirrored with COSTUME_ROLES in prompt-builder.js.

A role keeps the character (name, hair, eyes, glasses) and replaces the outfit.
It is not the species / race toggle. Swim, lingerie, leisure, and nude scopes
still own the clothes.
"""
from __future__ import annotations

import random

_ACTIVE = ""
_KEEP: set[str] = set()

ROLES: list[dict] = [
    {
        "id": "viking",
        "label": "Viking",
        "tags": "fur_trim, bikini_armor, chainmail, cloak, bracers, boots, thighhighs, cleavage, bare_shoulders, revealing_clothes, holding_axe",
        "male": "fur_trim, loincloth, cloak, bracers, boots, bare_shoulders, holding_axe",
    },
    {
        "id": "medieval_knight",
        "label": "Medieval knight",
        "tags": "knight, bikini_armor, chainmail, cape, gauntlets, pauldrons, thighhighs, high_heels, cleavage, bare_shoulders, revealing_clothes, holding_sword, shield",
        "male": "knight, cape, gauntlets, pauldrons, loincloth, bare_shoulders, holding_sword, shield",
    },
    {
        "id": "pirate",
        "label": "Pirate",
        "tags": "pirate, tricorn, crop_top, miniskirt, belt, boots, thighhighs, cleavage, bare_shoulders, revealing_clothes, holding_sword",
        "male": "pirate, tricorn, open_shirt, shorts, belt, boots, bare_shoulders, holding_sword",
    },
    {
        "id": "samurai",
        "label": "Samurai",
        "tags": "samurai, bikini_armor, chainmail, thighhighs, cleavage, bare_shoulders, revealing_clothes, holding_katana",
        "male": "samurai, loincloth, bare_shoulders, holding_katana",
    },
    {
        "id": "witch",
        "label": "Witch",
        "tags": "witch, witch_hat, leotard, cape, cleavage, thighhighs, high_heels, bare_shoulders, revealing_clothes, holding_staff",
        "male": "witch, witch_hat, loincloth, cape, bare_shoulders, holding_staff",
        "places": [
            "forest, outdoors, night",
            "cave, indoors",
            "castle, indoors",
            "cottage, indoors, night",
        ],
        "poses": ["standing", "sitting", "casting_spell", "leaning_forward"],
        "expressions": ["smirk", "seductive_smile", "serious", "grin"],
        "lights": ["moonlight", "dimly_lit", "cinematic_lighting", "candlelight"],
    },
    {
        "id": "mage",
        "label": "Mage",
        "tags": "wizard, leotard, wizard_hat, cape, cleavage, thighhighs, high_heels, bare_shoulders, revealing_clothes, holding_staff",
        "male": "wizard, wizard_hat, cape, loincloth, bare_shoulders, holding_staff",
    },
    {
        "id": "royal",
        "label": "Royal",
        "tags": "gown, side_slit, cleavage, bare_shoulders, crown, cape, jewelry, elbow_gloves, thighhighs, high_heels, necklace, revealing_clothes",
        "male": "loincloth, cape, crown, bare_shoulders, boots, jewelry",
    },
    {
        "id": "cowboy",
        "label": "Cowboy",
        "tags": "cowboy, cowboy_hat, crop_top, denim_shorts, boots, belt, neckerchief, thighhighs, cleavage, bare_shoulders, revealing_clothes, holding_gun",
        "male": "cowboy, cowboy_hat, open_shirt, jeans, boots, belt, neckerchief, bare_shoulders, holding_gun",
    },
    {
        "id": "ninja",
        "label": "Ninja",
        "tags": "ninja, leotard, scarf, fingerless_gloves, thighhighs, high_heels, cleavage, bare_shoulders, revealing_clothes, holding_dagger",
        "male": "ninja, loincloth, scarf, fingerless_gloves, bare_shoulders, holding_dagger",
    },
    {
        "id": "barbarian",
        "label": "Barbarian",
        "tags": "barbarian, fur_trim, bikini_armor, chainmail, bracers, boots, thighhighs, cleavage, bare_shoulders, revealing_clothes, holding_axe",
        "male": "barbarian, fur_trim, loincloth, bracers, boots, bare_shoulders, holding_axe",
    },
    {
        "id": "priestess",
        "label": "Priestess",
        "tags": "priestess, leotard, circlet, gold_trim, cleavage, thighhighs, high_heels, bare_shoulders, revealing_clothes, sandals",
    },
    {
        "id": "steampunk",
        "label": "Steampunk",
        "tags": "steampunk, goggles_on_head, corset, leotard, thighhighs, high_heels, cleavage, bare_shoulders, revealing_clothes, gears",
        "male": "steampunk, goggles_on_head, open_shirt, vest, pants, boots, bare_shoulders, gears",
    },
    {
        "id": "valkyrie",
        "label": "Valkyrie",
        "tags": "valkyrie, bikini_armor, chainmail, cape, bracers, thighhighs, high_heels, cleavage, bare_shoulders, revealing_clothes, holding_spear",
        "male": "valkyrie, cape, bracers, loincloth, bare_shoulders, holding_spear",
    },
    {
        "id": "paladin",
        "label": "Paladin",
        "tags": "paladin, bikini_armor, chainmail, cape, gauntlets, thighhighs, high_heels, cleavage, bare_shoulders, revealing_clothes, holding_sword",
        "male": "paladin, cape, gauntlets, loincloth, bare_shoulders, holding_sword",
    },
    {
        "id": "gladiator",
        "label": "Gladiator",
        "tags": "gladiator, bikini_armor, chainmail, sandals, cape, bracers, thighhighs, cleavage, bare_shoulders, revealing_clothes, holding_sword",
        "male": "gladiator, loincloth, sandals, cape, bracers, bare_shoulders, holding_sword",
    },
    {
        "id": "cyberpunk",
        "label": "Cyberpunk",
        "tags": "cyberpunk, leotard, jacket, techwear, thighhighs, high_heels, cleavage, bare_shoulders, revealing_clothes, fingerless_gloves",
    },
    {
        "id": "assassin",
        "label": "Assassin",
        "tags": "assassin, hood, cloak, leotard, thighhighs, high_heels, cleavage, bare_shoulders, revealing_clothes, holding_dagger",
        "male": "assassin, hood, cloak, loincloth, bare_shoulders, holding_dagger",
    },
    {
        "id": "spartan",
        "label": "Spartan",
        "tags": "spartan, bikini_armor, chainmail, cape, sandals, bracers, thighhighs, cleavage, bare_shoulders, revealing_clothes, holding_spear",
        "male": "spartan, cape, sandals, bracers, loincloth, bare_shoulders, holding_spear",
    },
    {
        "id": "ronin",
        "label": "Ronin",
        "tags": "ronin, kimono, off_shoulder, cleavage, thighhighs, bare_shoulders, revealing_clothes, holding_katana, sandals",
        "male": "ronin, kimono, bare_shoulders, holding_katana, sandals",
    },
    {
        "id": "superhero",
        "label": "Superhero",
        "tags": "superhero, highleg_leotard, cape, gloves, thighhighs, high_heels, cleavage, bare_shoulders, revealing_clothes, belt",
        "male": "superhero, cape, loincloth, gloves, bare_shoulders, belt",
    },
    {
        "id": "musketeer",
        "label": "Musketeer",
        "tags": "musketeer, hat, feather, cape, leotard, cleavage, bare_shoulders, thighhighs, high_heels, revealing_clothes, holding_sword",
        "male": "musketeer, hat, feather, cape, loincloth, bare_shoulders, holding_sword",
    },
    {
        "id": "archer",
        "label": "Archer",
        "tags": "archer, crop_top, miniskirt, cloak, quiver, thighhighs, cleavage, bare_shoulders, revealing_clothes, holding_bow_(weapon)",
        "male": "archer, cloak, loincloth, quiver, bare_shoulders, holding_bow_(weapon)",
    },
    {
        "id": "druid",
        "label": "Druid",
        "tags": "druid, leotard, cloak, circlet, leaf, cleavage, bare_shoulders, thighhighs, revealing_clothes, holding_staff",
        "male": "druid, loincloth, cloak, circlet, leaf, bare_shoulders, holding_staff",
    },
    {
        "id": "necromancer",
        "label": "Necromancer",
        "tags": "necromancer, leotard, hood, cape, cleavage, bare_shoulders, thighhighs, revealing_clothes, holding_staff, skull",
        "male": "necromancer, loincloth, hood, cape, bare_shoulders, holding_staff, skull",
    },
    {
        "id": "elf",
        "label": "Elf",
        "tags": "elf, pointy_ears, leotard, cloak, leaf, cleavage, bare_shoulders, thighhighs, revealing_clothes",
        "male": "elf, pointy_ears, loincloth, cloak, leaf, bare_shoulders",
    },
    {
        "id": "high_elf",
        "label": "High elf",
        "tags": "elf, pointy_ears, evening_gown, side_slit, cleavage, circlet, cape, jewelry, bare_shoulders, thighhighs, high_heels, revealing_clothes",
        "male": "elf, pointy_ears, cape, loincloth, circlet, bare_shoulders, jewelry",
    },
    {
        "id": "dark_elf",
        "label": "Dark elf",
        "tags": "dark_elf, elf, pointy_ears, bikini_armor, chainmail, cape, jewelry, cleavage, bare_shoulders, thighhighs, revealing_clothes",
        "male": "dark_elf, elf, pointy_ears, loincloth, cape, jewelry, bare_shoulders",
    },
    {
        "id": "fairy",
        "label": "Fairy",
        "tags": "fairy, fairy_wings, pointy_ears, leotard, circlet, cleavage, bare_shoulders, revealing_clothes",
        "male": "fairy, fairy_wings, pointy_ears, loincloth, cape, bare_shoulders",
    },
    {
        "id": "angel",
        "label": "Angel",
        "tags": "angel, angel_wings, halo, leotard, cape, cleavage, bare_shoulders, thighhighs, revealing_clothes",
        "male": "angel, angel_wings, halo, loincloth, cape, bare_shoulders",
    },
    {
        "id": "demon",
        "label": "Demon",
        "tags": "demon, demon_horns, demon_wings, leotard, cape, jewelry, cleavage, bare_shoulders, thighhighs, revealing_clothes",
        "male": "demon, demon_horns, demon_wings, loincloth, cape, jewelry, bare_shoulders",
    },
    {
        "id": "vampire",
        "label": "Vampire",
        "tags": "vampire, fangs, cape, dress, side_slit, cleavage, jewelry, choker, thighhighs, high_heels, bare_shoulders, revealing_clothes",
        "male": "vampire, fangs, cape, open_shirt, pants, boots, bare_shoulders",
    },
    {
        "id": "mermaid",
        "label": "Mermaid",
        "tags": "mermaid, bikini, seashell, jewelry, necklace, bare_shoulders, cleavage, revealing_clothes",
        "male": "mermaid, loincloth, jewelry, seashell, bare_shoulders",
    },
    {
        "id": "dragon",
        "label": "Dragon",
        "tags": "dragon_horns, scales, bikini_armor, chainmail, cape, jewelry, cleavage, bare_shoulders, thighhighs, revealing_clothes",
        "male": "dragon_horns, scales, cape, loincloth, bracers, jewelry, bare_shoulders",
    },
    {
        "id": "ranger",
        "label": "Ranger",
        "tags": "ranger, hood, cloak, crop_top, miniskirt, quiver, cleavage, bare_shoulders, thighhighs, revealing_clothes, holding_bow_(weapon)",
        "male": "ranger, hood, cloak, loincloth, quiver, bare_shoulders, holding_bow_(weapon)",
    },
    {
        "id": "bard",
        "label": "Bard",
        "tags": "bard, hat, feather, leotard, cape, cleavage, bare_shoulders, thighhighs, revealing_clothes, holding_lute",
        "male": "bard, hat, feather, cape, loincloth, bare_shoulders, holding_lute",
    },
    {
        "id": "cleric",
        "label": "Cleric",
        "tags": "cleric, leotard, circlet, cleavage, bare_shoulders, thighhighs, sandals, revealing_clothes, holding_staff",
        "male": "cleric, loincloth, circlet, bare_shoulders, sandals, holding_staff",
    },
    {
        "id": "monk",
        "label": "Monk",
        "tags": "monk, leotard, sash, sandals, prayer_beads, cleavage, bare_shoulders, midriff, revealing_clothes",
        "male": "monk, loincloth, sash, sandals, prayer_beads, bare_shoulders",
    },
    {
        "id": "warlock",
        "label": "Warlock",
        "tags": "warlock, leotard, hood, cloak, cleavage, bare_shoulders, thighhighs, revealing_clothes, holding_staff",
        "male": "warlock, loincloth, hood, cloak, bare_shoulders, holding_staff",
    },
    {
        "id": "sorcerer",
        "label": "Sorcerer",
        "tags": "sorcerer, leotard, detached_sleeves, cape, gold_trim, cleavage, bare_shoulders, thighhighs, revealing_clothes, holding_staff",
        "male": "sorcerer, loincloth, detached_sleeves, cape, gold_trim, bare_shoulders, holding_staff",
    },
    {
        "id": "rogue",
        "label": "Rogue",
        "tags": "rogue, hood, leotard, cloak, cleavage, bare_shoulders, thighhighs, high_heels, revealing_clothes, holding_dagger",
        "male": "rogue, hood, cloak, loincloth, bare_shoulders, holding_dagger",
    },
    {
        "id": "fighter",
        "label": "Fighter",
        "tags": "fighter, bikini_armor, chainmail, cape, cleavage, bare_shoulders, thighhighs, high_heels, revealing_clothes, holding_sword",
        "male": "fighter, loincloth, cape, bare_shoulders, holding_sword",
    },
    {
        "id": "artificer",
        "label": "Artificer",
        "tags": "artificer, goggles_on_head, leotard, apron, gloves, cleavage, bare_shoulders, thighhighs, revealing_clothes, gears",
        "male": "artificer, goggles_on_head, loincloth, apron, gloves, bare_shoulders, gears",
    },
    {
        "id": "tiefling",
        "label": "Tiefling",
        "tags": "tiefling, demon_horns, pointy_ears, demon_tail, cloak, leotard, cleavage, bare_shoulders, thighhighs, revealing_clothes",
        "male": "tiefling, demon_horns, pointy_ears, demon_tail, cloak, loincloth, bare_shoulders",
    },
    {
        "id": "astronaut",
        "label": "Astronaut",
        "tags": "astronaut, plugsuit, leotard, gloves, boots, cleavage, bare_shoulders, revealing_clothes",
        "male": "astronaut, loincloth, gloves, boots, bare_shoulders",
    },
    {
        "id": "pilot",
        "label": "Pilot",
        "tags": "pilot, leotard, jacket, goggles_on_head, cleavage, bare_shoulders, thighhighs, high_heels, revealing_clothes",
        "male": "pilot, goggles_on_head, open_shirt, pants, gloves, boots, bare_shoulders",
    },
    {
        "id": "space_marine",
        "label": "Space marine",
        "tags": "space_marine, bikini_armor, chainmail, pauldrons, gauntlets, cape, cleavage, bare_shoulders, thighhighs, high_heels, revealing_clothes, holding_gun",
        "male": "space_marine, loincloth, pauldrons, gauntlets, cape, bare_shoulders, holding_gun",
    },
    {
        "id": "android",
        "label": "Android",
        "tags": "android, mechanical_parts, joints, highleg_leotard, cleavage, bare_shoulders, revealing_clothes",
        "male": "android, mechanical_parts, joints, loincloth, bare_shoulders",
    },
    {
        "id": "cyborg",
        "label": "Cyborg",
        "tags": "cyborg, mechanical_parts, highleg_leotard, jacket, cleavage, bare_shoulders, thighhighs, high_heels, revealing_clothes",
        "male": "cyborg, mechanical_parts, loincloth, bare_shoulders",
    },
    {
        "id": "bounty_hunter",
        "label": "Bounty hunter",
        "tags": "bounty_hunter, coat, leotard, goggles_on_head, cleavage, bare_shoulders, thighhighs, high_heels, revealing_clothes, holding_gun",
        "male": "bounty_hunter, coat, open_shirt, pants, goggles_on_head, boots, bare_shoulders, holding_gun",
    },
    {
        "id": "star_knight",
        "label": "Star knight",
        "tags": "leotard, cape, lightsaber, holding_lightsaber, cleavage, bare_shoulders, thighhighs, high_heels, revealing_clothes",
        "male": "loincloth, cape, lightsaber, holding_lightsaber, bare_shoulders",
    },
    {
        "id": "fleet_officer",
        "label": "Fleet officer",
        "tags": "leotard, peaked_cap, gloves, cape, cleavage, bare_shoulders, thighhighs, high_heels, revealing_clothes",
        "male": "peaked_cap, loincloth, gloves, cape, bare_shoulders",
    },
    {
        "id": "mummy",
        "label": "Mummy",
        "tags": "mummy, bandages, bikini, egyptian, usekh, jewelry, cleavage, bare_shoulders, revealing_clothes, sandals, holding_staff",
        "male": "mummy, bandages, loincloth, egyptian, usekh, jewelry, bare_shoulders, sandals, holding_staff",
        "places": ["desert, pyramid, outdoors", "ruins, tomb, outdoors", "dungeon, torch, indoors", "cave, torch, indoors"],
        "poses": ["standing", "walking", "reaching", "arms_at_sides"],
        "expressions": ["expressionless", "half-closed_eyes", "serious", "empty_stare"],
        "lights": ["sunlight", "cinematic_lighting", "dimly_lit", "dramatic_lighting"],
    },
    {
        "id": "succubus",
        "label": "Succubus",
        "tags": "succubus, demon_horns, demon_wings, demon_tail, pointy_ears, leotard, thighhighs, high_heels, choker, cleavage, bare_shoulders, revealing_clothes",
        "male": "incubus, demon_horns, demon_wings, demon_tail, pointy_ears, open_shirt, pants, jewelry, bare_shoulders",
        "places": ["bedroom, on_bed, indoors", "throne_room, indoors", "nightclub, spotlight", "castle, indoors"],
        "poses": ["sitting", "leaning_forward", "contrapposto", "kneeling"],
        "expressions": ["seductive_smile", "smirk", "half-closed_eyes", "smile"],
        "lights": ["dimly_lit", "candlelight", "rim_lighting", "cinematic_lighting"],
    },
    {
        "id": "stripper",
        "label": "Stripper",
        "tags": "stripper, micro_bikini, high_heels, choker, garter_straps, elbow_gloves, cleavage, bare_shoulders, revealing_clothes",
        "male": "stripper, harness, collar, shorts, boots, bare_shoulders",
        "places": ["nightclub, stripper_pole, spotlight", "stage, spotlight", "nightclub, pole", "stage, curtain"],
        "poses": ["dancing", "pole_dancing", "leaning_forward", "contrapposto"],
        "expressions": ["seductive_smile", "wink", "smile", "half-closed_eyes"],
        "lights": ["spotlight", "rim_lighting", "dimly_lit", "cinematic_lighting"],
    },
    {
        "id": "soldier",
        "label": "Soldier",
        "tags": "soldier, bikini_armor, chainmail, dog_tags, boots, thighhighs, cleavage, bare_shoulders, revealing_clothes, holding_gun",
        "male": "soldier, loincloth, dog_tags, boots, bare_shoulders, holding_gun",
        "places": ["ruins, outdoors", "rooftop, outdoors", "street, outdoors", "warehouse, indoors"],
        "poses": ["standing", "walking", "aiming", "kneeling"],
        "expressions": ["serious", "determined", "confident", "frown"],
        "lights": ["sunlight", "cinematic_lighting", "dramatic_lighting", "overcast"],
    },
    {
        "id": "policewoman",
        "label": "Policewoman",
        "tags": "policewoman, crop_top, miniskirt, peaked_cap, cleavage, bare_shoulders, thighhighs, high_heels, belt, revealing_clothes, holding_handcuffs",
        "male": "policeman, police_uniform, peaked_cap, gloves, belt, holding_handcuffs",
        "places": ["street, crosswalk, outdoors", "alley, outdoors", "office, indoors", "police_station, indoors"],
        "poses": ["standing", "walking", "hands_on_hips", "salute"],
        "expressions": ["serious", "confident", "smile", "frown"],
        "lights": ["sunlight", "daylight", "soft_lighting", "cinematic_lighting"],
    },
    {
        "id": "office_lady",
        "label": "Office lady",
        "tags": "office_lady, white_shirt, miniskirt, partially_unbuttoned, cleavage, bare_shoulders, thighhighs, high_heels, id_card, revealing_clothes",
        "male": "salaryman, business_suit, necktie, dress_shirt, id_card",
        "places": ["office, desk, indoors", "office, laptop, indoors", "elevator, indoors", "meeting_room, indoors"],
        "poses": ["sitting", "standing", "walking", "leaning_forward"],
        "expressions": ["smile", "light_smile", "serious", "confident"],
        "lights": ["window_light", "soft_lighting", "fluorescent_lighting", "daylight"],
    },
    {
        "id": "ghost",
        "label": "Ghost",
        "tags": "ghost, translucent, white_dress, side_slit, cleavage, bare_shoulders, revealing_clothes, barefoot",
        "male": "ghost, translucent, robe, barefoot",
        "places": ["graveyard, tombstone, night, outdoors", "forest, fog, night, outdoors", "church, night, indoors", "ruins, fog, night, outdoors"],
        "poses": ["floating", "standing", "reaching", "sitting"],
        "expressions": ["expressionless", "half-closed_eyes", "serene", "sad"],
        "lights": ["moonlight", "dimly_lit", "backlighting", "cinematic_lighting"],
    },
    {
        "id": "zombie",
        "label": "Zombie",
        "tags": "zombie, torn_dress, dirty_clothes, cleavage, bare_shoulders, revealing_clothes, bandage, barefoot",
        "male": "zombie, torn_clothes, dirty_clothes, shirt, shorts, bandage, barefoot, bare_shoulders",
        "places": ["street, night, outdoors", "alley, night, outdoors", "graveyard, night, outdoors", "hospital, indoors"],
        "poses": ["walking", "standing", "reaching", "leaning_forward"],
        "expressions": ["expressionless", "half-closed_eyes", "open_mouth", "empty_stare"],
        "lights": ["moonlight", "dimly_lit", "dramatic_lighting", "fluorescent_lighting"],
    },
    {
        "id": "wraith",
        "label": "Wraith",
        "tags": "wraith, hood, cloak, leotard, tattered_clothes, cleavage, bare_shoulders, revealing_clothes, holding_scythe",
        "male": "wraith, hood, cloak, loincloth, tattered_clothes, bare_shoulders, holding_scythe",
        "places": ["ruins, fog, night, outdoors", "graveyard, night, outdoors", "dungeon, indoors", "forest, fog, night, outdoors"],
        "poses": ["floating", "standing", "reaching", "walking"],
        "expressions": ["expressionless", "serious", "half-closed_eyes", "glare"],
        "lights": ["moonlight", "dimly_lit", "backlighting", "cinematic_lighting"],
    },
    {
        "id": "skeleton",
        "label": "Skeleton",
        "tags": "skeleton, bikini_armor, chainmail, hood, cleavage, bare_shoulders, revealing_clothes, holding_staff",
        "male": "skeleton, chainmail, hood, loincloth, bare_shoulders, holding_staff",
        "places": ["dungeon, indoors", "graveyard, night, outdoors", "crypt, indoors", "ruins, outdoors"],
        "poses": ["standing", "sitting", "walking", "reaching"],
        "expressions": ["grin", "expressionless", "open_mouth", "smile"],
        "lights": ["dimly_lit", "moonlight", "dramatic_lighting", "candlelight"],
    },
    {
        "id": "jiangshi",
        "label": "Jiangshi",
        "tags": "jiangshi, ofuda, dress, side_slit, cleavage, bare_shoulders, thighhighs, high_heels, hat, revealing_clothes, arms_outstretched",
        "male": "jiangshi, ofuda, open_shirt, shorts, hat, bare_shoulders, arms_outstretched",
        "places": ["shrine, night, outdoors", "graveyard, night, outdoors", "forest, night, outdoors", "temple, indoors"],
        "poses": ["standing", "walking", "jumping", "arms_outstretched"],
        "expressions": ["expressionless", "glare", "open_mouth", "serious"],
        "lights": ["moonlight", "dimly_lit", "cinematic_lighting", "backlighting"],
    },
    {
        "id": "nurse",
        "label": "Nurse",
        "tags": "nurse, white_dress, side_slit, cleavage, nurse_cap, thighhighs, high_heels, stethoscope, bare_shoulders, revealing_clothes",
        "male": "nurse, open_shirt, shorts, nurse_cap, stethoscope, bare_shoulders",
        "places": ["hospital, indoors", "clinic, indoors", "hospital, bed, indoors", "laboratory, indoors"],
        "poses": ["standing", "sitting", "leaning_forward", "walking"],
        "expressions": ["smile", "light_smile", "serious", "blush"],
        "lights": ["fluorescent_lighting", "soft_lighting", "window_light", "bright_lighting"],
    },
    {
        "id": "maid",
        "label": "Maid",
        "tags": "maid, maid_headdress, highleg_leotard, apron, wrist_cuffs, cleavage, bare_shoulders, thighhighs, high_heels, revealing_clothes, holding_tray",
        "male": "butler, tuxedo, gloves, bowtie",
        "places": ["mansion, indoors", "kitchen, indoors", "dining_room, indoors", "bedroom, indoors"],
        "poses": ["standing", "curtsey", "walking", "leaning_forward"],
        "expressions": ["smile", "blush", "light_smile", "open_mouth"],
        "lights": ["window_light", "soft_lighting", "warm_lighting", "daylight"],
    },
    {
        "id": "teacher",
        "label": "Teacher",
        "tags": "teacher, blouse, miniskirt, partially_unbuttoned, cleavage, bare_shoulders, thighhighs, high_heels, revealing_clothes, holding_book",
        "male": "teacher, dress_shirt, necktie, holding_book",
        "places": ["classroom, chalkboard, indoors", "lecture_hall, indoors", "library, bookshelf, indoors", "classroom, desk, indoors"],
        "poses": ["standing", "sitting", "pointing", "leaning_forward"],
        "expressions": ["smile", "serious", "confident", "light_smile"],
        "lights": ["window_light", "daylight", "soft_lighting", "fluorescent_lighting"],
    },
    {
        "id": "waitress",
        "label": "Waitress",
        "tags": "waitress, dress, side_slit, cleavage, waist_apron, thighhighs, high_heels, bare_shoulders, revealing_clothes, holding_tray",
        "male": "waiter, shirt, pants, waist_apron",
        "places": ["cafe, indoors", "restaurant, indoors", "bar, indoors", "diner, indoors"],
        "poses": ["standing", "walking", "leaning_forward", "sitting"],
        "expressions": ["smile", "light_smile", "wink", "open_mouth"],
        "lights": ["warm_lighting", "soft_lighting", "window_light", "dimly_lit"],
    },
    {
        "id": "flight_attendant",
        "label": "Flight attendant",
        "tags": "flight_attendant, dress, scarf, side_slit, cleavage, thighhighs, high_heels, hat, bare_shoulders, revealing_clothes",
        "male": "flight_attendant, suit, necktie, peaked_cap",
        "places": ["airplane_interior, indoors", "airport, indoors", "airplane_interior, window", "airport, outdoors"],
        "poses": ["standing", "walking", "sitting", "leaning_forward"],
        "expressions": ["smile", "light_smile", "polite_smile", "confident"],
        "lights": ["fluorescent_lighting", "window_light", "soft_lighting", "daylight"],
    },
    {
        "id": "firefighter",
        "label": "Firefighter",
        "tags": "firefighter, crop_top, shorts, gloves, boots, suspenders, cleavage, bare_shoulders, midriff, revealing_clothes, holding_axe",
        "male": "firefighter, open_shirt, shorts, gloves, boots, suspenders, bare_shoulders, holding_axe",
        "places": ["street, fire, smoke, outdoors", "building, fire, outdoors", "fire_station, indoors", "alley, smoke, outdoors"],
        "poses": ["standing", "running", "crouching", "walking"],
        "expressions": ["serious", "determined", "confident", "shouting"],
        "lights": ["dramatic_lighting", "firelight", "cinematic_lighting", "backlighting"],
    },
    {
        "id": "detective",
        "label": "Detective",
        "tags": "detective, trench_coat, crop_top, miniskirt, fedora, cleavage, bare_shoulders, thighhighs, high_heels, revealing_clothes",
        "male": "detective, trench_coat, open_shirt, pants, fedora, bare_shoulders",
        "places": ["alley, night, outdoors", "office, indoors", "street, rain, outdoors", "cafe, indoors"],
        "poses": ["standing", "sitting", "walking", "leaning_forward"],
        "expressions": ["serious", "smirk", "pensive", "confident"],
        "lights": ["dimly_lit", "cinematic_lighting", "neon_lights", "window_light"],
    },
    {
        "id": "idol",
        "label": "Idol",
        "tags": "idol, frilled_dress, cleavage, bare_shoulders, revealing_clothes, thighhighs, high_heels, hair_ornament, holding_microphone",
        "places": ["stage, spotlight", "concert, stage, spotlight", "recording_studio, indoors", "stage, confetti"],
        "poses": ["singing", "dancing", "standing", "jumping"],
        "expressions": ["smile", "wink", "open_mouth", "happy"],
        "lights": ["spotlight", "stage_lights", "colorful_lighting", "rim_lighting"],
    },
    {
        "id": "magical_girl",
        "label": "Magical girl",
        "tags": "magical_girl, frilled_dress, cleavage, bare_shoulders, revealing_clothes, gloves, boots, tiara, holding_wand",
        "places": ["cityscape, outdoors", "rooftop, outdoors", "street, outdoors", "sky, outdoors"],
        "poses": ["standing", "jumping", "flying", "fighting_stance"],
        "expressions": ["determined", "smile", "serious", "confident"],
        "lights": ["sunlight", "dramatic_lighting", "sparkle", "backlighting"],
    },
    {
        "id": "nun",
        "label": "Nun",
        "tags": "nun, leotard, veil, cross, cleavage, bare_shoulders, thighhighs, high_heels, revealing_clothes",
        "places": ["church, indoors", "chapel, indoors", "garden, outdoors", "church, pews, indoors"],
        "poses": ["standing", "sitting", "kneeling", "walking"],
        "expressions": ["serene", "smile", "pensive", "expressionless"],
        "lights": ["window_light", "soft_lighting", "candlelight", "daylight"],
    },
    {
        "id": "shrine_maiden",
        "label": "Shrine maiden",
        "tags": "miko, highleg_leotard, detached_sleeves, cleavage, bare_shoulders, midriff, thighhighs, high_heels, revealing_clothes, gohei",
        "places": ["shrine, torii, outdoors", "temple, indoors", "forest, shrine, outdoors", "shrine, stairs, outdoors"],
        "poses": ["standing", "sitting", "walking", "dancing"],
        "expressions": ["smile", "serene", "serious", "light_smile"],
        "lights": ["daylight", "sunlight", "dappled_sunlight", "soft_lighting"],
    },
    {
        "id": "gyaru",
        "label": "Gyaru",
        "tags": "gyaru, crop_top, miniskirt, loose_socks, platform_footwear, necklace, cleavage, bare_shoulders, midriff, revealing_clothes",
        "places": ["street, outdoors", "shopping_mall, indoors", "cafe, indoors", "beach, outdoors"],
        "poses": ["standing", "sitting", "contrapposto", "walking"],
        "expressions": ["smile", "wink", "grin", "v"],
        "lights": ["sunlight", "daylight", "neon_lights", "soft_lighting"],
    },
    {
        "id": "lifeguard",
        "label": "Lifeguard",
        "tags": "lifeguard, bikini, whistle, barefoot, cleavage, bare_shoulders, revealing_clothes",
        "male": "lifeguard, swim_briefs, whistle, barefoot, bare_shoulders",
        "places": ["beach, ocean, outdoors", "pool, outdoors", "beach, lifeguard_tower, outdoors", "poolside, outdoors"],
        "poses": ["standing", "sitting", "walking", "running"],
        "expressions": ["smile", "serious", "confident", "light_smile"],
        "lights": ["sunlight", "bright_sunlight", "daylight", "golden_hour"],
    },
    {
        "id": "scientist",
        "label": "Scientist",
        "tags": "scientist, lab_coat, highleg_leotard, goggles_on_head, cleavage, bare_shoulders, revealing_clothes, holding_clipboard",
        "male": "scientist, lab_coat, open_shirt, pants, goggles_on_head, bare_shoulders, holding_clipboard",
        "places": ["laboratory, indoors", "laboratory, test_tube, indoors", "classroom, indoors", "library, indoors"],
        "poses": ["standing", "sitting", "leaning_forward", "looking_at_viewer"],
        "expressions": ["smile", "serious", "curious", "surprised"],
        "lights": ["fluorescent_lighting", "soft_lighting", "backlighting", "bright_lighting"],
    },
    {
        "id": "bride",
        "label": "Bride",
        "tags": "bride, wedding_dress, side_slit, cleavage, bare_shoulders, veil, elbow_gloves, thighhighs, high_heels, revealing_clothes, holding_bouquet",
        "male": "groom, tuxedo, bowtie, boutonniere",
        "places": ["church, indoors", "garden, flower, outdoors", "ballroom, indoors", "chapel, indoors"],
        "poses": ["standing", "walking", "sitting", "dancing"],
        "expressions": ["smile", "blush", "happy", "serene"],
        "lights": ["window_light", "soft_lighting", "golden_hour", "warm_lighting"],
    },
    {
        "id": "cheerleader",
        "label": "Cheerleader",
        "tags": "cheerleader, pleated_skirt, crop_top, sneakers, pom_poms, cleavage, bare_shoulders, midriff, revealing_clothes",
        "male": "cheerleader, shirt, shorts, sneakers, pom_poms",
        "places": ["stadium, outdoors", "gym, indoors", "field, outdoors", "street, outdoors"],
        "poses": ["jumping", "standing", "cheering", "arms_up"],
        "expressions": ["smile", "open_mouth", "happy", "wink"],
        "lights": ["sunlight", "daylight", "spotlight", "bright_lighting"],
    },
    {
        "id": "yakuza",
        "label": "Yakuza",
        "tags": "yakuza, kimono, off_shoulder, cleavage, tattoo, necklace, thighhighs, high_heels, bare_shoulders, revealing_clothes",
        "male": "yakuza, open_shirt, pants, tattoo, necklace, bare_shoulders",
        "places": ["alley, night, outdoors", "bar, indoors", "office, indoors", "street, night, outdoors"],
        "poses": ["standing", "sitting", "walking", "arms_crossed"],
        "expressions": ["smirk", "serious", "grin", "confident"],
        "lights": ["dimly_lit", "neon_lights", "cinematic_lighting", "warm_lighting"],
    },
]

_BY_ID = {r["id"]: r for r in ROLES}
_HARD = {"swimwear", "lingerie", "leisure", "nude"}

# Realm fallback is only for roles that have no places of their own.
# A role that already lists places keeps those places. Fantasy still marks
# monster partners even when the place list is the role's own.
_FANTASY_IDS = {
    "viking", "medieval_knight", "pirate", "samurai", "mage", "royal", "ninja",
    "barbarian", "priestess", "valkyrie", "paladin", "gladiator", "assassin",
    "spartan", "ronin", "musketeer", "archer", "druid", "necromancer", "elf",
    "high_elf", "dark_elf", "fairy", "angel", "demon", "vampire", "mermaid",
    "dragon", "ranger", "bard", "cleric", "monk", "warlock", "sorcerer", "rogue",
    "fighter", "tiefling", "witch", "mummy", "succubus", "ghost", "zombie",
    "wraith", "skeleton", "jiangshi", "shrine_maiden", "magical_girl", "nun",
}
_SCIFI_IDS = {
    "astronaut", "pilot", "space_marine", "android", "cyborg", "bounty_hunter",
    "star_knight", "fleet_officer",
}
_STREET_IDS = {"cowboy", "steampunk", "cyberpunk", "superhero", "artificer"}
ROLE_REALM = {rid: "fantasy" for rid in _FANTASY_IDS}
ROLE_REALM.update({rid: "scifi" for rid in _SCIFI_IDS})
ROLE_REALM.update({rid: "street" for rid in _STREET_IDS})
# A light named in the place string is the one the settler keeps.
# Cinematic and dramatic grades get replaced by sunlight or soft light.
BAKED_LIGHTS = (
    "dappled_sunlight",
    "golden_hour",
    "candlelight",
    "window_light",
    "warm_lighting",
    "natural_lighting",
    "neon_lights",
    "moonlight",
    "sunlight",
    "daylight",
    "spotlight",
    "firelight",
)
REALM_PLACES = {
    "fantasy": [
        "dungeon, torch, candlelight, indoors, chains",
        "cave, candlelight, indoors, stalactite, crystals",
        "castle, throne, window_light, indoors, banner",
        "ruins, sunlight, outdoors, pillar, vines",
        "forest, night, moonlight, outdoors, fireflies",
        "tavern, warm_lighting, indoors, fireplace, mug",
        "meadow, sunlight, outdoors, wildflower",
        "cliff, golden_hour, outdoors, wind",
        "waterfall, sunlight, outdoors, mist",
        "mountain, daylight, outdoors, path",
        "temple, candlelight, indoors, altar, statue",
        "crypt, candlelight, indoors, skull, coffin",
        "tower, window_light, indoors, stained_glass",
        "courtyard, castle, daylight, outdoors, fountain",
        "harbor, ship, golden_hour, outdoors, sail",
        "village, daylight, outdoors, well",
        "market, warm_lighting, outdoors, lantern, stall",
        "bridge, river, golden_hour, outdoors",
        "lake, mist, moonlight, night, outdoors",
        "swamp, fog, daylight, outdoors, dead_tree",
        "battlefield, sunset, golden_hour, outdoors, smoke",
        "camp, campfire, night, warm_lighting, outdoors, tent",
        "grove, dappled_sunlight, outdoors, ancient_tree",
        "canyon, sunlight, outdoors, rock",
        "graveyard, night, moonlight, outdoors, tombstone",
        "snow, forest, daylight, outdoors, pine_tree",
        "glacier, snow, daylight, outdoors, ice",
        "ship, deck, sunset, golden_hour, outdoors, rope",
        "volcano, lava, warm_lighting, outdoors, ash",
        "bamboo, forest, dappled_sunlight, outdoors",
        "treehouse, forest, dappled_sunlight, outdoors",
        "colosseum, sunlight, outdoors, sand",
        "watchtower, castle, golden_hour, outdoors, banner",
        "catacomb, candlelight, indoors, bones",
        "ritual, night, moonlight, outdoors, magic_circle",
        "wheat_field, sunlight, outdoors, windmill",
        "mushroom, forest, night, moonlight, outdoors",
        "oasis, desert, sunlight, outdoors, palm_tree",
        "moor, daylight, outdoors, cloudy",
        "fjord, cliff, daylight, outdoors",
        "cherry_blossoms, sunlight, outdoors, petals",
        "armory, castle, window_light, indoors, weapon_rack",
        "stable, window_light, indoors, hay",
        "mill, river, daylight, outdoors, water_wheel",
        "keep, castle, warm_lighting, indoors, tapestry",
        "gate, castle, daylight, outdoors, portcullis",
        "bonfire, night, warm_lighting, outdoors, spark",
        "altar, ruins, moonlight, night, outdoors",
    ],
    "scifi": [
        "spaceship, bridge, window_light, indoors, hologram",
        "cockpit, window_light, indoors, control_panel",
        "space_station, window, window_light, indoors, planet",
        "spaceship, engine_room, warm_lighting, indoors, pipe",
        "spaceship, corridor, neon_lights, indoors",
        "hangar, spaceship, daylight, indoors, crate",
        "planet, surface, sunlight, outdoors, alien",
        "moon, surface, daylight, outdoors, crater",
        "asteroid, sunlight, outdoors, rock",
        "ruins, alien, sunlight, outdoors, spaceship",
        "cityscape, night, neon_lights, outdoors, hologram",
        "cityscape, rain, neon_lights, outdoors, puddle",
        "desert, planet, sunlight, outdoors, rock",
        "jungle, alien, dappled_sunlight, outdoors, vine",
        "laboratory, hologram, window_light, indoors, screen",
        "airlock, spaceship, window_light, indoors",
        "spaceship, window, window_light, indoors, stars",
        "spaceship, prison, neon_lights, indoors, bars",
    ],
    "street": [
        "saloon, warm_lighting, indoors, piano",
        "street, sunlight, outdoors, crosswalk",
        "alley, night, neon_lights, outdoors",
        "rooftop, golden_hour, outdoors, skyline",
        "workshop, window_light, indoors, gears",
        "laboratory, window_light, indoors, gadget",
        "canyon, sunlight, outdoors, dust",
        "desert, sunlight, outdoors, cactus",
        "steam_train, sunlight, outdoors, smoke",
        "market, street, daylight, outdoors, stall",
        "cityscape, night, neon_lights, outdoors, billboard",
        "street, rain, neon_lights, outdoors, puddle",
        "bar, neon_lights, indoors, bottle",
        "diner, warm_lighting, indoors, booth",
        "warehouse, window_light, indoors, crate",
        "highway, night, neon_lights, outdoors",
        "dock, golden_hour, outdoors, crate, rope",
        "park, night, moonlight, outdoors, bench",
        "subway, neon_lights, indoors",
        "garage, window_light, indoors, tool",
        "bridge, cityscape, sunset, golden_hour, outdoors",
        "snow, street, daylight, outdoors",
        "fair, sunlight, outdoors, tent",
        "fire_escape, night, neon_lights, outdoors",
    ],
}
REALM_LIGHTS = {
    "fantasy": ["candlelight", "moonlight", "sunlight", "golden_hour", "warm_lighting", "dappled_sunlight", "window_light", "daylight"],
    "scifi": ["window_light", "neon_lights", "sunlight", "warm_lighting", "daylight"],
    "street": ["neon_lights", "sunlight", "golden_hour", "warm_lighting", "moonlight", "daylight", "window_light"],
}
POSE_MORE = [
    "kneeling",
    "crouching",
    "looking_back",
    "contrapposto",
    "on_one_knee",
    "stretching",
    "leaning_back",
    "sitting",
    "walking",
    "reaching",
]
_FANTASY_FEMALE = [
    ["orc", "monster", "muscular_male", "size_difference", "hetero"],
    ["goblin", "monster", "multiple_boys", "gangbang", "size_difference", "hetero"],
    ["minotaur", "monster", "muscular_male", "size_difference", "hetero"],
    ["tentacles", "tentacle_sex", "monster", "restrained", "hetero"],
]
_FANTASY_MALE = [
    ["succubus", "monster_girl", "size_difference", "hetero"],
    ["lamia", "monster_girl", "hetero"],
]
_KINK_EXTRAS = [
    ["bondage", "bound_wrists"],
    ["creampie"],
    ["stomach_bulge"],
    ["torn_clothes"],
]


def _norm(tag: str) -> str:
    return str(tag or "").strip().lower().replace(" ", "_")


def costume_role_choices() -> list[str]:
    return ["(none)"] + [r["label"] for r in ROLES]


def normalize_costume_role(value: str) -> str:
    raw = str(value or "").strip().lower()
    if raw in ("", "(none)", "none", "(random)", "off", "any"):
        return ""
    if raw in _BY_ID:
        return raw
    for role in ROLES:
        if raw == role["label"].lower():
            return role["id"]
    return ""


def role_by_id(role_id: str) -> dict | None:
    return _BY_ID.get(normalize_costume_role(role_id))


def costume_role_applies(role_id: str, scope: str = "") -> bool:
    if not normalize_costume_role(role_id):
        return False
    return str(scope or "").strip().lower() not in _HARD


def role_outfit(role_id: str, gender: str = "female") -> str:
    role = role_by_id(role_id)
    if not role:
        return ""
    if str(gender or "").lower() == "male" and role.get("male"):
        return str(role["male"])
    return str(role["tags"])


_RECENT_ROLE_SCENE: dict[str, dict[str, list]] = {}


def role_is_fantasy(role_id: str) -> bool:
    return ROLE_REALM.get(normalize_costume_role(role_id), "") == "fantasy"


def role_kink_extra() -> list[str]:
    """One kink cluster for any costume-role partner scene."""
    return list(random.choice(_KINK_EXTRAS))


def fantasy_partner_tags(gender: str = "female") -> list[str]:
    """Monster partner plus one kink. Female lead meets orcs, goblins, or tentacles.

    Male lead meets a succubus or lamia. No noncon tags. No ahegao by itself.
    """
    packs = _FANTASY_MALE if str(gender or "").lower() == "male" else _FANTASY_FEMALE
    return list(random.choice(packs)) + role_kink_extra()



ROLE_PLACE_EXTRA = {
    "witch": [
      "forest, night, moonlight, outdoors, mushroom",
      "cave, candlelight, indoors, cauldron",
      "castle, candlelight, indoors, spellbook",
      "cottage, warm_lighting, indoors, fireplace",
      "forest, dappled_sunlight, outdoors, stream",
      "cottage, night, moonlight, outdoors, broom",
      "cave, candlelight, indoors, potion",
      "castle, window_light, indoors, stained_glass",
      "forest, fog, moonlight, outdoors, night",
      "cottage, candlelight, indoors, herb",
      "swamp, forest, daylight, outdoors, dead_tree",
      "graveyard, forest, night, moonlight, outdoors"
    ],
    "mummy": [
      "desert, pyramid, sunlight, outdoors, obelisk",
      "ruins, tomb, golden_hour, outdoors, statue",
      "dungeon, candlelight, indoors, sarcophagus",
      "cave, candlelight, indoors, hieroglyph",
      "desert, sunlight, outdoors, sphinx",
      "ruins, moonlight, night, outdoors, pillar",
      "dungeon, torch, warm_lighting, indoors, coffin",
      "cave, candlelight, indoors, gold",
      "desert, night, moonlight, outdoors, campfire",
      "ruins, sunlight, outdoors, sandstone",
      "ruins, pyramid, sunlight, outdoors, stairs",
      "ruins, tomb, candlelight, indoors, canopic_jar"
    ],
    "succubus": [
      "bedroom, on_bed, candlelight, indoors, curtains",
      "throne_room, candlelight, indoors, throne",
      "nightclub, spotlight, indoors",
      "castle, warm_lighting, indoors, balcony_door",
      "bedroom, moonlight, night, indoors, window",
      "throne, candlelight, indoors, carpet",
      "nightclub, neon_lights, indoors, couch",
      "castle, window_light, indoors, stained_glass",
      "bedroom, warm_lighting, indoors, canopy",
      "dungeon, candlelight, indoors, chains"
    ],
    "stripper": [
      "nightclub, stripper_pole, spotlight, indoors",
      "stage, spotlight, indoors, curtain",
      "nightclub, pole, neon_lights, indoors",
      "stage, curtain, spotlight, indoors",
      "nightclub, couch, dimly_lit, indoors, bottle",
      "stage, confetti, spotlight, indoors",
      "nightclub, bar, neon_lights, indoors",
      "stage, spotlight, indoors, crowd",
      "nightclub, bottle, spotlight, indoors",
      "dressing_room, clothes, warm_lighting, indoors"
    ],
    "soldier": [
      "ruins, sunlight, outdoors, rubble",
      "rooftop, golden_hour, outdoors, skyline",
      "street, daylight, outdoors, barricade",
      "warehouse, window_light, indoors, crate",
      "trench, sunset, golden_hour, outdoors, sandbag",
      "ruins, night, moonlight, outdoors, smoke",
      "helicopter, daylight, outdoors",
      "checkpoint, street, sunlight, outdoors",
      "bunker, window_light, indoors, sandbag",
      "field, sunlight, outdoors, tent"
    ],
    "policewoman": [
      "street, crosswalk, sunlight, outdoors",
      "alley, night, neon_lights, outdoors",
      "office, desk, window_light, indoors",
      "police_station, fluorescent_lighting, indoors",
      "street, rain, neon_lights, outdoors, puddle",
      "police_car, night, neon_lights, outdoors",
      "rooftop, golden_hour, outdoors",
      "office, night, window_light, indoors, blinds",
      "alley, daylight, outdoors, brick_wall",
      "police_station, holding_cell, indoors, bars"
    ],
    "office_lady": [
      "office, desk, window_light, indoors",
      "office, laptop, daylight, indoors",
      "elevator, indoors, fluorescent_lighting",
      "meeting_room, window_light, indoors",
      "office, night, window_light, indoors, blinds",
      "office, paperwork, daylight, indoors",
      "meeting_room, whiteboard, window_light, indoors",
      "elevator, button, indoors",
      "office, couch, warm_lighting, indoors",
      "office, window, sunset, golden_hour, indoors",
      "meeting_room, night, window_light, indoors",
      "office, coffee, warm_lighting, indoors"
    ],
    "ghost": [
      "graveyard, tombstone, night, moonlight, outdoors",
      "forest, fog, night, moonlight, outdoors",
      "church, night, candlelight, indoors",
      "ruins, fog, night, moonlight, outdoors",
      "mansion, night, candlelight, indoors, hallway",
      "lake, mist, night, moonlight, outdoors",
      "attic, candlelight, indoors, cobweb",
      "bridge, night, moonlight, outdoors, fog",
      "church, window_light, indoors, pew",
      "moor, night, moonlight, outdoors, fog"
    ],
    "zombie": [
      "street, night, moonlight, outdoors",
      "alley, night, neon_lights, outdoors",
      "graveyard, night, moonlight, outdoors",
      "hospital, fluorescent_lighting, indoors",
      "gas_station, night, neon_lights, outdoors",
      "car, abandoned, night, moonlight, outdoors",
      "school, night, moonlight, outdoors, hallway",
      "supermarket, fluorescent_lighting, indoors",
      "fence, night, moonlight, outdoors",
      "hospital, corridor, fluorescent_lighting, indoors"
    ],
    "wraith": [
      "ruins, fog, night, moonlight, outdoors",
      "graveyard, night, moonlight, outdoors, tombstone",
      "dungeon, candlelight, indoors, chains",
      "forest, fog, night, moonlight, outdoors",
      "moor, night, moonlight, outdoors",
      "crypt, candlelight, indoors, coffin",
      "battlefield, night, moonlight, outdoors, smoke",
      "castle, night, candlelight, indoors",
      "swamp, fog, night, moonlight, outdoors",
      "bridge, fog, night, moonlight, outdoors"
    ],
    "skeleton": [
      "dungeon, candlelight, indoors, skull",
      "graveyard, night, moonlight, outdoors",
      "crypt, candlelight, indoors, coffin",
      "ruins, sunlight, outdoors, pillar",
      "catacomb, candlelight, indoors, bones",
      "throne, candlelight, indoors, castle",
      "cave, candlelight, indoors, bones",
      "battlefield, sunset, golden_hour, outdoors",
      "castle, window_light, indoors, banner",
      "ossuary, candlelight, indoors, skull"
    ],
    "jiangshi": [
      "shrine, night, moonlight, outdoors",
      "graveyard, night, moonlight, outdoors",
      "forest, night, moonlight, outdoors",
      "temple, candlelight, indoors",
      "shrine, stairs, moonlight, night, outdoors",
      "tomb, candlelight, indoors",
      "bamboo, forest, night, moonlight, outdoors",
      "temple, incense, candlelight, indoors",
      "village, night, moonlight, outdoors",
      "bridge, night, moonlight, outdoors"
    ],
    "nurse": [
      "hospital, window_light, indoors",
      "clinic, fluorescent_lighting, indoors",
      "hospital, bed, window_light, indoors",
      "laboratory, window_light, indoors",
      "hospital, corridor, fluorescent_lighting, indoors",
      "hospital, night, window_light, indoors",
      "clinic, desk, daylight, indoors",
      "ambulance, night, neon_lights, outdoors",
      "hospital, window, sunset, golden_hour, indoors",
      "nurse_office, window_light, indoors"
    ],
    "maid": [
      "mansion, window_light, indoors, hallway",
      "kitchen, warm_lighting, indoors",
      "dining_room, window_light, indoors, chandelier",
      "bedroom, daylight, indoors, curtains",
      "mansion, library, window_light, indoors, bookshelf",
      "garden, mansion, sunlight, outdoors",
      "laundry, window_light, indoors",
      "stairs, mansion, window_light, indoors",
      "balcony, mansion, golden_hour, outdoors",
      "dining_room, candlelight, indoors, table"
    ],
    "teacher": [
      "classroom, chalkboard, daylight, indoors",
      "lecture_hall, window_light, indoors",
      "library, bookshelf, window_light, indoors",
      "classroom, desk, daylight, indoors",
      "classroom, sunset, golden_hour, indoors, window",
      "library, night, window_light, indoors",
      "hallway, school, daylight, indoors",
      "classroom, empty, window_light, indoors",
      "office, school, window_light, indoors",
      "courtyard, school, sunlight, outdoors"
    ],
    "waitress": [
      "cafe, window_light, indoors",
      "restaurant, warm_lighting, indoors",
      "bar, neon_lights, indoors",
      "diner, warm_lighting, indoors, booth",
      "cafe, night, warm_lighting, indoors",
      "restaurant, candlelight, indoors, table",
      "bar, night, neon_lights, indoors",
      "terrace, cafe, sunlight, outdoors",
      "kitchen, restaurant, warm_lighting, indoors",
      "cafe, rain, window_light, indoors"
    ],
    "flight_attendant": [
      "airplane_interior, window, window_light, indoors",
      "airport, daylight, indoors",
      "airplane_interior, night, window_light, indoors",
      "airport, outdoors, sunlight",
      "airplane_interior, sunset, golden_hour, indoors, window",
      "airport, night, neon_lights, indoors",
      "cockpit, window_light, indoors",
      "jet_bridge, daylight, indoors",
      "airport, lounge, window_light, indoors",
      "airplane_interior, aisle, fluorescent_lighting, indoors"
    ],
    "firefighter": [
      "street, fire, smoke, warm_lighting, outdoors",
      "building, fire, night, warm_lighting, outdoors",
      "fire_station, window_light, indoors",
      "alley, smoke, warm_lighting, outdoors",
      "fire_truck, sunlight, outdoors",
      "warehouse, fire, warm_lighting, indoors, smoke",
      "ruins, fire, night, warm_lighting, outdoors",
      "fire_station, night, window_light, indoors",
      "forest, fire, smoke, warm_lighting, outdoors",
      "rooftop, smoke, sunset, golden_hour, outdoors"
    ],
    "detective": [
      "alley, night, neon_lights, outdoors",
      "office, window_light, indoors, blinds",
      "street, rain, neon_lights, outdoors",
      "cafe, window_light, indoors",
      "car, night, neon_lights, outdoors",
      "rooftop, night, neon_lights, outdoors",
      "office, night, desk, window_light, indoors",
      "warehouse, night, window_light, indoors",
      "bridge, rain, night, neon_lights, outdoors",
      "motel, night, neon_lights, outdoors"
    ],
    "idol": [
      "stage, spotlight, indoors",
      "concert, stage, spotlight, indoors",
      "recording_studio, window_light, indoors",
      "stage, confetti, spotlight, indoors",
      "backstage, warm_lighting, indoors, costume",
      "street, concert, night, neon_lights, outdoors",
      "stage, spotlight, indoors, crowd",
      "rooftop, sunset, golden_hour, outdoors",
      "studio, soft_lighting, indoors, microphone",
      "arena, spotlight, indoors"
    ],
    "magical_girl": [
      "cityscape, sunlight, outdoors",
      "rooftop, golden_hour, outdoors",
      "street, daylight, outdoors",
      "sky, sunlight, outdoors, cloud",
      "park, moonlight, night, outdoors",
      "school, rooftop, sunset, golden_hour, outdoors",
      "shrine, daylight, outdoors",
      "bridge, cityscape, night, neon_lights, outdoors",
      "moon, sky, moonlight, night, outdoors",
      "fountain, park, sunlight, outdoors"
    ],
    "nun": [
      "church, window_light, indoors",
      "chapel, candlelight, indoors",
      "garden, sunlight, outdoors",
      "church, pews, window_light, indoors",
      "cloister, daylight, outdoors",
      "church, night, candlelight, indoors",
      "chapel, stained_glass, window_light, indoors",
      "graveyard, church, moonlight, night, outdoors",
      "library, church, window_light, indoors",
      "courtyard, church, sunlight, outdoors"
    ],
    "shrine_maiden": [
      "shrine, torii, daylight, outdoors",
      "temple, candlelight, indoors",
      "forest, shrine, dappled_sunlight, outdoors",
      "shrine, stairs, sunlight, outdoors",
      "shrine, night, moonlight, outdoors, lantern",
      "temple, incense, window_light, indoors",
      "lake, shrine, golden_hour, outdoors",
      "cherry_blossoms, shrine, sunlight, outdoors",
      "shrine, snow, daylight, outdoors",
      "bridge, shrine, sunset, golden_hour, outdoors"
    ],
    "gyaru": [
      "street, sunlight, outdoors",
      "shopping_mall, fluorescent_lighting, indoors",
      "cafe, window_light, indoors",
      "beach, sunlight, outdoors",
      "karaoke, neon_lights, indoors",
      "street, night, neon_lights, outdoors",
      "convenience_store, fluorescent_lighting, indoors",
      "rooftop, sunset, golden_hour, outdoors",
      "arcade, neon_lights, indoors",
      "crosswalk, street, daylight, outdoors"
    ],
    "lifeguard": [
      "beach, ocean, sunlight, outdoors",
      "pool, sunlight, outdoors",
      "beach, lifeguard_tower, sunlight, outdoors",
      "poolside, daylight, outdoors",
      "beach, sunset, golden_hour, outdoors",
      "pool, night, moonlight, outdoors",
      "beach, umbrella, sunlight, outdoors",
      "rocky_shore, sunlight, outdoors",
      "pool, indoor, window_light, indoors",
      "beach, waves, daylight, outdoors"
    ],
    "scientist": [
      "laboratory, window_light, indoors, screen",
      "laboratory, test_tube, fluorescent_lighting, indoors",
      "classroom, daylight, indoors",
      "library, window_light, indoors",
      "laboratory, night, window_light, indoors",
      "observatory, night, moonlight, indoors, telescope",
      "laboratory, hologram, neon_lights, indoors",
      "greenhouse, laboratory, sunlight, indoors",
      "server_room, neon_lights, indoors",
      "laboratory, whiteboard, daylight, indoors"
    ],
    "bride": [
      "church, window_light, indoors",
      "garden, flower, sunlight, outdoors",
      "ballroom, warm_lighting, indoors, chandelier",
      "chapel, candlelight, indoors",
      "garden, sunset, golden_hour, outdoors",
      "church, stained_glass, window_light, indoors",
      "balcony, sunset, golden_hour, outdoors",
      "reception, warm_lighting, indoors, table",
      "forest, clearing, dappled_sunlight, outdoors",
      "stairs, church, window_light, indoors"
    ],
    "cheerleader": [
      "stadium, sunlight, outdoors",
      "gym, fluorescent_lighting, indoors",
      "field, daylight, outdoors",
      "street, sunlight, outdoors",
      "stadium, night, spotlight, outdoors",
      "locker_room, window_light, indoors",
      "bleachers, sunlight, outdoors",
      "gym, night, spotlight, indoors",
      "field, sunset, golden_hour, outdoors",
      "parade, street, daylight, outdoors"
    ],
    "yakuza": [
      "alley, night, neon_lights, outdoors",
      "bar, warm_lighting, indoors",
      "office, window_light, indoors",
      "street, night, neon_lights, outdoors",
      "mahjong, parlor, warm_lighting, indoors",
      "rooftop, night, neon_lights, outdoors",
      "car, night, neon_lights, outdoors",
      "restaurant, private, warm_lighting, indoors",
      "dock, night, neon_lights, outdoors",
      "office, night, blinds, window_light, indoors"
    ]
  }

def light_in_place(place: str) -> str:
    have = {_norm(part) for part in str(place or "").split(",")}
    for key in BAKED_LIGHTS:
        if key in have:
            return key
    return ""


def role_scene(role_id: str) -> dict:
    """One place, pose, expression, and light for a role.

    A role list wins. Clothes-only roles fall back to their realm, and
    roles that share a realm also share recent places. A light written
    into the place string is kept. Poses stay empty when the role has none.
    Recent picks are skipped until the pool runs out.
    """
    role = role_by_id(role_id)
    if not role:
        return {}
    realm = ROLE_REALM.get(role["id"], "")
    extra_places = list(ROLE_PLACE_EXTRA.get(role["id"]) or [])
    own_places = list(role.get("places") or [])
    using_realm = not extra_places and not own_places and bool(realm)
    if extra_places:
        places = extra_places
    elif own_places:
        places = own_places
    elif realm:
        places = list(REALM_PLACES.get(realm) or [])
    else:
        places = []
    lights = list(role.get("lights") or [])
    poses = list(role.get("poses") or [])
    expressions = list(role.get("expressions") or [])
    if poses:
        for pose in POSE_MORE:
            if pose not in poses:
                poses.append(pose)
    if not lights and realm:
        lights = list(REALM_LIGHTS.get(realm) or [])
    if not any((places, poses, expressions, lights)):
        return {}
    mem_key = f"realm:{realm}" if using_realm else role["id"]
    mem = _RECENT_ROLE_SCENE.setdefault(
        mem_key, {"place": [], "pose": [], "expression": [], "light": []}
    )

    def pick(key: str, pool) -> str:
        choices = [item for item in (pool or []) if item]
        if not choices:
            return ""
        ban_n = max(0, min(len(mem[key]), len(choices) - 1))
        ban = set(mem[key][-ban_n:]) if ban_n else set()
        fresh = [item for item in choices if item not in ban] or choices
        choice = random.choice(fresh)
        mem[key].append(choice)
        if len(mem[key]) > len(choices):
            del mem[key][: len(mem[key]) - len(choices)]
        return choice

    place = pick("place", places)
    baked = light_in_place(place)
    return {
        "place": place,
        "pose": pick("pose", poses),
        "expression": pick("expression", expressions),
        "light": baked or pick("light", lights),
    }


def remember_role_scene(blob: str) -> None:
    """Keep this roll's scene tags so place filters do not strip them."""
    for part in str(blob or "").split(","):
        n = _norm(part)
        if n:
            _KEEP.add(n)


def set_costume_role(role_id: str) -> None:
    """Remember the active role so place filters do not strip its clothes or weapon."""
    global _ACTIVE, _KEEP
    role = role_by_id(role_id)
    _ACTIVE = role["id"] if role else ""
    keep: set[str] = set()
    if role:
        blob = ",".join(str(role.get(key) or "") for key in ("tags", "male"))
        for part in blob.split(","):
            n = _norm(part)
            if n:
                keep.add(n)
    _KEEP = keep


def current_costume_role() -> str:
    return _ACTIVE


def keep_role_tag(tag: str) -> bool:
    return _norm(tag) in _KEEP
