"""Who may be in a revealing or sexual scene: only characters who are clearly adults in their own story.
Everyone not named here, including anyone added later, stays in everyday scenes, dressed. When unsure of someone's age, leave them out."""
from __future__ import annotations

import random
import re

ADULTS = {
    "female": """Original character (OC)|Elsa|Harley Quinn|Wonder Woman|Princess Peach|Anna (Frozen)|Lara Croft|Tifa Lockhart|Samus Aran|Aerith Gainsborough|2B (Nier)|Nami (One Piece)|Princess Leia|Scarlet Witch
        |Black Widow|Catwoman|Android 18|Yor Briar|Makima|Bayonetta|Chun-Li|D.Va|Ahri|Widowmaker|Mercy|Jill Valentine|Ada Wong|Claire Redfield|Poison Ivy|Jessica Rabbit|Rey|Morticia Addams|Elastigirl
        |Tiana|Megara|Esmeralda|Captain Marvel|Storm|Jean Grey|Gamora|Emma Frost|Psylocke|Invisible Woman|Nico Robin|Boa Hancock|Yamato|Perona|Tsunade|Shinobu Kochou|Mitsuri Kanroji|Mirko|Yoruichi Shihouin
        |Matsumoto Rangiku|Tier Harribel|Unohana Retsu|Hange Zoe|Katsuragi Misato|Raiden Shogun|Yae Miko|Shenhe|Yelan|Arlecchino|Navia|Clorinde|Mavuika|Eula|Ningguang|Beidou|Kafka (HSR)|Acheron (HSR)
        |Black Swan|Jingliu|Elysia|Hoshimi Miyabi|Ranni the Witch|Malenia|Melina|Yennefer|Triss Merigold|Shadowheart|Karlach|Eve (Stellar Blade)|Tracer|Pharah|Sombra|Kai'Sa|Evelynn|Caitlyn|Miss Fortune
        |Vi|Sona|Riven|Cammy White|Morrigan Aensland|Juri Han|Mai Shiranui|Palutena|Princess Daisy|Rosalina|Urbosa|Byleth (Female)|Camilla|Lightning|Android 21|Lady Dimitrescu|Quiet|Darkness (Konosuba)
        |Jeanne d'Arc Alter|Scathach (Fate)|Nero Claudius|Jeanne d'Arc|Rider|Tamamo-no-Mae|Morgan le Fay|Albedo (Overlord · female)|Esdeath|Mizuhara Chizuru|Erza Scarlet|Mirajane Strauss|Motoko Kusanagi
        |Kurisu Makise|Revy|Riza Hawkeye|Cynthia|Jessie (Team Rocket)|Asami Sato|Shego|Loona|Charlie Morningstar|Vaggie|Leela""",
    "male": """Original male (OC)|Gojo Satoru|Levi Ackerman|Nanami Kento|Geto Suguru|Roronoa Zoro|Hatake Kakashi|Uchiha Itachi|Roy Mustang|Leviathan (Obey Me)|Diluc|Zhongli|Kaeya|Tartaglia / Childe
        |Kaveh|Wriothesley|Neuvillette|Venom Snake (style OC)|Spike Spiegel|Vash the Stampede|Hisoka Morow|Ainz Ooal Gown|Fushiguro Toji|Tomioka Giyu|Rengoku Kyojuro|Vinsmoke Sanji|Trafalgar Law
        |Portgas D. Ace|Son Goku|Vegeta|Hayakawa Aki|Saitama|Genos|Erwin Smith|Kaneki Ken|Dazai Osamu|Nakahara Chuuya|Gilgamesh|Howl|Sung Jin-Woo""",
}
ADULTS = {k: {x.strip() for x in v.split("|")} for k, v in ADULTS.items()}
BARE = ("swimwear", "lingerie", "leisure", "nude")
UNSET = ("", "(random)", "(none)", None)
CHILD = re.compile(r"(?:^|_)(loli|shota|child|children|kid|kids|toddler|baby|underage|preteen|teen|teenage[rd]?|minor|young_(?:girl|boy))s?(?:_|$)")
WORDS = {"rose"}  # a name that is also an ordinary word (the flower, not Rose of Street Fighter). Her full name still counts.
SCHOOL = re.compile(r"school|classroom|serafuku|randoseru|kindergarten|buruma", re.I)
# Words that have no place in a scene with anyone who isn't a clear adult, not even an everyday one.
BODY = re.compile(r"""swim|bikini|trikini|competition_(?:suit|brief)|rash_guard|speedo|jammers|wetsuit|sarong|beachwear|lingerie|innerwear|underwear|(?:^|_)bras?(?:_|$)|panties|panty(?!hose)|thong|garter|bunny_?(?:suit|girl|leotard)|playboy|nightgown|nightshirt|negligee|babydoll|chemise
    |bodystocking|fishnet|corset|bustier|latex|skin_?tight|skinsuit|sheer|see[-_]through|micro_?(?:skirt|dress|shorts)|cleavage|cutout|boob|backless|topless|shirtless|midriff|navel|highleg|lowleg|side-tie|bare_(?:chest|back|midriff|breasts?|ass)
    |nude|naked|undress|unbutton|open_shirt|open_robe|sexy|seducti|sultry|sensual|erotic|suggestive|provocative|alluring|towel|bath(?!_salts)|shower|onsen|hot_spring|sauna|(?:^|_)wet(?:_|$)|stripper|pole_danc|strip_?club|nightclub|love_hotel
    |breast|(?:^|_)ass(?:_|$)|butt(?:ocks|_|$)|wide_hips|hips_up|curvy_hips|own_thigh|thighs|curvy|cameltoe|crotch|groin|all_fours|arched_back|bent_over|^(?:lying_)?on_(?:back|stomach|bed)$|(?:^|_)lying|spread_legs|straddl|presenting|pantyshot|upskirt|from_below|skirt_lift|dakimakura
    |kini(?:_|$)|one-piece|one_piece_swim|leotard|jockstrap|bulge|(?:^|_)briefs|boxers?(?:_|$)|(?:^|_)trunks|loincloth|hot_?pants|short_shorts|camisole|(?:^|_)slip(?:_dress)?$|(?:strap|nipple)_slip|bandeau|tube_top|strapless|halter|crop(?:ped)?_(?:top|shirt|sweater|hoodie)|off[-_]shoulder
    |plunging|(?:side|high|skirt|dress)_slit|pelvic_curtain|revealing|(?:^|_)exposed|harem_outfit|virgin_killer|wardrobe[-_]malfunction|open_(?:clothes|dress|fly|kimono)|unzipped|(?:clothes|dress|shirt|skirt|top|pants|shorts|pantyhose|curtain)_(?:lift|pull)|(?:lifting|pulling)_own_clothes|transparent(?!_background)|torn_(?:clothes|pantyhose|thighhighs)
    |leash|spank|spreader_bar|lap_dance|(?:^|_)tease|lick(?:s|ing)?(?:_|$)|hand_between_legs|(?:^|_)m_legs|legs_(?:up|over_head)|reclin|on_lap$|hot_tub|jacuzzi""", re.I | re.X)
