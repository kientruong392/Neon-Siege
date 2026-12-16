"""Validated, read-only-at-runtime content files; no pygame or save dependencies."""
import json
import math
from pathlib import Path

from game import RESOURCE_ROOT

DEFINITIONS_ROOT = RESOURCE_ROOT / "data" / "definitions"
DOCUMENTS = ("ships", "enemies", "campaign", "upgrades", "items", "loot")
SHIP_MODES = {"projectile", "laser", "pulse_laser", "charge", "melee", "fan", "dash"}
BOSS_SKILLS = {
    "directional_guard", "tracking_scan", "defense_nodes", "absorber_window", "counter_grid",
    "bastion_salvo", "fortress_satellites", "orbital_reversal", "drill_charge", "hook_reposition",
    "crusher_spin", "chain_pursuit", "seismic_slam", "ore_saw", "excavation_cross", "meteor_hunt",
    "orbiting_orbs", "spiral_garden", "ion_lattice", "petal_barrage", "nebula_pools", "phase_lances",
    "storm_maze", "phantom_relay", "solar_rail", "triangulated_artillery", "thermal_broadside",
    "converging_cannons", "sunfall_bomb", "radiation_front", "flare_corridor", "photosphere_collapse",
    "paired_gates", "gravity_well", "rift_lunge", "event_horizon", "void_spiral",
    "dimensional_blade", "chrono_fracture", "reality_collapse"}
ENEMY_ATTACKS = {
    "patrol", "runner", "turret", "shield", "repair", "drill", "crawler", "bomber", "armor",
    "crystal", "plasma", "lightning", "hunter", "leech", "splitter", "heat_beam", "magma",
    "radiation", "charge", "shockwave", "gravity", "stealth", "jumper", "singularity", "guardian",
    "custodian", "interdictor", "reaver", "bulwark", "weaver", "manta", "juggernaut",
    "harbinger", "gravity_reaper", "wraith"}
ITEM_EFFECTS = {"heal", "energy", "damage", "rapid", "speed", "mine", "frost_trap",
                "tesla_trap", "grenade", "emp"}
SHIP_OPTIONAL_NUMBERS = (
    "beam_cooldown", "beam_duration", "beam_width", "blood_damage_ratio",
    "blood_hits_per_level", "blood_levels", "blood_missing_hp_ratio", "blood_step",
    "burst_count", "burst_interval", "charge_bonus", "charge_max", "charge_rate",
    "dash_recovery", "dash_energy_min", "dash_energy_max", "fan_charge", "fan_max", "max_shield", "missile_damage", "missile_delay",
    "ricochets", "rocket_speed", "shield_recharge", "shock_damage", "shock_radius",
    "shock_targets", "side_bullet_radius", "side_bullet_speed", "stun_duration", "stun_threshold",
    "thrust_delay", "thrust_range")


class DefinitionsError(ValueError):
    pass


def _require(condition, location, reason):
    if not condition:
        raise DefinitionsError(f"{location}: {reason}")


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key {key!r}")
        result[key] = value
    return result


def _tuples(value):
    # Preserve the public Python tables' tuple colors, rosters and descriptions.
    if isinstance(value, list):
        return tuple(_tuples(item) for item in value)
    if isinstance(value, dict):
        return {key: _tuples(item) for key, item in value.items()}
    return value


def _read(name, root):
    _require(name in DOCUMENTS, name, "unknown definition document")
    path = Path(root) / f"{name}.json"
    try:
        document = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique_object)
    except (OSError, ValueError) as error:
        raise DefinitionsError(f"{path}: {error}") from error
    _require(isinstance(document, dict), path, "expected a JSON object")
    _require(type(document.get("schema_version")) is int and document["schema_version"] == 1,
             path, "unsupported or missing schema_version (expected 1)")
    return _tuples(document), str(path)


def _mapping(document, key, path):
    value = document.get(key)
    _require(isinstance(value, dict) and bool(value), f"{path}/{key}", "expected a non-empty object")
    return value


def _text(value, path):
    _require(isinstance(value, str) and bool(value.strip()), path, "expected non-empty text")


def _number(value, path, minimum=0, integer=False, positive=False):
    valid = type(value) is int if integer else type(value) in (int, float)
    _require(valid and math.isfinite(value) and (value > minimum if positive else value >= minimum),
             path, f"expected a finite {'integer' if integer else 'number'} {'>' if positive else '>='} {minimum}")


