"""Universal status effect logic: 3-tier Burn (with unlimited duration stacking & ember decay) and Frozen."""
import pygame

V = pygame.Vector2

BURN_TICK_INTERVAL = 0.5
BURN_BASE_DURATION = 2.0
FROZEN_CHILL_DURATION = 2.5

# Burn tier colors and DPS multipliers
BURN_TIER_COLORS = {
    1: (255, 148, 62),
    2: (255, 102, 42),
    3: (255, 68, 48),
}


def effective_burn_tier(burn_time, burn_stacks):
    """Return (active_tier 0..3, ember_scale) with automatic fade-down as burn_time nears 0."""
    if burn_time <= 0.0 or burn_stacks <= 0:
        return 0, 0.0
    if burn_time <= 0.8:
        # Dying embers: flame drops to smallest level with reduced damage.
        return 1, 0.60
    if burn_time <= 1.8:
        return min(int(burn_stacks), 2), 1.0
    return min(3, int(burn_stacks)), 1.0


def burn_dps_multiplier(tier, ember_scale=1.0):
    if tier <= 0:
        return 0.0
    base = {1: 1.0, 2: 2.1, 3: 3.5}.get(tier, 1.0)
    return base * ember_scale


def apply_actor_burn(game, target, duration=BURN_BASE_DURATION, power=14.0):
    """Apply or stack Burn on an Enemy/Boss/Dummy. Up to 3 intensity tiers; duration stacks with no cap."""
    if target is None or getattr(target, "hp", 0) <= 0:
        return False
    prev_stacks = getattr(target, "burn_stacks", 0)
    prev_time = getattr(target, "burn_time", 0.0)
    new_stacks = min(3, prev_stacks + 1)
    target.burn_stacks = new_stacks
    target.burn_time = prev_time + float(duration)
    target.burn_power = max(getattr(target, "burn_power", 0.0), float(power))
    if game and (prev_time <= 0.0 or new_stacks > prev_stacks):
        roman = {1: "I", 2: "II", 3: "III"}[new_stacks]
        col = BURN_TIER_COLORS[new_stacks]
        game.combat_text(target.pos - V(0, target.radius + 14), f"BURN {roman}", col, 0.95)
    return True