SHAPE = re.compile(r"breast|(?:^|_)hips(?:_|$)|curvy|voluptuous|hourglass(?!_earrings)|narrow_waist|thighs?(?:_|$)|bare_(?:legs|shoulders)|foot_focus|soles|from_below", re.I)  # only dropped: these come from a character's own looks, so another try would bring them back
# Acts and explicit words: the same list as SEX in js/ages.js.
SEX = re.compile(r"""(?:^|_)(?:lolis?|shotas?|nsfw|explicit|questionable|sex|sexual|hentai|porn|r18|xxx|lewd|pussy|vulva|vagina|vaginal|clitoris|penis|cock|dick|testicles|erection|anus|anal|genitals?|pubic(?:_hair)?|nipples?|areolae?|(?:pre)?cum(?:shot|drip)?|creampie|bukkake|ejaculation|orgasm|squirting|ahegao|fellatio|irrumatio|deepthroat|cunnilingus|anilingus|oral|paizuri|handjob|footjob|fingering|masturbation|masturbating|dildo|vibrator|sybian|hitachi|buttplug|sex_toys?|object_insertion|penetration|missionary|doggystyle|cowgirl_position|girl_on_top|mating_press|spitroast|tribadism|facesitting|grinding|humping|groping|bdsm|bondage|shibari|gag|gagged|slave|stripping|flashing|exhibitionism|uncensored|mosaic_censoring|no_(?:bra|panties|pants)|bottomless|aroused|in_heat|kiss|kissing|hetero|yuri|yaoi|bedroom_eyes)(?:_|$)""", re.I)
EVERYDAY = {"mode": "sfw", "outfit_scope": "any", "scenario": "(random)", "outfit": "(random)", "act": "(random)", "position": "(random)", "fluids": "(random)", "toy": "(none)", "bdsm": "(none)", "nudity": "(random)"}


def _plain(text: str) -> str:
    return re.sub(r"\W+|_+", "_", re.sub(r"[\\'’]", "", str(text or "").lower())).replace("__", "_").strip("_")


def others(characters: dict) -> set[str]:
    """How everyone who isn't a clear adult may be written in a prompt."""
    out = set()
    for subject, people in characters.items():
        for c in people:
            if c.get("label") not in ADULTS.get(subject, ()):
                name = _plain(c.get("id"))
                out |= {n for n in (name, _plain(c.get("tag")), _plain(c.get("label")), f"{name.split('_')[0]}_{_plain(c.get('copyright'))}") if "_" in n}
    return out


def one_word(characters: dict) -> set[str]:
    """Names of a single word ("katara"). Only the word on its own counts, never a part of another."""
    return {
        n
        for subject, people in characters.items()
        for c in people
        if c.get("label") not in ADULTS.get(subject, ())
        for n in (_plain(c.get("id")), _plain(c.get("tag")), _plain(c.get("label")))
        if n and "_" not in n and n not in WORDS
    }


