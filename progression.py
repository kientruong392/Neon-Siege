"""Persistent ship fabrication and run-only upgrade definitions."""
import math
import savegame
from ships import SHIPS

UPGRADES = {
    "damage": dict(name="Amplified Cannons", text="+12% weapon damage per rank.", limit=8, color=(255, 169, 88)),
    "firerate": dict(name="Cycler Array", text="+10% fire rate per rank.", limit=8, color=(255, 217, 92)),
    "speed": dict(name="Vector Engines", text="+8% flight speed per rank.", limit=6, color=(78, 224, 239)),
    "hull": dict(name="Reinforced Hull", text="+20 maximum HP; repair 20 HP.", limit=8, color=(96, 242, 160)),
    "armor": dict(name="Reactive Armor", text="+20 armor capacity. Recharge only at a rest station.", limit=8, color=(126, 171, 225)),
    "magnet": dict(name="Tractor Field", text="+8 XP collection range per rank.", limit=6, color=(115, 220, 255)),
    "melee_drone": dict(name="Blade Drone", text="An orbiting melee robot strikes nearby enemies.", limit=3, color=(255, 118, 151)),
    "ranged_drone": dict(name="Sentry Drone", text="A weak sentry helps finish targets; primary guns remain essential.", limit=3, color=(113, 193, 255)),
    "missiles": dict(name="Missile Rack", text="Support missiles track nearby enemies.", limit=3, color=(238, 168, 106)),
    "laser": dict(name="Laser Satellite", text="A support laser periodically cuts a target.", limit=3, color=(94, 241, 239)),
    "orbs": dict(name="Energy Orbitals", text="Energy orbs circle the hull and damage on contact.", limit=3, color=(201, 135, 255)),
    "shield": dict(name="Shield Capacitor", text="+1 shield charge; shield recharges over time.", limit=3, color=(101, 159, 255)),
    "cloak": dict(name="Phase Cloak", text="Periodic 2-second cloak prevents damage.", limit=3, color=(190, 167, 255)),
    "repair": dict(name="Repair Nanites", text="Regenerate 0.6 HP per second per rank.", limit=5, color=(119, 232, 165)),
    "lifesteal": dict(name="Vampiric Core", text="Restore 0.4 HP per enemy kill per rank (max 1.2 HP). No armor healing.", limit=3, color=(255, 105, 151)),
}

SHIP_COSTS = {name: (0 if ship["tier"] == 0 else 35 if ship["tier"] == 1 else 105)
              for name, ship in SHIPS.items()}
PARENTS = {"raptor": "falcon", "bulwark": "falcon", "specter": "falcon", "vanguard": "falcon",
           "tempest": "raptor", "prism": "raptor", "titan": "bulwark", "lance": "bulwark",
           "hydra": "specter", "nova": "specter", "reaper": "vanguard", "aegis": "vanguard"}


PART_TYPES = ("chassis", "weapon", "core")
PART_NAMES = {"chassis": "HULL FRAME", "weapon": "WEAPON ARRAY", "core": "POWER CORE"}
PART_KEYS = {f"{ship}:{kind}" for ship in SHIPS if ship != "falcon" for kind in PART_TYPES}
MAX_LEVEL = 25


def recipe(ship_id):
    return {} if ship_id == "falcon" else {f"{ship_id}:{kind}": 1 for kind in PART_TYPES}


def empty_profile():
    return dict(version=3, parts=0, crafted=["falcon"], components={}, settled_runs=[],
                tuning={}, discoveries=[], introduced_ships=[])


def valid_cargo(cargo):
    return (isinstance(cargo, dict) and len(cargo) <= len(PART_KEYS)
            and all(key in PART_KEYS and type(value) is int and 1 <= value <= 10000 for key, value in cargo.items()))