def update_actor_burn(actor, dt, game):
    """Tick Burn on an Enemy/Boss/Dummy, dealing scaled DoT every 0.5s without shattering ice."""
    btime = getattr(actor, "burn_time", 0.0)
    bstacks = getattr(actor, "burn_stacks", 0)
    if btime <= 0.0 or bstacks <= 0:
        actor.burn_time = 0.0
        actor.burn_stacks = 0
        actor.burn_tick = 0.0
        actor.burn_power = 0.0
        return
    tier, ember_scale = effective_burn_tier(btime, bstacks)
    actor.burn_time = max(0.0, btime - dt)
    actor.burn_tick = getattr(actor, "burn_tick", 0.0) + dt
    if actor.burn_tick >= BURN_TICK_INTERVAL and game and actor.hp > 0:
        ticks = int(actor.burn_tick // BURN_TICK_INTERVAL)
        actor.burn_tick -= ticks * BURN_TICK_INTERVAL
        base_power = max(8.0, getattr(actor, "burn_power", 14.0))
        dmg = base_power * burn_dps_multiplier(tier, ember_scale) * BURN_TICK_INTERVAL * ticks
        game.damage_target(actor, dmg, allow_procs=False)
        if actor.hp > 0:
            col = BURN_TIER_COLORS.get(tier, (255, 148, 62))
            game.burst(actor.pos, col, 2 + tier, 0.35)
    if actor.burn_time <= 0.0:
        actor.burn_stacks = 0
        actor.burn_tick = 0.0
        actor.burn_power = 0.0


def apply_player_burn(game, duration=BURN_BASE_DURATION):
    """Apply or stack Burn on the player ship. Stacks up to Tier 3; duration stacks without cap."""
    if (getattr(game, "in_trial", False) or getattr(game, "at_station", False)
            or getattr(game, "stage_cleared", False) or getattr(game, "mode", "") != "playing"
            or getattr(game, "is_invulnerable", False) or getattr(game, "cloak_time", 0.0) > 0):
        return False
    prev_stacks = getattr(game, "player_burn_stacks", 0)
    prev_time = getattr(game, "player_burn_time", 0.0)
    new_stacks = min(3, prev_stacks + 1)
    game.player_burn_stacks = new_stacks
    game.player_burn_time = max(2.2, prev_time + float(duration))
    if prev_time <= 0.0 or new_stacks > prev_stacks:
        roman = {1: "I", 2: "II", 3: "III"}[new_stacks]
        col = BURN_TIER_COLORS[new_stacks]
        game.combat_text(game.player - V(0, 30), f"BURNING {roman}", col, 1.1)
    return True


def clear_player_burn(game):
    game.player_burn_time = 0.0
    game.player_burn_stacks = 0
    game.player_burn_tick = 0.0


def update_player_burn(game, dt):
    """Tick Burn DoT on the player with tier-scaled DPS and dying-ember reduction."""
    if (getattr(game, "at_station", False) or getattr(game, "stage_cleared", False)
            or getattr(game, "in_trial", False) or getattr(game, "is_invulnerable", False)):
        if getattr(game, "player_burn_time", 0.0) > 0:
            clear_player_burn(game)
        return
    if getattr(game, "mode", "") != "playing":
        return
    btime = getattr(game, "player_burn_time", 0.0)
    bstacks = getattr(game, "player_burn_stacks", 0)
    if btime <= 0.0 or bstacks <= 0:
        clear_player_burn(game)
        return
    tier, ember_scale = effective_burn_tier(btime, bstacks)
    game.player_burn_time = max(0.0, btime - dt)
    if getattr(game, "cloak_time", 0.0) > 0:
        if game.player_burn_time <= 0.0:
            clear_player_burn(game)
        return
    # Continuous fiery ember trail while burning so flame persists visibly when flying out of fire zones.
    if int(getattr(game, "elapsed", 0.0) * 16) != int((getattr(game, "elapsed", 0.0) - dt) * 16):
        game.burst(game.player, BURN_TIER_COLORS.get(tier, (255, 148, 62)), 1, 0.35)
    game.player_burn_tick = getattr(game, "player_burn_tick", 0.0) + dt
    if game.player_burn_tick >= BURN_TICK_INTERVAL and game.health > 0:
        ticks = int(game.player_burn_tick // BURN_TICK_INTERVAL)
        game.player_burn_tick -= ticks * BURN_TICK_INTERVAL
        # Scaled player burn DPS so burning remains clearly felt outside the fire zone
        # across both low-HP starter ships and high-HP Tier-2 hulls.
        max_hp = max(100.0, float(getattr(game, "max_health", 100.0)))
        tier_dps = {
            1: max(6.0, max_hp * 0.012),
            2: max(12.0, max_hp * 0.024),
            3: max(20.0, max_hp * 0.038),
        }.get(tier, 6.0) * ember_scale
        tick_dmg = tier_dps * BURN_TICK_INTERVAL * ticks
        blocked = min(0.35, max(0.0, game.armor) / 300.0)
        hp_loss = tick_dmg * (1.0 - blocked)
        game.health = max(0.0, game.health - hp_loss)
        game.armor = max(0.0, game.armor - tick_dmg * 1.1)
        col = BURN_TIER_COLORS.get(tier, (255, 148, 62))
        game.burst(game.player, col, 3 + tier, 0.45)
        if hp_loss >= 1.0:
            game.combat_text(game.player - V(0, 26), f"-{round(hp_loss)}", col, 0.65)
        if game.health <= 0:
            clear_player_burn(game)
            game.begin_player_death()
            return
    if game.player_burn_time <= 0.0:
        clear_player_burn(game)