def _color(value, path):
    _require(isinstance(value, tuple) and len(value) == 3
             and all(type(channel) is int and 0 <= channel <= 255 for channel in value),
             path, "expected three integer RGB channels in 0..255")


def _records(document, key, path, text_fields, number_fields):
    records = _mapping(document, key, path)
    for name, record in records.items():
        location = f"{path}/{key}/{name}"
        _text(name, location)
        _require(isinstance(record, dict), location, "expected an object")
        for field in text_fields:
            _text(record.get(field), f"{location}/{field}")
        for field in number_fields:
            _number(record.get(field), f"{location}/{field}")
        _color(record.get("color"), f"{location}/color")
    return records


def _references(values, known, path):
    _require(isinstance(values, tuple) and bool(values), path, "expected a non-empty array")
    for key in values:
        _require(isinstance(key, str) and key in known, path, f"unknown reference {key!r}")


def load_ships(root=DEFINITIONS_ROOT):
    document, path = _read("ships", root)
    ships = _records(document, "ships", path, ("name", "title", "description", "mode", "branch"),
                     ("damage", "fire_delay", "max_health", "move_speed", "armor", "radius",
                      "bullet_speed", "bullet_radius", "shots", "range", "pierce", "spread",
                      "blast_radius", "melee_range", "regen", "crit_chance", "crit_damage"))
    for key, ship in ships.items():
        location = f"{path}/ships/{key}"
        _require(type(ship.get("tier")) is int and 0 <= ship["tier"] <= 2, location, "tier must be 0, 1 or 2")
        _require(0 <= ship["crit_chance"] <= 1.0, f"{location}/crit_chance", "crit_chance must be in 0..1")
        _require(ship["crit_damage"] >= 1.0, f"{location}/crit_damage", "crit_damage must be >= 1.0")
        _require(ship["mode"] in SHIP_MODES, location, f"unsupported mode {ship['mode']!r}")
        _require(ship["branch"] in ("starter", "single", "twin", "spread", "melee"), location, "unknown branch")
        for field in ("fire_delay", "max_health", "move_speed", "radius", "bullet_speed"):
            _number(ship[field], f"{location}/{field}", positive=True)
        for field in ("parallel", "missiles"):
            _require(type(ship.get(field)) is bool, f"{location}/{field}", "expected a boolean")
        for field in SHIP_OPTIONAL_NUMBERS:
            if field in ship:
                _number(ship[field], f"{location}/{field}")
        if ship["mode"] == "dash":
            for field in ("dash_energy_min", "dash_energy_max"):
                _number(ship.get(field), f"{location}/{field}")
            _require(ship["dash_energy_max"] >= ship["dash_energy_min"], location,
                     "dash_energy_max must be >= dash_energy_min")
        for field in ("shots", "pierce", "burst_count", "ricochets", "blood_levels", "blood_step",
                      "blood_hits_per_level", "shock_targets", "stun_threshold"):
            if field in ship:
                _number(ship[field], f"{location}/{field}", integer=True)
    _require("falcon" in ships and ships["falcon"]["tier"] == 0, path, "missing starter hull falcon")
    levels = _mapping(document, "evolution_levels", path)
    converted = {}
    for level, branches in levels.items():
        _require(level.isdecimal() and int(level) > 0 and str(int(level)) == level,
                 path, f"invalid evolution level {level!r}")
        _require(isinstance(branches, dict) and bool(branches), path, "evolution branches must be objects")
        for parent, children in branches.items():
            _require(parent in ships, path, f"unknown parent ship {parent!r}")
            _references(children, ships, f"{path}/evolution_levels/{level}/{parent}")
            _require(all(ships[child]["tier"] == ships[parent]["tier"] + 1 for child in children),
                     path, "an evolution must advance exactly one tier")
        converted[int(level)] = branches
    document["evolution_levels"] = converted
    return document