def load_profile(path):
    if not path.exists():
        return empty_profile()
    profile = savegame.read(path)
    if isinstance(profile, dict) and profile.get("version") == 1:
        if set(profile) != {"version", "parts", "crafted"}:
            raise savegame.SaveError("Invalid old Workshop data; original file kept.")
        profile = dict(profile, version=2, components={}, settled_runs=[])
    if isinstance(profile, dict) and profile.get("version") == 2:
        profile = dict(profile, version=3, tuning={}, discoveries=[], introduced_ships=[])
    if (not isinstance(profile, dict) or set(profile) != set(empty_profile())
            or profile["version"] != 3 or type(profile["parts"]) is not int
            or not 0 <= profile["parts"] <= 100_000_000 or not isinstance(profile["crafted"], list)
            or not 1 <= len(profile["crafted"]) <= len(SHIPS)
            or any(not isinstance(name, str) or name not in SHIPS for name in profile["crafted"])
            or len(set(profile["crafted"])) != len(profile["crafted"]) or "falcon" not in profile["crafted"]
            or not valid_cargo(profile["components"]) or not isinstance(profile["settled_runs"], list)
            or len(profile["settled_runs"]) > 128
            or any(not isinstance(key, str) or not 1 <= len(key) <= 64 for key in profile["settled_runs"])):
        raise savegame.SaveError("Workshop data is invalid; the original file was kept.")
    from content import TUNING_LIMIT, tuning_limit
    if (not isinstance(profile["tuning"], dict) or any(
            ship not in SHIPS or not isinstance(ranks, dict) or any(
                kind not in PART_TYPES or type(rank) is not int or not 0 <= rank <= TUNING_LIMIT
                for kind, rank in ranks.items()) for ship, ranks in profile["tuning"].items())
            or not isinstance(profile["discoveries"], list) or len(profile["discoveries"]) > 200
            or any(not isinstance(key, str) or len(key) > 80 for key in profile["discoveries"])
            or not isinstance(profile["introduced_ships"], list)
            or any(key not in SHIPS for key in profile["introduced_ships"])):
        raise savegame.SaveError("Invalid tuning or discovery archive.")
    # Old tier-1 ranks remain valid input. Return the excess part investment
    # without rewriting player files just by opening the menu. A normal profile
    # save persists this migration, making the refund idempotent.
    for ship, ranks in profile["tuning"].items():
        if SHIPS[ship]["tier"] != 1:
            continue
        limit = tuning_limit(SHIPS[ship])
        for kind, rank in ranks.items():
            key = f"{ship}:{kind}"
            amount = profile["components"].get(key, 0)
            while rank > limit and amount + rank <= 10000:
                amount += rank  # Each old rank cost exactly that many parts.
                rank -= 1
            # If a part stack is full, retain excess ranks as a deferred refund;
            # gameplay/UI still cap their effective stats via tuning_ranks().
            if amount:
                profile["components"][key] = amount
            ranks[kind] = rank
    return profile


def default_voyage():
    return dict(run_id="", currency=0, spent=0, cargo={}, armor=0.0, energy=100.0,
                energy_lock=False, energy_delay=0.0, boost_left=0.0, boost_cd=0.0,
                boost_direction=[1.0, 0.0], clear_banner=0.0, at_station=False,
                station_origin=[0.0, 0.0], station_age=0.0, station_offers=[], devices=[],
                docked=False, dock_return=[0.0, 400.0])


def validate_voyage(state, maximum_armor, maximum_energy=100):
    if not isinstance(state, dict) or set(state) != set(default_voyage()):
        raise savegame.SaveError("Invalid expedition state.")
    if not isinstance(state["run_id"], str) or not 1 <= len(state["run_id"]) <= 64:
        raise savegame.SaveError("Invalid expedition ID.")
    if not valid_cargo(state["cargo"]):
        raise savegame.SaveError("Invalid expedition cargo.")
    for key in ("currency", "spent"):
        if type(state[key]) is not int or not 0 <= state[key] <= 100_000_000:
            raise savegame.SaveError("Invalid expedition credits.")
    for key, limit in (("armor", maximum_armor), ("energy", maximum_energy), ("energy_delay", 5),
                       ("boost_left", 1), ("boost_cd", 5), ("clear_banner", 5), ("station_age", 1000000)):
        value = state[key]
        if not savegame.check_value(value, "number") or not 0 <= value <= limit + .001:
            raise savegame.SaveError("Invalid armor, energy or station timer.")
    if any(type(state[name]) is not bool for name in ("energy_lock", "at_station", "docked")):
        raise savegame.SaveError("Invalid expedition flags.")
    if state["docked"] and not state["at_station"]:
        raise savegame.SaveError("Docked outside a rest station.")
    for name in ("boost_direction", "station_origin", "dock_return"):
        if not savegame.check_value(state[name], "vector"):
            raise savegame.SaveError("Invalid expedition position.")
    if sum(v*v for v in state["boost_direction"]) > 1.01:
        raise savegame.SaveError("Invalid boost direction.")
    offers = state["station_offers"]
    if not isinstance(offers, list) or len(offers) > 9:
        raise savegame.SaveError("Invalid vendor inventory.")
    for offer in offers:
        if (not isinstance(offer, dict) or set(offer) != {"part", "price", "vendor", "sold"}
                or not isinstance(offer["part"], str) or offer["part"] not in PART_KEYS
                or type(offer["price"]) is not int or not 1 <= offer["price"] <= 1000
                or type(offer["vendor"]) is not int or not 0 <= offer["vendor"] <= 2
                or type(offer["sold"]) is not bool):
            raise savegame.SaveError("Invalid station offer.")
    devices = state["devices"]
    if not isinstance(devices, list) or len(devices) > 512:
        raise savegame.SaveError("Invalid space device history.")
    for record in devices:
        if (not isinstance(record, dict) or set(record) != {"key", "hp", "used"}
                or not isinstance(record["key"], str) or len(record["key"]) > 80
                or not savegame.check_value(record["hp"], "number") or not 0 <= record["hp"] <= 80
                or type(record["used"]) is not bool):
            raise savegame.SaveError("Invalid space device.")
    return state