def _series(characters: dict) -> dict[str, set[str]]:
    """The clear adults of each series, by the series' name."""
    out: dict[str, set[str]] = {}
    for subject, people in characters.items():
        for c in people:
            if c.get("label") in ADULTS.get(subject, ()) and _plain(c.get("copyright")):
                out.setdefault(_plain(c["copyright"]), set()).add(_plain(c.get("id")))
    return out


def names_a_child(text: str, characters: dict) -> bool:
    text = text or ""
    if not text.strip():
        return False
    words = [_plain(re.sub(r"[()\[\]{}<>]|:[\d.]+", " ", w)) for w in re.split(r"[,\n:;]|\bBREAK\b", text)]
    titles = {_plain(c.get("copyright")) for people in characters.values() for c in people}
    alone = one_word(characters)
    if any((CHILD.search(w) and w not in titles) or w in alone for w in words):
        return True
    # A series can share its name with someone in it. "(kim_possible)" beside an adult of that series is the series.
    everything, series = f"_{_plain(text)}_", _series(characters)
    said = [t for t in re.split(r"[,\n]", text) if not (re.fullmatch(r"\s*\\?\([^():]+\)\s*", t) and any(f"_{n}_" in everything for n in series.get(_plain(t), ())))]
    whole = f"_{_plain(','.join(said))}_"
    return any(f"_{n}_" in whole for n in others(characters))


def revealing(cfg: dict) -> bool:
    return cfg.get("mode") == "nsfw" or cfg.get("outfit_scope") in BARE or cfg.get("scenario") not in UNSET or any(BODY.search(_plain(cfg.get(k))) for k in ("outfit", "costume_role") if cfg.get(k) not in UNSET)


def adult(who: str, subject: str) -> bool:
    return who in ADULTS["male" if subject == "male" else "female"]


def company(cfg: dict) -> list[str]:
    """Everyone else named for the scene: the second character and the rest of the group."""
    cast = cfg.get("cast") or []
    return [str(w) for w in (cfg.get("partner"), *([cast] if isinstance(cast, str) else cast)) if w not in UNSET]


def grown(who: str) -> bool:
    return adult(who, "female") or adult(who, "male")


def allowed(cfg: dict, characters: dict, *texts: str) -> bool:
    """Whether a scene with these choices may be written as asked."""
    if not revealing(cfg):
        return True
    who = cfg.get("character")
    return (who in UNSET or adult(who, cfg.get("subject"))) and all(grown(w) for w in company(cfg)) and not any(names_a_child(t, characters) for t in (*texts, cfg.get("always_include")))


def couple(cfg: dict, characters: dict, *texts: str) -> bool:
    """Whether the people in this scene may be written as a couple: every one of them is a clear adult."""
    who = cfg.get("character")
    return (who in UNSET or adult(who, cfg.get("subject"))) and all(grown(w) for w in company(cfg)) and not any(names_a_child(t, characters) for t in (*texts, cfg.get("always_include")))


def fit(cfg: dict, characters: dict, *texts: str) -> dict:
    """The same choices, kept within the rule: a random person is an adult, and anyone else gets an everyday scene."""
    if not revealing(cfg):
        return cfg
    if not allowed(cfg, characters, *texts):
        role = cfg.get("costume_role")
        return {**cfg, **EVERYDAY, **({"costume_role": "(none)"} if role not in UNSET and BODY.search(_plain(role)) else {})}
    if cfg.get("character") in UNSET:
        return {**cfg, "character": random.choice(sorted(ADULTS["male" if cfg.get("subject") == "male" else "female"]))}
    return cfg


def tidy(cfg: dict, scene: str) -> str:
    """No school clothes or classrooms in a revealing scene."""
    return ", ".join(t.strip() for t in scene.split(",") if t.strip() and not SCHOOL.search(t)) if revealing(cfg) else scene


def scene(roll, cfg: dict, characters: dict, last: dict, pins: dict, *texts: str) -> tuple[str, str]:
    """Writes the scene. For anyone who isn't a clear adult it is written again until it is an ordinary one, and what is left is taken out."""
    who, subject = cfg.get("character") or "(random)", cfg.get("subject") or "female"
    young = any(names_a_child(t, characters) for t in (*texts, cfg.get("always_include"))) or not all(grown(w) for w in company(cfg))
    if (young or not (who in UNSET or adult(who, subject))) and BODY.search(_plain(pins.get("pin_outfit"))):
        pins.pop("pin_outfit")
    best = None
    for _ in range(8):
        pos, neg = roll(who)
        who = last.get("character") or who
        # The finished words are read too: someone picked at random is only known now.
        if adult(who, subject) and not young and not names_a_child(pos, characters):
            return tidy(cfg, pos), neg
        tags = [t.strip() for t in pos.split(",") if t.strip() and not SHAPE.search(_plain(t))]
        kept = [t for t in tags if not (BODY.search(_plain(t)) or SEX.search(_plain(t)))]
        if best is None or len(tags) - len(kept) < best[0]:
            best = (len(tags) - len(kept), kept, neg)
        if not best[0]:
            break
    return ", ".join([*best[1], *(["fully_clothed"] if best[0] else [])]), best[2]
