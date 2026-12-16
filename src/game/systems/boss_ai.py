"""Ten authored encounters: contextual rotations with readable attack/recovery."""
import math
import pygame
from game.systems.hostile_ai import zone, volley, ring, beam

V = pygame.Vector2
CHARGES = {"drill_charge", "chain_pursuit", "excavation_cross", "meteor_hunt", "rift_lunge", "dimensional_blade"}
LONG_RANGE = {"tracking_scan", "defense_nodes", "solar_rail", "converging_cannons", "paired_gates", "phase_lances"}


def begin_skill(boss, game):
    pattern = boss.pattern
    distance = (game.player-boss.pos).length()
    # A deterministic preference with recent-skill exclusion: contextual, learnable.
    next_index = (boss.skill_index+1) % len(pattern)
    if boss.cycles % 3 == 1:
        preferred = [i for i, skill in enumerate(pattern)
                     if i != boss.skill_index and ((distance > 380 and skill in CHARGES | LONG_RANGE)
                                                  or (distance < 160 and skill not in LONG_RANGE))]
        if preferred:
            next_index = preferred[boss.cycles % len(preferred)]
    boss.skill_index = next_index
    boss.skill = pattern[next_index]
    boss.cycles += 1
    boss.skill_time = 0.0
    # Telegraphs keep their full duration in phase 2; only recovery/fire intervals shorten.
    boss.skill_duration = (4.6 if boss.chapter==3 else 3.7 if boss.chapter==0 else 3.5)
    if boss.skill in ("reality_collapse", "chrono_fracture", "photosphere_collapse"):
        boss.skill_duration = 5.2
    boss.shot_timer = 0.0
    boss.shots = 0
    boss.locked_target = game.player.copy()
    delta = boss.locked_target-boss.pos
    boss.dash_direction = delta.normalize() if delta.length_squared() else V(1,0)
    game.audio.play("shield")
    prepare_attack(boss, game)