def wave_budget(stage):
    return 18 + stage.number * 2 + stage.chapter * 5


def wave_size(stage, wave):
    total = wave_budget(stage)
    return total // 3 + int(wave < total % 3)


def default_systems():
    return dict(perks={}, perk_choices=[], lives=3, wave=0, spawned=0, total_spawned=0,
                wave_delay=0.0, clear_timer=0.0, boss_summon=6.0,
                cloak_time=0.0, cloak_clock=8.0, support_clock=0.0,
                dash_cooldown=0.0, dash_remaining=0.0, dash_power=1.0, dash_direction=[1.0, 0.0],
                dash_hits=[], xp_gems=[])


def validate_systems(data, enemy_count):
    if not isinstance(data, dict) or set(data) != set(default_systems()):
        raise savegame.SaveError("Invalid run progression.")
    perks = data["perks"]
    if (not isinstance(perks, dict) or any(name not in UPGRADES or type(rank) is not int
                                         or not 1 <= rank <= UPGRADES[name]["limit"] for name, rank in perks.items())):
        raise savegame.SaveError("Invalid upgrade ranks.")
    choices = data["perk_choices"]
    if (not isinstance(choices, list) or len(choices) > 3 or any(not isinstance(name, str) or name not in UPGRADES for name in choices)
            or len(set(choices)) != len(choices)
            or any(perks.get(name, 0) >= UPGRADES[name]["limit"] for name in choices)):
        raise savegame.SaveError("Invalid upgrade selection.")
    for key, maximum in (("lives", 9), ("wave", 2), ("spawned", 500), ("total_spawned", 1500)):
        if type(data[key]) is not int or not 0 <= data[key] <= maximum:
            raise savegame.SaveError("Invalid encounter progress.")
    for key in ("wave_delay", "clear_timer", "boss_summon", "cloak_time", "cloak_clock",
                "support_clock", "dash_cooldown", "dash_remaining"):
        value = data[key]
        if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 120:
            raise savegame.SaveError("Invalid encounter timer.")
    if not savegame.check_value(data["dash_direction"], "vector") or sum(v*v for v in data["dash_direction"]) > 1.01:
        raise savegame.SaveError("Invalid dash direction.")
    if not savegame.check_value(data["dash_power"], "number") or not 0 <= data["dash_power"] <= 3:
        raise savegame.SaveError("Invalid dash power.")
    hits = data["dash_hits"]
    if not isinstance(hits, list) or len(hits) > 250 or any(type(i) is not int or not 0 <= i < enemy_count for i in hits):
        raise savegame.SaveError("Invalid dash hit history.")
    gems = data["xp_gems"]
    if not isinstance(gems, list) or len(gems) > 500:
        raise savegame.SaveError("Invalid XP drops.")
    for gem in gems:
        if (not isinstance(gem, dict) or set(gem) != {"pos", "value", "life", "phase", "rarity"}
                or not savegame.check_value(gem["pos"], "vector") or type(gem["value"]) is not int
                or not 1 <= gem["value"] <= 1_000_000 or not savegame.check_value(gem["life"], "number")
                or not 0 < gem["life"] <= 60 or not savegame.check_value(gem["phase"], "number")):
            raise savegame.SaveError("Invalid XP gem.")
        if gem["rarity"] not in ("normal", "gold", "purple"):
            raise savegame.SaveError("Invalid XP rarity.")
    return data
