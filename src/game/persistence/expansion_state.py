"""Strict, versioned state for inventory, caches and station interactions."""
from game.entities.content import ITEMS, TUNING_LIMIT


def defaults():
    return dict(items={}, hotbar=[None]*9, bindings=list(range(49,58)), cache_timer=600.0,
                rift=None, loots=[], placed=[], station_broken=[], station_crimes=0,
                mini_spawned=False, reaper_bank=0.0, reaper_hits=0, fine_debt=0, forge={}, serums={}, cheats={}, elite_wave=-1)


def validate(state):
    from game.persistence.savegame import SaveError, check_value
    from game.systems.progression import PART_KEYS
    fail = lambda: SaveError("Invalid expedition inventory or world event state.")
    if not isinstance(state, dict) or set(state) != set(defaults()):
        raise fail()
    if (not isinstance(state["items"], dict) or any(key not in ITEMS or type(count) is not int or not 1 <= count <= 999
                                               for key,count in state["items"].items())):
        raise fail()
    if (not isinstance(state["hotbar"], list) or len(state["hotbar"]) != 9
            or any(key is not None and key not in ITEMS for key in state["hotbar"])
            or not isinstance(state["bindings"], list) or len(state["bindings"]) != 9
            or any(type(key) is not int or not 1 <= key <= 2**31-1 for key in state["bindings"])
            or len(set(state["bindings"])) != 9):
        raise fail()
    for key,maximum in (("cache_timer",900), ("reaper_bank",40), ("reaper_hits",2),
                        ("station_crimes",1000), ("fine_debt",1000000)):
        if not check_value(state[key],"number") or not 0 <= state[key] <= maximum:
            raise fail()
    from game.ui.player_panels import STAT_LIMITS
    if (type(state["elite_wave"]) is not int or not -1<=state["elite_wave"]<=2
            or not isinstance(state["cheats"],dict)
            or any(key not in STAT_LIMITS or not check_value(value,"number")
                   or not STAT_LIMITS[key][0]<=value<=STAT_LIMITS[key][1] for key,value in state["cheats"].items())):
        raise fail()
    if type(state["mini_spawned"]) is not bool:
        raise fail()
    if (not isinstance(state["serums"],dict) or any(key not in ("heal","energy")
            or not isinstance(value,list) or len(value)!=2
            or any(not check_value(number,"number") for number in value)
            or not 0<value[0]<=50 or not 0<value[1]<=10 for key,value in state["serums"].items())):
        raise fail()
    if (not isinstance(state["forge"],dict) or any(kind not in ("chassis","weapon","core")
            or type(rank) is not int or not 0 <= rank <= TUNING_LIMIT for kind,rank in state["forge"].items())):
        raise fail()
    if (not isinstance(state["station_broken"],list) or len(state["station_broken"])>160
            or any(not isinstance(key,str) or not key.startswith("junk:") or not key[5:].isdigit()
                   or int(key[5:])>=160 for key in state["station_broken"])):
        raise fail()
    rift = state["rift"]
    if rift is not None and (not isinstance(rift,dict) or set(rift)!={"pos","hp","age"}
            or not check_value(rift["pos"],"vector") or not check_value(rift["hp"],"number")
            or not 0 < rift["hp"] <= 12000 or not check_value(rift["age"],"number") or not 0 <= rift["age"] <= 1000000):
        raise fail()
    loots = state["loots"]
    if not isinstance(loots,list) or len(loots)>256:
        raise fail()
    for loot in loots:
        if (not isinstance(loot,dict) or set(loot)!={"pos","kind","amount","key","life","age"}
                or not check_value(loot["pos"],"vector") or loot["kind"] not in ("credits","part","item","flower")
                or type(loot["amount"]) is not int or not 1<=loot["amount"]<=100
                or not check_value(loot["life"],"number") or not 0<loot["life"]<=90
                or loot["kind"]=="flower" and loot["life"]>10
                or not check_value(loot["age"],"number") or loot["age"]<0
                or not isinstance(loot["key"],str)
                or loot["kind"]=="part" and loot["key"] not in PART_KEYS
                or loot["kind"]=="item" and loot["key"] not in ITEMS):
            raise fail()
    if not isinstance(state["placed"],list) or len(state["placed"])>32:
        raise fail()
    for prop in state["placed"]:
        if (not isinstance(prop,dict) or set(prop)!={"kind","pos","target","life","pulse"}
                or prop["kind"] not in ("mine","frost_trap","tesla_trap","grenade","emp")
                or not check_value(prop["pos"],"vector") or not check_value(prop["target"],"vector")
                or not check_value(prop["life"],"number") or not 0<prop["life"]<=35
                or not check_value(prop["pulse"],"number") or not 0<=prop["pulse"]<=5):
            raise fail()
    return state