def load_enemies(root=DEFINITIONS_ROOT):
    document, path = _read("enemies", root)
    enemies = _records(document, "enemies", path, ("name",), ("radius", "hp", "speed", "xp", "value", "sides"))
    for key, enemy in enemies.items():
        location = f"{path}/enemies/{key}"
        _number(enemy["hp"], location + "/hp", positive=True)
        _number(enemy["radius"], location + "/radius", positive=True)
        _number(enemy["sides"], location + "/sides", minimum=3, integer=True)
        _require(type(enemy.get("chapter")) is int and 0 <= enemy["chapter"] < 5, location, "invalid enemy chapter")
        for field in ("damage", "range", "period"):
            _number(enemy.get(field), location + "/" + field, positive=True)
        _require("attack" not in enemy or isinstance(enemy["attack"], str) and enemy["attack"] in ENEMY_ATTACKS,
                 location, "unsupported attack")
        _require("miniboss" not in enemy or type(enemy["miniboss"]) is bool, location, "miniboss must be boolean")
        _require(isinstance(enemy.get("intel"), tuple) and bool(enemy["intel"]), location, "missing intel array")
        for text in enemy["intel"]:
            _text(text, location + "/intel")
    rosters = document.get("chapter_enemies")
    _require(isinstance(rosters, tuple) and len(rosters) == 5, path, "expected five chapter rosters")
    for index, roster in enumerate(rosters):
        _references(roster, enemies, f"{path}/chapter_enemies/{index}")
        _require(len(roster) >= 5 and len(set(roster)) == len(roster), path, "each chapter needs five distinct enemies")
        _require(all(enemies[key]["chapter"] == index and not enemies[key].get("miniboss") for key in roster),
                 path, "regular rosters must match their chapter")
    minibosses = _mapping(document, "miniboss_types", path)
    _require(set(minibosses) == set(map(str, range(5))), path, "expected miniboss rosters for chapters 0..4")
    for chapter, roster in minibosses.items():
        _references(roster, enemies, f"{path}/miniboss_types/{chapter}")
        _require(len(roster) == 2 and len(set(roster)) == 2, path, "each chapter needs two distinct minibosses")
        _require(all(enemies[key].get("miniboss") for key in roster), path, "miniboss roster contains a regular enemy")
        _require(all(enemies[key]["chapter"] == int(chapter) for key in roster), path, "miniboss chapter mismatch")
    document["miniboss_types"] = {int(key): value for key, value in minibosses.items()}
    return document


def load_campaign(root=DEFINITIONS_ROOT):
    document, path = _read("campaign", root)
    chapters = document.get("chapters")
    _require(isinstance(chapters, tuple) and len(chapters) == 5, path, "expected five chapters")
    names = _mapping(document, "skill_names", path)
    tips = _mapping(document, "skill_tips", path)
    _require(set(names) == BOSS_SKILLS and set(tips) == BOSS_SKILLS, path, "unsupported or missing boss skill")
    enemies = load_enemies(root)["enemies"]
    for index, chapter in enumerate(chapters):
        location = f"{path}/chapters/{index}"
        _require(isinstance(chapter, dict), location, "expected a chapter object")
        for key in ("name", "map", "new_enemy", "boss", "rule"):
            _text(chapter.get(key), location + "/" + key)
        for key in ("color", "bg", "grid"):
            _color(chapter.get(key), location + "/" + key)
        _require(chapter["new_enemy"] in enemies, location, "unknown chapter enemy")
        _references(chapter.get("skills"), names, location + "/skills")
        _references(chapter["skills"], tips, location + "/skills")
        bosses = chapter.get("bosses")
        _require(isinstance(bosses, tuple) and len(bosses) == 2, location, "expected two bosses")
        for rank, boss in enumerate(bosses, 1):
            _text(boss.get("name"), location + "/bosses/name")
            for field in ("hp", "xp", "speed", "radius"):
                _number(boss.get(field), location + "/bosses/" + field, positive=True)
            _references(boss.get("skills"), names, location + "/bosses/skills")
            _require(len(boss["skills"]) == (3 if rank == 1 else 5)
                     and len(set(boss["skills"])) == len(boss["skills"]), location, "bosses require exactly 3/5 distinct skills")
            _require(boss.get("style") in ("defensive","melee","bullet_hell","artillery","annihilator"),
                     location, "invalid boss combat style")
        _require(chapter["skills"] == bosses[1]["skills"], location, "chapter skills must match its final boss")
    levels = document.get("levels")
    _require(isinstance(levels, tuple) and len(levels) == 100, path, "expected 100 authored levels")
    for index, level in enumerate(levels):
        location = f"{path}/levels/{index}"
        _require(level.get("chapter") == index // 20 and level.get("number") == index % 20 + 1,
                 location, "invalid chapter/level coordinates")
        number = level["number"]
        expected = "bonus" if number in (7, 17) else "boss" if number in (10, 20) else "combat"
        _require(level.get("kind") == expected, location, "invalid encounter kind")
        _require(level.get("boss_rank") == (1 if number == 10 else 2 if number == 20 else 0),
                 location, "invalid boss rank")
        for field in ("title", "objective", "formation", "environment"):
            _text(level.get(field), location + "/" + field)
        _require(level["formation"] in ("patrol","pincer","battery","convoy","escort","encirclement","gauntlet","salvage","boss"),
                 location, "invalid spawn formation")
        _require(level["environment"] in ("ambient","active","gauntlet","surge","crosswind","none"),
                 location, "invalid environment schedule")
        if expected == "bonus":
            _require(not level.get("pool") and level.get("duration") == 60, location, "bonus levels are 60-second supply-only encounters")
        else:
            _references(level.get("pool"), enemies, location + "/pool")
        _require(isinstance(level.get("weights"), tuple) and len(level["pool"]) == len(level["weights"]),
                 location, "spawn weights must match the roster")
        for weight in level["weights"]:
            _number(weight, location + "/weights", positive=True)
        for field in ("waves", "quota", "live_cap"):
            _number(level.get(field), location + "/" + field, integer=True)
        _require(1 <= level["live_cap"] <= 28, location, "live cap must stay in 1..28")
        _number(level.get("spawn_interval"), location + "/spawn_interval", positive=True)
        if expected == "combat":
            _require(1 <= level["waves"] <= 7 and level["quota"] > 0, location, "combat requires finite waves")
        for field in ("miniboss_chance", "elite_chance"):
            _number(level.get(field), location + "/" + field)
            _require(level[field] <= 1, location, "probability must be in 0..1")
    for key, value in (*names.items(), *tips.items()):
        _text(key, path)
        _text(value, path + "/" + key)
    return document