def prepare_attack(b, g):
    s,c,p,aim=b.skill,b.color,b.pos,b.dash_direction
    target=b.locked_target
    if s=="directional_guard":
        beam(g,p,aim,c,600,10,1.1)
    elif s=="tracking_scan":
        for i,angle in enumerate((-35,-17,0,17,35)):
            beam(g,p,aim.rotate(angle),c,850,13,1.0+i*.32)
    elif s=="defense_nodes":
        for i in range(3):
            origin=p+V(160,0).rotate(i*120)
            beam(g,origin,target-origin,c,650,11,1.0+i*.4)
    elif s=="absorber_window":
        zone(g,p,120,1.2,.4,color=c,kind="shockwave")
    elif s=="counter_grid":
        for i in range(3):
            origin=target+V(-420,(i-1)*95)
            beam(g,origin,(1,0),c,840,12,1.05+i*.4)
    elif s in CHARGES:
        zone(g,p,23,1.0,.18,p+aim*460,c)
        if s=="excavation_cross":
            beam(g,target-aim.rotate(90)*330,aim.rotate(90),c,660,18,2.0)
        if s in ("rift_lunge","dimensional_blade"):
            zone(g,target+aim.rotate(90)*230,40,1.0,.65,color=c,kind="emp")
    elif s=="hook_reposition":
        beam(g,p,aim.rotate(35),c,550,13,1.0)
    elif s=="crusher_spin":
        zone(g,p,165,1.05,1.0,color=c)
    elif s=="seismic_slam":
        for i in range(2):
            zone(g,p,390+i*110,1.05+i*.55,1.8,color=c,kind="shockwave")
    elif s=="ion_lattice":
        for i in (-2,-1,1,2):
            beam(g,target+V(i*115,-380),(0,1),c,760,12,1.0+abs(i)*.22)
    elif s=="nebula_pools":
        for i in range(5):
            zone(g,target+V(145,0).rotate(45+i*60),65,1.05+i*.12,2.0,color=c)
    elif s in ("phase_lances","phantom_relay"):
        zone(g,target+aim.rotate(90)*240,35,1.0,.45,color=c,kind="emp")
    elif s=="solar_rail":
        beam(g,p,aim,c,1250,32,1.5,kind="heat")
    elif s=="triangulated_artillery":
        for i in range(3):
            zone(g,target+V(130,0).rotate(i*120+30),85,1.45+i*.35,.6,color=c,kind="heat")
    elif s=="thermal_broadside":
        for i in (-1,0,1):
            beam(g,p+aim.rotate(90)*i*125,aim,c,1100,22,1.35+(i+1)*.45,kind="heat")
    elif s=="converging_cannons":
        for side in (-1,1):
            origin=p+aim.rotate(90)*side*200
            beam(g,origin,target-origin,c,1250,25,1.55+side*.12,kind="heat")
    elif s=="sunfall_bomb":
        zone(g,target,330,1.65,1.7,color=c,kind="shockwave")
    elif s=="flare_corridor":
        for i in (-2,-1,1,2):
            beam(g,target+V(i*145,-420),(0,1),c,840,30,1.35+abs(i)*.22,kind="heat")
    elif s=="photosphere_collapse":
        # Four outer sectors surround, never cover, the blue safe center.
        for i in range(4):
            zone(g,target+V(245,0).rotate(i*90),140,1.65,2.2,color=c,kind="heat")
        g.combat_rings.append([target.copy(),90,3.9,(105,226,255)])
    elif s in ("paired_gates","reality_collapse"):
        axis=aim.rotate(90)*290
        zone(g,target-axis,45,1.1,2.5,target+axis,c,"portal")
        if s=="reality_collapse":
            zone(g,target+aim*165,165,1.45,2.5,color=c,kind="blackhole")
            for side in (-1,1):
                zone(g,target+axis*side*.65,60,2.5,.5,color=c)
    elif s in ("gravity_well","event_horizon"):
        zone(g,target+aim*140,225,1.25,2.25,color=c,kind="blackhole")
        if s=="event_horizon":
            zone(g,target-aim*200,190,1.8,1.8,color=c,kind="repulsor")
    elif s=="chrono_fracture":
        zone(g,target,280,1.1,2.1,color=(130,216,255),kind="stasis")


def update_boss(b, dt, g):
    from game.systems.status_effects import update_actor_burn, FROZEN_CHILL_DURATION
    real_dt=dt
    b.hit_flash=max(0,b.hit_flash-dt)
    b.age+=dt
    update_actor_burn(b, dt, g)
    if b.hp <= 0:
        return
    frozen=getattr(b,"frozen_time",0.0)
    if frozen>0.0:
        b.frozen_time=max(0.0,frozen-dt)
        if b.frozen_time <= 0.0:
            b.frost_chill_time = max(getattr(b, "frost_chill_time", 0.0), FROZEN_CHILL_DURATION)
        b.slow_time=max(0,b.slow_time-dt)
        return
    chill=getattr(b,"frost_chill_time",0.0)
    if chill>0.0:
        b.frost_chill_time=max(0.0,chill-dt)
    slowed=b.slow_time>0 or chill>0.0
    b.slow_time=max(0,b.slow_time-dt)
    if b.stun_time>0:
        b.stun_time=max(0,b.stun_time-dt)
        return
    if b.rank==2 and b.hp < b.max_hp*.5 and not b.phase2:
        b.phase2=True
        b.enraged=True
        b.phase_timer=1.25
        b.skill=""
        b.skill_index=-1
        b.skill_time=b.skill_duration
        g.phase_notice=3
        g.burst(b.pos,b.color,65,1.8)
        g.audio.play("evolve")
        # Transformation is a genuine breathing window, not an invisible hit.
        g.hostile_bullets[:]=[shot for shot in g.hostile_bullets
                            if (shot.pos-g.player).length_squared()>200**2]
        g.danger_zones.clear()
    if b.phase_timer>0:
        b.phase_timer=max(0,b.phase_timer-real_dt)
        return
    # Frost affects every boss' movement and cadence, without erasing telegraphs.
    if slowed:
        dt*=.55
    b.skill_time+=dt
    b.shot_timer-=dt
    if b.skill_time>=b.skill_duration:
        b.begin_skill(g)
    move_boss(b,dt,g)
    fire_pattern(b,g)


