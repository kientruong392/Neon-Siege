"""Versioned JSON saves. Never execute data read from a save file."""

from datetime import datetime, timedelta, timezone
import copy
import json
import hashlib
import math
import os
from pathlib import Path
import random
import tempfile

VERSION = 14
MAX_FILE_BYTES = 2_000_000
RUN_MODES = {"playing", "evolution", "upgrade", "rest"}

GAME_FIELDS = {
    "stage_index": "int", "completed_levels": "int", "stage_cleared": "bool",
    "stage_timer": "number", "intermission_timer": "number", "player": "vector",
    "ship_id": "string", "health": "number", "shield": "int", "shield_charge": "number",
    "level": "int", "xp": "int", "score": "int", "best": "int", "elapsed": "number",
    "spawn_timer": "number", "shot_timer": "number", "invincible": "number",
    "level_banner": "number", "banner_title": "string", "banner_subtitle": "string",
    "total_kills": "int", "bosses_defeated": "int", "god_mode": "bool",
    "cheat_unlocked": "bool", "cheat_enabled": "bool", "cheat_damage": "number",
    "cheat_rate": "number", "cheat_health": "number", "world_seed": "int", "world_origin": "vector",
    "missile_timer": "number", "charge_time": "number",
    "prism_heat": "number", "prism_idle": "number", "prism_lock": "number",
    "tempest_shots": "int",
    "radiation_time": "number", "jam_time": "number",
}
ENEMY_FIELDS = {
    "kind": "string", "pos": "vector", "hp": "number", "max_hp": "number",
    "radius": "number", "speed": "number", "xp": "int", "value": "int",
    "color": "color", "fragment": "bool", "chapter": "int", "rotation": "number", "elite": "bool",
    "age": "number", "cooldown": "number", "charge_time": "number",
    "locked_direction": "vector", "warning": "bool", "protected": "bool", "armed": "bool",
    "tempest_hits": "int", "stun_time": "number", "slow_time": "number",
    "armor_hp": "number", "max_armor": "number", "state_time": "number", "teleport_target": "vector",
}
BULLET_FIELDS = {
    "pos": "vector", "vel": "vector", "life": "number", "radius": "number",
    "damage": "number", "pierce": "int", "color": "color",
    "kind": "string", "blast_radius": "number", "homing": "bool",
    "prop_hits": "string_set", "bounces": "int", "shock": "bool",
    "source": "string", "aim_target": "optional_vector", "frost": "bool",
}
HOSTILE_FIELDS = {"pos": "vector", "vel": "vector", "life": "number", "radius": "number",
                  "color": "color", "damage": "number", "hold_time": "number",
                  "turn_rate": "number", "status": "string"}
ZONE_FIELDS = {"pos": "vector", "end": "optional_vector", "radius": "number",
               "warning": "number", "duration": "number", "age": "number", "color": "color", "kind": "string"}
MEDKIT_FIELDS = {"pos": "vector", "life": "number", "phase": "number", "vel": "vector"}
BOSS_FIELDS = {
    "chapter": "int", "rank": "int", "hp": "number", "max_hp": "int", "pos": "vector", "age": "number",
    "skill_index": "int", "skill": "string", "skill_time": "number", "skill_duration": "number",
    "shot_timer": "number", "shots": "int", "cycles": "int", "locked_target": "vector",
    "dash_direction": "vector", "enraged": "bool", "phase2": "bool", "phase_timer": "number",
    "tempest_hits": "int", "stun_time": "number", "slow_time": "number",
}
PICKUP_FIELDS = {"pos": "vector", "kind": "string", "life": "number", "phase": "number", "vel": "vector"}
PROP_FIELDS = {"key": "string", "hp": "number", "expires": "number",
               "offset": "vector", "velocity": "vector", "push_age": "number"}


class SaveError(ValueError):
    pass


def pack(actor, fields):
    record = {}
    for name, kind in fields.items():
        value = getattr(actor, name)
        record[name] = sorted(value) if kind == "string_set" else list(value) if value is not None and kind in ("vector", "optional_vector", "color") else value
    return record