def load_upgrades(root=DEFINITIONS_ROOT):
    document, path = _read("upgrades", root)
    upgrades = _records(document, "upgrades", path, ("name", "text"), ("limit",))
    for key, upgrade in upgrades.items():
        _number(upgrade["limit"], f"{path}/upgrades/{key}/limit", integer=True, positive=True)
    fleet = load_ships(root)
    ships = fleet["ships"]
    parents = _mapping(document, "parents", path)
    _require(set(parents) == set(ships) - {"falcon"}, path, "every non-starter ship needs a parent")
    for child, parent in parents.items():
        _require(isinstance(parent, str) and parent in ships and ships[child]["tier"] == ships[parent]["tier"] + 1,
                 path, f"invalid parent for {child!r}")
    expected = {child: parent for branches in fleet["evolution_levels"].values()
                for parent, children in branches.items() for child in children}
    _require(parents == expected, path, "parents must match ships.json evolution_levels")
    kinds = document.get("part_types")
    _require(kinds == ("chassis", "weapon", "core"), path, "unsupported part types")
    names = _mapping(document, "part_names", path)
    _require(set(names) == set(kinds), path, "part_names must match part_types")
    for value in names.values():
        _text(value, path + "/part_names")
    _number(document.get("max_level"), path + "/max_level", integer=True, positive=True)
    return document


def load_items(root=DEFINITIONS_ROOT):
    document, path = _read("items", root)
    items = _records(document, "items", path, ("name", "effect", "text"), ("duration", "amount", "price", "tier"))
    for key, item in items.items():
        _require(item["effect"] in ITEM_EFFECTS, f"{path}/items/{key}", "unsupported item effect")
        _number(item["price"], f"{path}/items/{key}/price", integer=True)
        _number(item["tier"], f"{path}/items/{key}/tier", integer=True, positive=True)
    tuning = _records(document, "tuning", path, ("label", "text"), ())
    _require(set(tuning) == {"chassis", "weapon", "core"}, path, "unsupported tuning component")
    _number(document.get("tuning_limit"), path + "/tuning_limit", integer=True, positive=True)
    return document


def load_loot(root=DEFINITIONS_ROOT):
    document, path = _read("loot", root)
    crates = _records(document, "crate_types", path, (), ("hp", "drops"))
    for key, crate in crates.items():
        _number(crate["hp"], f"{path}/crate_types/{key}/hp", positive=True)
        _number(crate["drops"], f"{path}/crate_types/{key}/drops", integer=True, positive=True)
    _records(document, "pickups", path, ("name", "short"), ("duration", "weight"))
    _number(document.get("respawn_seconds"), path + "/respawn_seconds", positive=True)
    return document


def validate_all(root=DEFINITIONS_ROOT):
    """Used by release builds and tools, without initializing SDL or player data."""
    return {name: loader(root) for name, loader in zip(DOCUMENTS,
            (load_ships, load_enemies, load_campaign, load_upgrades, load_items, load_loot))}