def move_boss(b,dt,g):
    offset=g.player-b.pos
    distance=offset.length()
    direction=offset/distance if distance else V(1,0)
    speed=b.definition["speed"]
    if b.phase2:
        speed*=1.22
    if distance>460:
        speed*=1.35
    t=b.skill_time
    if b.skill in CHARGES and 1.0 <= t < 1.56:
        if b.skill in ("rift_lunge","dimensional_blade") and b.shots==0:
            b.pos=g.arena.clear_position(b.locked_target+b.dash_direction.rotate(90)*230,b.radius)
            delta=b.locked_target-b.pos
            b.dash_direction=delta.normalize() if delta.length_squared() else V(1,0)
            b.shots=1
        velocity=b.dash_direction*(700 if b.chapter==1 else 620)
    elif b.skill in CHARGES and 1.56 <= t < 2.3:
        velocity=V()  # explicit punish window after a heavy charge
    elif b.chapter==0:
        velocity=direction*(speed if distance>330 else -speed*.4 if distance<230 else 0)
        velocity+=direction.rotate(90)*speed*.25*math.sin(b.age)
    elif b.chapter==1:
        velocity=direction*speed*(1 if distance>175 else .15)
        if b.skill=="crusher_spin":
            velocity*=.15
    elif b.chapter==2:
        velocity=direction*(speed*.7 if distance>340 else -speed*.4 if distance<220 else 0)
        velocity+=direction.rotate(90)*speed*math.sin(b.age*(1.6 if b.phase2 else .65))
    elif b.chapter==3:
        # Bounded retreat and long firing stops let melee ships close in.
        velocity=direction*(speed if distance>560 else -speed*.5 if distance<285 else 0)
        if t>.5:
            velocity*=.1
    else:
        preferred=170 if b.cycles%2 else 350
        velocity=direction*(speed if distance>preferred else -speed*.35)
        velocity+=direction.rotate(90)*speed*.45*math.sin(b.age)
    b.pos=g.arena.move(b.pos,velocity*dt,b.radius)