def check_value(value, kind):
    if kind == "string_set":
        return isinstance(value, list) and len(value) <= 32 and all(isinstance(item, str) and len(item) <= 64 for item in value)
    if kind == "optional_vector" and value is None:
        return True
    if kind in ("vector", "optional_vector", "color"):
        length = 3 if kind == "color" else 2
        return (isinstance(value, list) and len(value) == length
                and all(type(part) in (int, float) and math.isfinite(part)
                        and (0 <= part <= 255 if kind == "color" else abs(part) <= 1e12) for part in value))
    if kind == "bool":
        return type(value) is bool
    if kind == "string":
        return isinstance(value, str) and len(value) <= 150
    if kind == "int":
        return type(value) is int and abs(value) <= 1_000_000_000
    return type(value) in (int, float) and math.isfinite(value) and abs(value) <= 1_000_000_000


def check_record(record, fields):
    if (not isinstance(record, dict) or set(record) != set(fields)
            or any(not check_value(record[name], kind) for name, kind in fields.items())):
        raise SaveError("Invalid or incomplete save data.")


def restore(actor, record, fields, vector_type):
    for name, kind in fields.items():
        value = record[name]
        if kind in ("vector", "optional_vector") and value is not None:
            value = vector_type(value)
        elif kind == "color":
            value = tuple(int(part) for part in value)
        elif kind == "string_set":
            value = set(value)
        setattr(actor, name, value)
    return actor


def tuple_tree(value):
    return tuple(tuple_tree(part) for part in value) if isinstance(value, list) else value


def validate(data, ships, enemy_types, levels, evolution_levels):
    if not isinstance(data, dict) or data.get("version") != VERSION:
        raise SaveError("This save version is not supported.")
    check_record(data.get("run"), GAME_FIELDS)
    run = data["run"]
    index = run["stage_index"]
    mode = data.get("mode")
    if (type(data.get("chapter_restart", False)) is not bool
            or data.get("chapter_restart") and (index % 20 or run["stage_cleared"] or mode == "rest")):
        raise SaveError("Invalid chapter redeployment checkpoint.")
    if not isinstance(mode, str) or mode not in RUN_MODES or not 0 <= index < len(levels) or run["ship_id"] not in ships:
        raise SaveError("Invalid campaign progress.")
    from game.persistence.expansion_state import validate as validate_extras
    from game.entities.content import tuned_value, apply_level_scale
    extras = validate_extras(data.get("extras"))
    ship = dict(ships[run["ship_id"]])
    for stat in ("max_health", "armor"):
        ship[stat] = apply_level_scale(stat, tuned_value(ship, stat, extras["forge"]), run["level"])
    if not 0 <= run["tempest_shots"] <= 50:
        raise SaveError("Invalid Tempest firing charge.")
    for field, limit in (("prism_heat", 20), ("prism_idle", 5), ("prism_lock", 5)):
        if not 0 <= run[field] <= limit:
            raise SaveError("Invalid beam heat state.")
    stage = levels[index]
    from game.systems.progression import validate_systems, validate_voyage
    enemy_records = data.get("enemies")
    if not isinstance(enemy_records, list):
        raise SaveError("Invalid enemy list.")
    systems = validate_systems(data.get("systems"), len(enemy_records))
    cheats=extras["cheats"] if run["cheat_enabled"] else {}
    voyage = validate_voyage(data.get("voyage"), cheats.get("armor_cap",ship["armor"] + 20 * systems["perks"].get("armor", 0)),cheats.get("energy_cap",100 + 20 * systems["perks"].get("energy_core", 0)))
    if voyage["at_station"] != (mode == "rest"):
        raise SaveError("Inconsistent station checkpoint.")
    if voyage["at_station"] and (not run["stage_cleared"] or run["completed_levels"] % 5):
        raise SaveError("Invalid station location.")
    if systems["lives"] < 1:
        raise SaveError("No remaining lives in active campaign.")
    if (mode == "upgrade") != bool(systems["perk_choices"]):
        raise SaveError("Inconsistent upgrade choice.")
    maximum = run["cheat_health"] if run["cheat_enabled"] and run["cheat_health"] else ship["max_health"] + 20 * systems["perks"].get("hull", 0)
    if (not 0 < run["health"] <= maximum or not 0 <= run["shield"] <= cheats.get("max_shield",ship.get("max_shield", 0) + systems["perks"].get("shield", 0))
            or not 1 <= run["level"] <= 25 or run["xp"] < 0
            or not 0 <= run["stage_timer"] <= 100000 or run["elapsed"] < 0
            or run["completed_levels"] != index + int(run["stage_cleared"])
            or (mode == "rest" and not run["stage_cleared"])
            or run["completed_levels"] >= len(levels)
            or run["intermission_timer"] < 0 or run["shield_charge"] < 0
            or run["score"] < 0 or run["total_kills"] < 0 or not 0 <= run["bosses_defeated"] <= 10
            or not 0 <= run["radiation_time"] <= 4 or not 0 <= run["jam_time"] <= .3):
        raise SaveError("Inconsistent campaign state.")
    if (run["cheat_enabled"] and not run["cheat_unlocked"] or not 0 <= run["cheat_damage"] <= 100000
            or not 0 <= run["cheat_rate"] <= 60 or not 0 <= run["cheat_health"] <= 100000
            or run["cheat_health"] and run["cheat_health"] < 1 or not 0 <= run["world_seed"] < 1_000_000_000
            or run["missile_timer"] < 0 or not 0 <= run["charge_time"] <= max(2.5,ship.get("charge_max",0))):
        raise SaveError("Invalid cheat controls or world state.")
    for name in ("seen_enemies", "pending_intel", "upgrade_choices"):
        if not isinstance(data.get(name), list) or len(data[name]) > 128:
            raise SaveError("Invalid campaign selections.")
    if any(kind not in enemy_types for name in ("seen_enemies", "pending_intel") for kind in data[name]):
        raise SaveError("Unknown enemy in save.")
    if mode == "intel" and not data["pending_intel"]:
        raise SaveError("Missing enemy briefing.")
    choices = data["upgrade_choices"]
    expected = next((branches[run["ship_id"]] for branches in evolution_levels.values()
                     if run["ship_id"] in branches), ())
    if mode == "evolution" and (run["level"] < 10 or run["level"] % 10 or ship["tier"] >= 2
                                or len(set(choices)) != len(choices) or any(name not in expected for name in choices)):
        raise SaveError("Invalid ship evolution selection.")
    if mode != "evolution" and choices:
        raise SaveError("Unexpected ship evolution selection.")
    from game.entities.loot import PICKUPS, BUFF_DURATIONS
    buffs = data.get("buffs")
    if (not isinstance(buffs, dict) or not set(buffs).issubset(set(BUFF_DURATIONS))
            or any(not check_value(value, "number") or not 0 <= value <= max(50, BUFF_DURATIONS[kind])
                   for kind, value in buffs.items())):
        raise SaveError("Invalid temporary buffs.")
    changes = data.get("prop_changes")
    if not isinstance(changes, list) or len(changes) > 1024:
        raise SaveError("Invalid supply prop state.")
    keys = set()
    for change in changes:
        check_record(change, PROP_FIELDS)
        try:
            parts = change["key"].split(":")
            if len(parts) != 3 or not all(abs(int(part)) < 10_000_000_000 for part in parts) or not 0 <= int(parts[2]) <= 101:
                raise ValueError
        except ValueError as exc:
            raise SaveError("Invalid supply prop ID.") from exc
        if (change["key"] in keys or not 0 <= change["hp"] <= 150
                or not 0 <= change["expires"] <= run["elapsed"] + 91
                or sum(v*v for v in change["offset"]) > 100.01 ** 2
                or sum(v*v for v in change["velocity"]) > 100.01 ** 2
                or not 0 <= change["push_age"] <= run["stage_timer"] + .01):
            raise SaveError("Invalid supply prop history.")
        keys.add(change["key"])
    pickups = data.get("pickups")
    if not isinstance(pickups, list) or len(pickups) > 128:
        raise SaveError("Invalid pickup list.")
    for pickup in pickups:
        base_pickup = {k: v for k, v in pickup.items() if k != "tier"} if isinstance(pickup, dict) else pickup
        check_record(base_pickup, PICKUP_FIELDS)
        tier = pickup.get("tier", 1)
        if (pickup["kind"] not in PICKUPS or not 0 < pickup["life"] <= 22
                or sum(part ** 2 for part in pickup["vel"]) > 64 ** 2
                or type(tier) is not int or not 1 <= tier <= 3):
            raise SaveError("Invalid supply pickup.")
    for name, fields, limit in (("enemies", ENEMY_FIELDS, 250), ("bullets", BULLET_FIELDS, 1000),
                                ("hostile_bullets", HOSTILE_FIELDS, 1000), ("danger_zones", ZONE_FIELDS, 100),
                                ("medkits", MEDKIT_FIELDS, 150)):
        records = data.get(name)
        if not isinstance(records, list) or len(records) > limit:
            raise SaveError("Invalid combat entity list.")
        for record in records:
            check_record(record, fields)
            if name == "medkits" and sum(part ** 2 for part in record["vel"]) > 64 ** 2:
                raise SaveError("Invalid medkit drift velocity.")
            if "radius" in record and not 0 < record["radius"] <= (1200 if name=="danger_zones" else 250):
                raise SaveError("Invalid combat entity size.")
            if name == "bullets" and (record["kind"] not in ("plasma", "missile", "charged")
                                       or not 0 <= record["blast_radius"] <= 310
                                       or not 0 <= record["bounces"] <= 3):
                raise SaveError("Invalid player weapon.")
            if name == "enemies":
                if (not 0 <= record["tempest_hits"] < 50 or not 0 <= record["stun_time"] <= 3.0
                        or not 0 <= record["slow_time"] <= 2.5):
                    raise SaveError("Invalid hostile stun state.")
                if (record["kind"] not in enemy_types or record["chapter"] != stage.chapter
                        or not 0 < record["hp"] <= record["max_hp"] <= 40000
                        or not 0 <= record["armor_hp"] <= record["max_armor"] <= 10000
                        or not 0 <= record["state_time"] <= 10):
                    raise SaveError("Invalid hostile state.")
            if name == "danger_zones":
                if record["kind"] not in ("blast", "portal", "blackhole", "stasis", "repulsor",
                                          "emp", "heat", "radiation", "shockwave"):
                    raise SaveError("Invalid spatial hazard.")
                if record["warning"] < 0 or record["duration"] <= 0 or record["age"] < 0:
                    raise SaveError("Invalid attack warning.")
                if record["end"] == record["pos"]:
                    raise SaveError("Invalid beam path.")
            if name == "hostile_bullets" and not 0 <= record["hold_time"] <= 3:
                raise SaveError("Invalid stopped projectile.")
            if name == "hostile_bullets" and (not -180 <= record["turn_rate"] <= 180
                                               or record["status"] not in ("", "radiation")):
                raise SaveError("Invalid hostile projectile behavior.")
    hit_lists = data.get("bullet_hits")
    if not isinstance(hit_lists, list) or len(hit_lists) != len(data["bullets"]):
        raise SaveError("Invalid projectile history.")
    for hits in hit_lists:
        if (not isinstance(hits, list) or len(hits) > 250
                or any(type(index) is not int or not 0 <= index < len(data["enemies"]) for index in hits)):
            raise SaveError("Invalid projectile target.")
    boss = data.get("boss")
    if stage.boss:
        check_record(boss, BOSS_FIELDS)
        from game.entities.campaign import CHAPTERS
        skills = CHAPTERS[stage.chapter]["bosses"][stage.boss_rank-1]["skills"]
        if (boss["chapter"] != stage.chapter or boss["rank"] != stage.boss_rank
                or stage.boss_rank==1 and boss["phase2"] or not 0 <= boss["hp"] <= boss["max_hp"]
                or boss["max_hp"] <= 0 or boss["skill"] not in ("",) + skills
                or not -1 <= boss["skill_index"] <= 4
                or boss["skill_duration"] <= 0 or not 0 <= boss["phase_timer"] <= 5
                or not 0 <= boss["tempest_hits"] < 50 or not 0 <= boss["stun_time"] <= 3.0
                or not 0 <= boss["slow_time"] <= 2.5):
            raise SaveError("Invalid boss state.")
    elif boss is not None:
        raise SaveError("Unexpected chapter boss.")
    try:
        candidate_rng = random.Random()
        candidate_rng.setstate(tuple_tree(data["random_state"]))
        stamp = datetime.fromisoformat(data["saved_at"])
        if stamp.tzinfo is None:
            raise ValueError
    except (KeyError, ValueError, TypeError, OverflowError, RecursionError) as exc:
        raise SaveError("Invalid save metadata.") from exc
    return data