def fire_pattern(b,g):
    s,t=b.skill,b.skill_time
    if t<1.05 or b.shot_timer>0:
        return
    c,p=b.color,b.pos
    delta=g.player-p
    aim=delta.normalize() if delta.length_squared() else V(1,0)
    interval=.48
    if s=="directional_guard" and b.shots<3:
        volley(g,p,b.dash_direction,(-12,0,12),205,c)
    elif s=="absorber_window" and b.shots<2:
        ring(g,p,18,b.cycles*27,165,c,gap=aim.as_polar()[1])
        interval=.8
    elif s=="bastion_salvo" and b.shots<3:
        for side in (-1,1):
            origin=p+aim.rotate(90)*side*90
            volley(g,origin,aim,(-23,-11,11,23),215,c,7)
    elif s=="fortress_satellites":
        for side in (-1,1):
            origin=p+V(side*130,0).rotate(b.age*45)
            ring(g,origin,14,b.shots*14,170,c,gap=aim.as_polar()[1])
        interval=.7
    elif s=="orbital_reversal" and b.shots<3:
        ring(g,p,24,b.shots*22,190,c,gap=aim.as_polar()[1],turn=(-12 if b.shots%2 else 12))
        interval=.65
    elif s=="hook_reposition" and b.shots<2:
        side=aim.rotate(70 if b.shots==0 else -70)
        b.pos=g.arena.clear_position(p+side*120,b.radius)
        zone(g,b.pos+aim*105,95,.9,.35,color=c)
        interval=1.0
    elif s=="ore_saw" and b.shots<3:
        volley(g,p,aim,(-75,-35,35,75),145,c,10,turn=32)
        interval=.65
    elif s in ("chain_pursuit","meteor_hunt") and b.shots<2 and t>1.65:
        b.dash_direction=aim
        zone(g,p,21,.8,.16,p+aim*350,c)
        b.skill_time=.15
        b.shots+=1
        b.shot_timer=1.45
        if s=="meteor_hunt":
            zone(g,g.player+aim.rotate(90)*100,75,1.2,.5,color=c)
        return
    elif s=="orbiting_orbs" and b.shots<4:
        volley(g,p,aim,(-65,-35,35,65),145,c,12,turn=10)
    elif s=="spiral_garden":
        volley(g,p,(1,0),(b.shots*19,b.shots*19+180),190,c,6)
        interval=.15
    elif s=="petal_barrage" and b.shots<5:
        angles=[i*45+b.shots*9+j for i in range(8) for j in (-6,6)
                if i not in (1,2)]
        volley(g,p,(1,0),angles,180,c,6,turn=5)
        interval=.43
    elif s=="phase_lances" and b.shots==0:
        b.pos=g.arena.clear_position(b.locked_target+b.dash_direction.rotate(90)*240,b.radius)
        for i in (-1,0,1):
            beam(g,b.pos,(g.player-b.pos).rotate(i*17),c,850,12,.9+abs(i)*.2)
    elif s=="storm_maze" and b.shots<3:
        gap=(b.cycles+b.shots)%5
        for i in range(9):
            if abs(i-(gap+2))>1:
                volley(g,b.locked_target+V((i-4)*85,-370),(0,1),(0,),185,c,8)
        interval=.65
    elif s=="phantom_relay" and b.shots<4:
        source=b.locked_target+V(290,0).rotate(45+(b.shots%2)*180)
        zone(g,source,30,.65,.3,color=c,kind="emp")
        volley(g,source,b.locked_target-source,(-24,24),165,c,9)
    elif s=="radiation_front" and b.shots<3:
        for i in (-4,-3,-2,2,3,4):
            volley(g,b.locked_target+V(i*95,-380),(0,1),(0,),140,c,14,status="radiation")
        interval=.7
    elif s=="paired_gates" and b.shots<4:
        axis=b.dash_direction.rotate(90)*290
        origin=b.locked_target+axis*(1 if b.shots%2 else -1)
        volley(g,origin,g.player-origin,(-25,0,25),230,c,7)
        interval=.55
    elif s=="gravity_well" and b.shots<4:
        ring(g,p,16,b.shots*17,170,c,gap=aim.as_polar()[1],turn=14)
    elif s=="event_horizon" and b.shots<3:
        ring(g,p,20,b.shots*13,180,c,gap=aim.as_polar()[1],turn=-18)
        interval=.7
    elif s=="void_spiral":
        volley(g,p,(1,0),(b.shots*23,b.shots*23+160),210,c,6,turn=12)
        interval=.17
    elif s=="dimensional_blade" and b.shots==1 and t>1.65:
        zone(g,p+aim*135,110,.9,.35,color=c)
    elif s=="chrono_fracture" and b.shots==0:
        before=len(g.hostile_bullets)
        ring(g,b.locked_target,24,b.cycles*17,185,(130,216,255),gap=aim.as_polar()[1])
        for shot in g.hostile_bullets[before:]:
            shot.hold_time=1.8
    elif s=="reality_collapse" and b.shots<3 and t>1.4:
        origin=b.locked_target+V(290,0).rotate(b.cycles*35+b.shots*120)
        volley(g,origin,b.locked_target-origin,(-28,28),200,c,9,turn=8)
        interval=.8
    else:
        return
    b.shots+=1
    b.shot_timer=interval*(.8 if b.phase2 else 1)