def migrate(data, ships, enemy_types):
    """Upgrade prior streaming saves; legacy fixed arenas import as checkpoints."""
    if isinstance(data,dict) and data.get("version")==13:
        if data.get("ended"):
            return dict(data,version=VERSION)
        from game.core.campaign_rules import legacy_index, bosses_before
        from game.entities.campaign import CHAPTERS, MINIBOSS_TYPES
        run=data.get("run")
        if not isinstance(run,dict) or type(run.get("stage_index")) is not int or not 0<=run["stage_index"]<50:
            raise SaveError("Invalid legacy campaign coordinates.")
        result=copy.deepcopy(data)
        result["version"]=VERSION
        run=result["run"]
        index=legacy_index(run["stage_index"])
        run.update(stage_index=index,completed_levels=index+int(run["stage_cleared"]),
                   bosses_defeated=bosses_before(index+int(run["stage_cleared"])),
                   radiation_time=0.0,jam_time=0.0)
        aliases={"warden":"tank","burst_scout":"drone","orbit_fighter":"crawler","rail_sniper":"mining",
                 "mine_layer":"bomber","frost_weaver":"eel","flame_sweeper":"flare","pulse_medic":"repair",
                 "rift_sniper":"jumper","boomerang":"wisp"}
        for chapter, roster in MINIBOSS_TYPES.items():
            for old in range(3):
                aliases[f"mini_{chapter}_{old}"]=roster[old%2]
        def translate(kind):
            return aliases.get(kind,kind)
        for key in ("seen_enemies","pending_intel"):
            result[key]=list(dict.fromkeys(translate(kind) for kind in result.get(key,[])
                                          if translate(kind) in enemy_types))
        for actor in result.get("enemies",[]):
            actor["kind"]=translate(actor["kind"])
            if actor["kind"] not in enemy_types:
                raise SaveError("Unknown legacy hostile.")
            armor=enemy_types[actor["kind"]].get("armor",0)
            actor.update(armor_hp=float(armor),max_armor=float(armor),state_time=0.0,teleport_target=list(actor["pos"]))
        for shot in result.get("hostile_bullets",[]):
            shot.update(turn_rate=0.0,status="")
        boss=result.get("boss")
        if boss is not None:
            definition=CHAPTERS[index//20]["bosses"][1]
            fraction=boss["hp"]/max(1,boss["max_hp"])
            boss.update(rank=2,hp=definition["hp"]*fraction,max_hp=definition["hp"],
                        skill="",skill_index=-1,skill_time=0.0,skill_duration=1.5,phase2=False,
                        enraged=False,phase_timer=1.0)
        result["campaign_migrated"]=True
        return result
    if isinstance(data,dict) and data.get("version")==12:
        if data.get("ended"):
            return dict(data,version=VERSION)
        from game.persistence.expansion_state import defaults
        extras=dict(defaults(),**data.get("extras",{}))
        extras["bindings"]=list(extras["bindings"])
        for slot,key in enumerate(extras["bindings"]):
            if key in (99,117):  # C/U now belong to the pilot and upgrades panels.
                extras["bindings"][slot]=next(k for k in range(49,58) if k not in extras["bindings"])
        extras["loots"]=[dict(loot,life=min(10,loot["life"])) if loot["kind"]=="flower" else dict(loot) for loot in extras["loots"]]
        run=dict(data["run"],cheat_enabled=data["run"]["cheat_unlocked"])
        old_hulls={"falcon":100,"raptor":100,"bulwark":130,"specter":110,"vanguard":175,
                   "tempest":115,"prism":120,"titan":180,"lance":155,"hydra":135,"nova":150,"reaper":190,"aegis":240}
        if not (run["cheat_enabled"] and run["cheat_health"]):
            from game.entities.content import tuned_value
            key=run["ship_id"];ranks=extras["forge"];bonus=20*data["systems"]["perks"].get("hull",0)
            old_max=round(old_hulls[key]*(1+.06*ranks.get("chassis",0)))+bonus
            new_max=tuned_value(ships[key],"max_health",ranks)+bonus
            run["health"]=max(1,min(new_max,run["health"]/old_max*new_max))
        converted=dict(data,version=13,extras=extras,run=run)
        converted["enemies"]=[dict(record,elite=False) for record in data.get("enemies",[])]
        return migrate(converted,ships,enemy_types)
    if isinstance(data, dict) and data.get("version") == 11:
        if data.get("ended"):
            return dict(data, version=VERSION)
        from game.persistence.expansion_state import defaults
        converted = dict(data, version=12, extras=defaults(), run=dict(data["run"], tempest_shots=0))
        converted["enemies"] = [dict(record, slow_time=0.0) for record in data.get("enemies",[])]
        converted["bullets"] = [dict(record, source="", aim_target=None, frost=False) for record in data.get("bullets",[])]
        converted["systems"] = dict(data["systems"], xp_gems=[dict(gem,rarity="normal") for gem in data["systems"]["xp_gems"]])
        if data.get("boss") is not None:
            converted["boss"] = dict(data["boss"],slow_time=0.0)
        return migrate(converted,ships,enemy_types)
    if isinstance(data, dict) and data.get("version") == 10:
        if data.get("ended"):
            return dict(data, version=VERSION)
        converted = dict(data, version=11)
        converted["hostile_bullets"] = [dict(record, hold_time=0.0) for record in data.get("hostile_bullets", [])]
        converted["danger_zones"] = [dict(record, kind="blast") for record in data.get("danger_zones", [])]
        boss = data.get("boss")
        if boss is not None and boss["chapter"] == 4:
            converted["boss"] = dict(boss, skill="", skill_index=-1, skill_time=1.5, skill_duration=1.5)
        return migrate(converted, ships, enemy_types)
    if isinstance(data, dict) and data.get("version") == 9:
        if data.get("ended"):
            return dict(data, version=VERSION)
        run, voyage = dict(data["run"]), dict(data["voyage"])
        if voyage["at_station"]:
            run["player"] = [value * 2 / 3 for value in run["player"]]
            voyage["dock_return"] = [value * 2 / 3 for value in voyage["dock_return"]]
        return migrate(dict(data, version=10, run=run, voyage=voyage), ships, enemy_types)
    if isinstance(data, dict) and data.get("version") == 8:
        if data.get("ended"):
            return dict(data, version=VERSION)
        run = dict(data["run"], tempest_shots=0)
        voyage = dict(data["voyage"])
        if voyage["at_station"]:
            run["player"] = [value * 3 for value in run["player"]]
            voyage["dock_return"] = [value * 3 for value in voyage["dock_return"]]
        bullets = []
        for record in data.get("bullets", []):
            record = dict(record, shock=False)
            if record["kind"] == "charged":
                fraction = max(0, min(1, (record["radius"] - 18) / 28))
                record.update(radius=18 + round(36 * fraction),
                              blast_radius=100 + round(210 * fraction), pierce=0)
            bullets.append(record)
        return migrate(dict(data, version=9, run=run, voyage=voyage, bullets=bullets), ships, enemy_types)
    if isinstance(data, dict) and data.get("version") == 7:
        if data.get("ended"):
            return dict(data, version=VERSION)
        converted = dict(data, version=8)
        converted["run"] = dict(data["run"], prism_heat=0.0, prism_idle=0.0, prism_lock=0.0)
        converted["voyage"] = dict(data["voyage"], docked=False, dock_return=[0.0, 400.0])
        return migrate(converted, ships, enemy_types)
    if isinstance(data, dict) and data.get("version") == 6:
        if data.get("ended"):
            return dict(data, version=VERSION)
        converted = dict(data, version=7)
        converted["enemies"] = [dict(record, tempest_hits=0, stun_time=0.0) for record in data.get("enemies", [])]
        converted["bullets"] = [dict(record, bounces=0, shock=False) for record in data.get("bullets", [])]
        if data.get("boss") is not None:
            boss = dict(data["boss"], tempest_hits=0, stun_time=0.0)
            fraction = boss["hp"] / max(1, boss["max_hp"])
            boss["max_hp"] = round((190 + boss["chapter"] * 105) * 90 * .85)
            boss["hp"] = fraction * boss["max_hp"]
            converted["boss"] = boss
        return migrate(converted, ships, enemy_types)
    if isinstance(data, dict) and data.get("version") == 5:
        if data.get("ended"):
            return dict(data, version=VERSION)
        from game.systems.progression import default_voyage
        converted = dict(data, version=6)
        run = dict(data["run"])
        run["level"] = min(25, run["level"])
        if run["level"] >= 25:
            run["xp"] = 0
        converted["run"] = run
        if data.get("mode") == "evolution" and run["level"] % 10:
            converted["mode"] = "playing"
            converted["upgrade_choices"] = []
        if data.get("mode") in ("paused", "briefing", "intel", "intermission"):
            converted["mode"] = "playing"
        if data.get("mode") == "intermission":
            run["intermission_timer"] = 0
        state = default_voyage()
        state["run_id"] = hashlib.sha256((str(run["world_seed"]) + str(data.get("saved_at"))).encode()).hexdigest()[:24]
        state["armor"] = ships[run["ship_id"]]["armor"] + 20 * data["systems"]["perks"].get("armor", 0)
        state["clear_banner"] = 2.5 if run["stage_cleared"] else 0
        converted["voyage"] = state
        if data.get("boss") is not None:
            boss = dict(data["boss"])
            fraction = boss["hp"] / max(1, boss["max_hp"])
            boss["max_hp"] = (190 + boss["chapter"] * 105) * 90
            boss["hp"] = fraction * boss["max_hp"]
            boss.update(phase2=False, phase_timer=1.0)
            converted["boss"] = boss
        # Healing drops from old enemies are removed; supply repair pickups remain.
        converted["medkits"] = []
        return migrate(converted, ships, enemy_types)
    if isinstance(data, dict) and data.get("version") == 4:
        from game.systems.progression import default_systems
        converted = dict(data, version=5, systems=default_systems(), legacy_fleet=True)
        converted["mode"] = "playing" if data.get("mode") in ("paused", "evolution") else data.get("mode")
        converted["upgrade_choices"] = []
        changes = data.get("prop_changes")
        if not isinstance(changes, list) or len(changes) > 1024:
            raise SaveError("Invalid legacy supply records.")
        converted["prop_changes"] = []
        for record in changes:
            check_record(record, {"key": "string", "hp": "number", "expires": "number"})
            converted["prop_changes"].append(dict(record, offset=[0., 0.], velocity=[0., 0.], push_age=0.))
        return migrate(converted, ships, enemy_types)
    if isinstance(data, dict) and data.get("version") == 3:
        from game.rendering.terrain_art import free_velocity
        converted = dict(data, version=4)
        for name, fields in (("pickups", PICKUP_FIELDS), ("medkits", MEDKIT_FIELDS)):
            records = data.get(name)
            if not isinstance(records, list) or len(records) > (128 if name == "pickups" else 150):
                raise SaveError("Invalid legacy floating items.")
            converted[name] = []
            for record in records:
                check_record(record, {key: kind for key, kind in fields.items() if key != "vel"})
                salt = record.get("kind", "medkit")
                converted[name].append(dict(record, vel=list(free_velocity(record["pos"], salt))))
        return migrate(converted, ships, enemy_types)
    if isinstance(data, dict) and data.get("version") == 2:
        from game.entities.loot import BUFF_DURATIONS
        converted = dict(data)
        converted.update(version=3, buffs={kind: 0.0 for kind in BUFF_DURATIONS}, pickups=[], prop_changes=[])
        converted["bullets"] = [dict(record, prop_hits=[]) for record in data.get("bullets", [])]
        return migrate(converted, ships, enemy_types)
    if not isinstance(data, dict) or data.get("version") != 1:
        return data
    old = data.get("run")
    if (not isinstance(old, dict) or old.get("ship_id") not in ships
            or type(old.get("stage_index")) is not int or not 0 <= old["stage_index"] < 50):
        raise SaveError("Invalid legacy save.")
    # Build a fresh record rather than mutating the original file or its data.
    added = {"cheat_unlocked", "cheat_enabled", "cheat_damage", "cheat_rate", "cheat_health",
             "world_seed", "world_origin", "missile_timer", "charge_time", "prism_heat", "prism_idle", "prism_lock", "tempest_shots",
             "radiation_time", "jam_time"}
    original_fields = {key: kind for key, kind in GAME_FIELDS.items() if key not in added}
    check_record(old, original_fields)
    run = dict(old)
    index = min(49, old["stage_index"] + int(old["stage_cleared"]))
    old_max = {"falcon": 5, "raptor": 5, "bulwark": 7, "tempest": 6, "specter": 5, "titan": 9, "aegis": 8}
    run.update(stage_index=index, completed_levels=index, stage_cleared=False, stage_timer=0.0,
               intermission_timer=0.0, player=[0.0, 0.0], world_origin=[0.0, 0.0],
               health=max(1, ships[old["ship_id"]]["max_health"] * max(0, min(1, old["health"] / old_max.get(old["ship_id"], 5)))),
               shield=min(old["shield"], ships[old["ship_id"]].get("max_shield", 0)),
               cheat_unlocked=old["god_mode"], cheat_enabled=False, god_mode=False,
               cheat_damage=0.0, cheat_rate=0.0, cheat_health=0.0,
               world_seed=abs(old["score"] * 137 + 9031) % 1_000_000_000,
               missile_timer=0.0, charge_time=0.0, shot_timer=.25, spawn_timer=1.2, invincible=1.5)
    from game.entities.campaign import Boss, LEVELS
    boss = pack(Boss(index // 10), BOSS_FIELDS) if LEVELS[index].boss else None
    from game.systems.progression import default_systems
    from game.entities.loot import BUFF_DURATIONS
    converted = dict(version=5, systems=default_systems(), saved_at=data.get("saved_at", timestamp()), mode="briefing", run=run,
                seen_enemies=[kind for kind in data.get("seen_enemies", []) if kind in enemy_types],
                pending_intel=[], upgrade_choices=[], enemies=[], bullets=[], bullet_hits=[],
                hostile_bullets=[], danger_zones=[], medkits=[], boss=boss,
                random_state=data.get("random_state", random.getstate()), migrated=True,
                buffs={kind: 0.0 for kind in BUFF_DURATIONS}, pickups=[], prop_changes=[])
    return migrate(converted, ships, enemy_types)


def read(path):
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            raise SaveError("Save file is too large.")
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as exc:
        raise SaveError("No readable save file found.") from exc


def write(path, data):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix="neon-save-", suffix=".tmp", delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(data, handle, indent=2, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        temporary.replace(path)
    except (OSError, ValueError, TypeError) as exc:
        raise SaveError("Could not save the campaign. Previous save was kept.") from exc
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass


def timestamp():
    return datetime.now(timezone(timedelta(hours=7))).isoformat(timespec="seconds")
