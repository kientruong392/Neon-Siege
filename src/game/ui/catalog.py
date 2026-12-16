"""Animated encounter archive, upgrade index, hull introductions and fabrication."""
import math
import random
import pygame
from game.entities.campaign import ENEMY_TYPES, CHAPTERS, LEVELS, MINIBOSS_TYPES, SKILL_NAMES, Enemy, Boss
from game.entities.ships import SHIPS, draw_ship
from game.entities.content import TUNING, tuning_limit, tuning_ranks, label, wrapped, tuned_value
from game.ui.player_panels import stat_tile
from game.systems.progression import UPGRADES, PART_TYPES, PART_NAMES, PARENTS
from game.rendering.effects import draw_neon_halo
from game.systems.hostile_ai import enemy_stats

V=pygame.Vector2
CYAN=(95,233,243)
WHITE=(231,247,255)
GOLD=(255,221,108)
MUTED=(130,158,185)

MISSION_INTROS = {
    "waves": {
        "title": "HOSTILE WAVES",
        "role": "COMBAT SECTOR  |  WAVE ASSAULT",
        "color": (95, 233, 243),
        "tiles": (
            ("OBJECTIVE", "CLEAR WAVES", 1.0),
            ("SCALING", "2-6 WAVES", 0.72),
            ("THREATS", "ELITE & MINI", 0.80),
            ("REWARD", "PARTS & XP", 0.75),
        ),
        "desc": "Eliminate consecutive waves of hostile fleets to secure the sector. Higher chapters deploy more waves alongside elite formations and rare mini-bosses.",
    },
    "anchors": {
        "title": "RIFT ANCHORS",
        "role": "COMBAT SECTOR  |  PYLON DESTRUCTION",
        "color": (224, 102, 255),
        "tiles": (
            ("OBJECTIVE", "BREAK ANCHORS", 1.0),
            ("DEFENSE", "HEAVY ARMOR", 0.85),
            ("SPAWNS", "CONTINUOUS", 0.90),
            ("REWARD", "RIFT BONUS", 0.85),
        ),
        "desc": "Armored Rift Anchors tear open portals and continuously spawn hostile squads. Shatter every Anchor's shield and core to shut down spawns and clear the sector immediately.",
    },
    "beacon": {
        "title": "CAPTURE BEACONS",
        "role": "COMBAT SECTOR  |  ZONE CONTROL",
        "color": (98, 244, 164),
        "tiles": (
            ("OBJECTIVE", "HOLD ZONE", 1.0),
            ("SUPPORT", "4 TURRETS (E)", 0.85),
            ("DANGER", "HOSTILE SURGE", 0.82),
            ("REWARD", "BEACON BONUS", 0.88),
        ),
        "desc": "Stay inside each Beacon's transmission ring to upload data to 100%. Hold E on the 4 offline Rapid Turrets around each ring to activate fire support while fending off capture surges.",
    },
    "bounty": {
        "title": "BOUNTY HUNT",
        "role": "COMBAT SECTOR  |  VIP ELIMINATION",
        "color": (255, 206, 86),
        "tiles": (
            ("OBJECTIVE", "KILL VIPS", 1.0),
            ("GUARDS", "ESCORT SQUAD", 0.78),
            ("TRACKING", "GOLD MARKER", 0.95),
            ("REWARD", "2X CREDITS", 1.0),
        ),
        "desc": "Track down high-value VIP targets marked with gold rings on your radar. Eliminate all Bounty VIPs to immediately complete the sector and claim massive bonus credits.",
    },
    "siege": {
        "title": "SIEGE SURVIVAL",
        "role": "COMBAT SECTOR  |  TIMED ENDURANCE",
        "color": (255, 118, 92),
        "tiles": (
            ("OBJECTIVE", "SURVIVE TIMER", 1.0),
            ("PRESSURE", "NON-STOP", 0.92),
            ("TACTIC", "KITE & BOOST", 0.85),
            ("REWARD", "SIEGE BONUS", 0.90),
        ),
        "desc": "Endure relentless enemy assaults until the siege countdown hits zero. Use Boost Gates, Turrets, and mobility to stay alive — surviving the full timer purges all remaining hostiles.",
    },
    "salvage": {
        "title": "GOLDEN SALVAGE",
        "role": "BONUS SECTOR  |  TREASURE CHASE",
        "color": (255, 220, 92),
        "tiles": (
            ("OBJECTIVE", "SHOOT VAULTS", 1.0),
            ("DANGER", "RED X MIMICS", 0.85),
            ("SPEED", "FAST DRIFT", 0.80),
            ("REWARD", "GOLD & PARTS", 1.0),
        ),
        "desc": "Chase drifting golden vaults and blast them open for credits and rare ship parts before the timer expires. Never shoot or touch red X Mimics — they detonate instantly!",
    },
}


class CatalogUI:
    def __init__(self,game):
        self.game=game
        self.page=0
        self.selected=None
        self.previews={}
        self.chapter=0
        self.elite_view=False

    def entries(self):
        if self.game.mode=="upgrade_index":
            return list(UPGRADES)
        pool=set(kind for stage in LEVELS[self.chapter*20:self.chapter*20+20] for kind in stage.pool)
        return ["enemy:"+key for key,data in ENEMY_TYPES.items() if key in pool and not data.get("miniboss")]+[
                "enemy:"+key for key in MINIBOSS_TYPES[self.chapter]]+[f"boss:{self.chapter}:1",f"boss:{self.chapter}:2"]

    def unlocked(self,key):
        token="upgrade:"+key if key in UPGRADES else key
        if key and key.startswith("boss:") and key.endswith(":2") and key.rsplit(":",1)[0] in self.game.profile["discoveries"]:
            return True
        return token in self.game.profile["discoveries"] or key in UPGRADES and self.game.perks.get(key,0)>0

    @staticmethod
    def type_name(key):
        if key in UPGRADES:return "SYSTEM UPGRADE"
        if key.startswith("boss:"):return "CHAPTER FINAL BOSS" if key.endswith(":2") else "MIDPOINT BOSS"
        if key.startswith("ship:"):return "PLAYER WARSHIP"
        return "MINI BOSS" if ENEMY_TYPES[key[6:]].get("miniboss") else "REGULAR ENEMY"

    @staticmethod
    def lock(surface,center):
        p=V(center)
        pygame.draw.rect(surface,(189,202,221),(p.x-8,p.y-1,16,13),2,border_radius=2)
        pygame.draw.arc(surface,(189,202,221),(p.x-6,p.y-10,12,16),0,math.pi,2)

    def metrics(self,key):
        if key in UPGRADES:
            data=UPGRADES[key]
            return [("MAX RANK",str(data["limit"]),1),("RUN RANK",str(self.game.perks.get(key,0)),self.game.perks.get(key,0)/data["limit"])]
        if key.startswith("boss:"):
            actor=self.preview(key);xp=actor.definition["xp"];index=actor.chapter*20+(9 if actor.rank==1 else 19)
            return [("HULL",f"{actor.max_hp:,}",actor.max_hp/65000),("PHASES","1 PHASE" if actor.rank==1 else "2 (<50% HP)",.5),
                    ("CONTACT DMG",f"{35*(1+index*.025):.1f}",.6),
                    ("BASE XP",str(xp),xp/10000),("GOLD XP (20%)",str(xp*2),.2),("PURPLE XP (2%)",str(xp*10),.02),
                    ("SHOT DAMAGE",f"{16*(1+index*.018):.1f}",.5),("SKILLS",str(len(actor.definition["skills"])),1)]
        data=ENEMY_TYPES[key[6:]]
        stats=enemy_stats(key[6:],self.chapter,6 if self.elite_view else 1,self.elite_view)
        hp,xp,dmg,speed=round(stats["hp"]),stats["xp"],stats["damage"],stats["speed"]
        return [("HULL",f"{hp:,}",hp/2000),("SPEED",f"{speed:.0f}",speed/300),("CONTACT DMG",f"{dmg:.1f}",dmg/100),
                ("BASE XP",str(xp),xp/1500),("GOLD XP (20%)",str(xp*2),.2),("PURPLE XP (2%)",str(xp*10),.02),
                ("ATTACK RANGE",f"{data['range']:g}",data["range"]/800),
                ("ATTACK PERIOD",f"{data['period']:g}s",.5)]

    def preview(self,key):
        if key not in self.previews:
            state=random.getstate()
            try:
                if key.startswith("boss:"):
                    parts=key.split(":")
                    actor=Boss(int(parts[1]),int(parts[2]) if len(parts)>2 else 2)
                else:
                    kind=key[6:]
                    actor=Enemy(kind=kind,chapter=ENEMY_TYPES[kind]["chapter"],position=V())
                self.previews[key]=actor
            finally:
                random.setstate(state)
        return self.previews[key]

    def animate(self,surface,key,rect):
        game=self.game
        old_clip=surface.get_clip()
        surface.set_clip(rect)
        center=V(rect.center)
        t=game.menu_time
        if key.startswith("ship:"):
            ship_id=key[5:]
            angle=-math.pi/2+math.sin(t*.7)*.22
            draw_ship(surface,center,ship_id,angle,1.3,t)
            data=SHIPS[ship_id]
            if data["mode"] in ("projectile","charge"):
                for lane in range(min(5,max(1,data["shots"]))):
                    point=center+V((lane-(min(5,max(1,data["shots"]))-1)/2)*17,-25-(t*100)%75)
                    draw_neon_halo(surface,point,data["color"],10,120)
                    pygame.draw.circle(surface,data["color"],point,4)
            elif data["mode"] in ("laser","pulse_laser"):
                pygame.draw.line(surface,data["color"],center+V(0,-25),center+V(0,-95),7)
                if ship_id=="titan":
                    bolts=self.previews.get("bolts:titan")
                    if bolts is None:
                        bolts=[game.Bullet((0,0),(0,-1),data) for _ in range(2)]
                        for bolt in bolts:
                            bolt.source="titan";bolt.radius=data["side_bullet_radius"]
                        self.previews["bolts:titan"]=bolts
                    for sign,bolt in zip((-1,1),bolts):
                        bolt.pos=center+V(sign*33,-27-(t*110)%70)
                        bolt.draw(surface)
            elif data["mode"] in ("fan","melee"):
                radius=45+math.sin(t*2)*10
                pygame.draw.arc(surface,data["color"],(center.x-radius,center.y-radius,radius*2,radius*2),.3+t,2.4+t,3)
        elif key.startswith("mission:"):
            m_kind = key[8:]
            info = MISSION_INTROS.get(m_kind, MISSION_INTROS["waves"])
            col = info["color"]
            draw_neon_halo(surface, center, col, 86, 120)
            if m_kind == "anchors":
                pts = [center + V(46, 0).rotate(i * 60 + t * 28) for i in range(6)]
                pygame.draw.polygon(surface, (42, 16, 62), pts)
                pygame.draw.polygon(surface, col, pts, 3)
                pygame.draw.circle(surface, (118, 198, 255), (round(center.x), round(center.y)), 58, 2)
                pygame.draw.circle(surface, (255, 220, 255), (round(center.x), round(center.y)), round(14 + 4 * math.sin(t * 5)))
            elif m_kind == "beacon":
                r_out = 68
                pygame.draw.circle(surface, col, (round(center.x), round(center.y)), r_out, 2)
                sweep = (t * 0.65) % 1.0
                pygame.draw.circle(surface, (180, 255, 215), (round(center.x), round(center.y)), max(8, round(r_out * sweep)), 1)
                for ang in (45, 135, 225, 315):
                    tp = center + V(r_out + 10, 0).rotate(ang)
                    pygame.draw.rect(surface, (255, 206, 92), (round(tp.x - 6), round(tp.y - 6), 12, 12), 2)
                pygame.draw.polygon(surface, col, [center + V(0, -18), center + V(12, 8), center + V(-12, 8)], 2)
            elif m_kind == "bounty":
                pygame.draw.circle(surface, col, (round(center.x), round(center.y)), 52, 2)
                pygame.draw.circle(surface, (255, 86, 102), (round(center.x), round(center.y)), 34, 2)
                for ang in range(0, 360, 90):
                    a = center + V(22, 0).rotate(ang + t * 35)
                    b = center + V(66, 0).rotate(ang + t * 35)
                    pygame.draw.line(surface, col, a, b, 2)
                pygame.draw.polygon(surface, (255, 240, 180), [center + V(0, -16), center + V(16, 0), center + V(0, 16), center + V(-16, 0)])
            elif m_kind == "siege":
                pygame.draw.circle(surface, col, (round(center.x), round(center.y)), 56, 3)
                hand = center + V(0, -40).rotate(t * 95)
                pygame.draw.line(surface, WHITE, center, hand, 3)
                for i in range(6):
                    ep = center + V(82 - (t * 45 + i * 14) % 45, 0).rotate(i * 60 + t * 18)
                    pygame.draw.circle(surface, (255, 92, 105), (round(ep.x), round(ep.y)), 5)
            elif m_kind == "salvage":
                box = pygame.Rect(round(center.x - 36), round(center.y - 24 + math.sin(t * 3) * 6), 72, 48)
                pygame.draw.rect(surface, (118, 86, 20), box, border_radius=8)
                pygame.draw.rect(surface, col, box, 3, border_radius=8)
                pygame.draw.line(surface, col, (box.left + 8, box.centery), (box.right - 8, box.centery), 2)
                mx, my = round(center.x + 62), round(center.y - 34)
                pygame.draw.rect(surface, (130, 26, 34), (mx - 18, my - 14, 36, 28), border_radius=5)
                pygame.draw.rect(surface, (255, 76, 88), (mx - 18, my - 14, 36, 28), 2, border_radius=5)
                pygame.draw.line(surface, (255, 195, 195), (mx - 8, my - 6), (mx + 8, my + 6), 3)
                pygame.draw.line(surface, (255, 195, 195), (mx + 8, my - 6), (mx - 8, my + 6), 3)
            else:
                for row in range(3):
                    for col_i in range(3):
                        px = center.x + (col_i - 1) * 34 + math.sin(t * 2 + row) * 8
                        py = center.y + (row - 1) * 30
                        pts = [(px, py - 10), (px + 9, py + 8), (px - 9, py + 8)]
                        pygame.draw.polygon(surface, col if row == 0 else (255, 110, 128), pts, 2)
        elif key in UPGRADES:
            self.game.icons.draw(surface,"upgrades",key,center,120+round(math.sin(t*3)*5),angle=math.sin(t)*.15)
            pygame.draw.circle(surface,UPGRADES[key]["color"],center,78,1)
        else:
            actor=self.preview(key)
            actor.pos=center+V(math.sin(t)*9,math.cos(t*1.2)*6)
            actor.age=t
            actor.rotation=t
            actor.facing=V(0,-1).rotate(math.sin(t)*25)
            if isinstance(actor,Boss):
                actor.phase2=actor.rank==2 and int(t/8)%2==1
            original_radius=actor.radius
            actor.radius=max(10,round(min(rect.width,rect.height)*.26))
            old_elite=getattr(actor,"elite",False)
            if hasattr(actor,"elite"):actor.elite=self.elite_view and not ENEMY_TYPES.get(actor.kind,{}).get("miniboss")
            actor.draw(surface,V())
            if hasattr(actor,"elite"):actor.elite=old_elite
            actor.radius=original_radius
            color=actor.color
            data=ENEMY_TYPES.get(getattr(actor,"kind",""),{})
            count=(8 if isinstance(actor,Boss) or data.get("miniboss") else
                   3 if data.get("attack") or getattr(actor,"kind","") in ("gunner","warden") else 0)
            for index in range(count):
                offset=V(40+(t*50)%50,0).rotate(index*360/count+t*24)
                pygame.draw.circle(surface,color,center+offset,3)
        surface.set_clip(old_clip)

    @staticmethod
    def card(index):
        return pygame.Rect(45+(index%2)*224,136+(index//2)*92,212,82)

    def title(self,key):
        if key.startswith("mission:"):
            return MISSION_INTROS.get(key[8:], MISSION_INTROS["waves"])["title"]
        if key in UPGRADES:
            return UPGRADES[key]["name"]
        if key.startswith("ship:"):
            return SHIPS[key[5:]]["name"]
        if key.startswith("boss:"):
            return self.preview(key).name
        return ENEMY_TYPES[key[6:]]["name"]

    def description(self,key):
        if key.startswith("mission:"):
            return MISSION_INTROS.get(key[8:], MISSION_INTROS["waves"])["desc"]
        if key in UPGRADES:
            return UPGRADES[key]["text"]+f" Maximum rank: {UPGRADES[key]['limit']}."
        if key.startswith("ship:"):
            return SHIPS[key[5:]]["description"]
        if key.startswith("boss:"):
            actor=self.preview(key)
            return (("One phase, three skills. " if actor.rank==1 else "Two phases: 3 skills, then 5 below 50% HP. ")
                    +", ".join(SKILL_NAMES[x] for x in actor.definition["skills"]))
        return " ".join(ENEMY_TYPES[key[6:]]["intel"])

    def stats(self,key):
        if key in UPGRADES:
            return [f"LIMIT {UPGRADES[key]['limit']} RANKS",f"INSTALLED THIS RUN {self.game.perks.get(key,0)}"]
        if key.startswith("ship:"):
            ship=SHIPS[key[5:]]
            return [f"DAMAGE: {ship['damage']:g}   RATE: {1/ship['fire_delay']:.2f}/s",f"HP: {ship['max_health']}   ARMOR: {ship['armor']}",f"SPEED: {ship['move_speed']}"]
        if key.startswith("boss:"):
            actor=self.preview(key)
            return [f"HP: {actor.max_hp:,}","ONE PHASE" if actor.rank==1 else "PHASE 2 BELOW 50% HP",
                    f"BASE XP: {actor.definition['xp']:,} (MANY GEMS)","GOLD x2 (20%), PURPLE x10 (2%)"]
        data=ENEMY_TYPES[key[6:]]
        xp=max(1,round(data["xp"]*.55))
        return [f"BASE HP: {data['hp']*20}   SPEED: {data['speed']}",f"BASE CONTACT DMG: {data['damage']}",
                f"XP: {xp}, GOLD {xp*2}, PURPLE {xp*10}","HP, SPEED, DAMAGE & XP SCALE BY SECTION","XP DROP: NORMAL 78%, GOLD 20%, PURPLE 2%"]

    def draw(self,surface):
        surface.fill((7,16,30))
        upgrade=self.game.mode=="upgrade_index"
        label(surface,"UPGRADE INDEX" if upgrade else "ENCOUNTER ARCHIVE",(480,44),CYAN,29)
        if not upgrade:
            for chapter in range(5):
                self.game.button(surface,pygame.Rect(45+chapter*174,82,165,31),f"CHAPTER {chapter+1}",
                                 GOLD if chapter==self.chapter else MUTED,True)
        else:
            label(surface,"Discover a system by installing it during a run",(480,94),MUTED,13)
        keys=self.entries();pages=max(1,math.ceil(len(keys)/8));self.page=max(0,min(self.page,pages-1))
        visible=keys[self.page*8:self.page*8+8]
        if self.selected not in keys or not self.unlocked(self.selected):
            self.selected=next((key for key in visible if self.unlocked(key)),None)
            self.elite_view=False
        for index,key in enumerate(visible):
            rect=self.card(index);available=self.unlocked(key)
            pygame.draw.rect(surface,(19,38,58),rect,border_radius=8)
            pygame.draw.rect(surface,CYAN if key==self.selected else (49,77,98),rect,2,border_radius=8)
            image=pygame.Surface((70,76),pygame.SRCALPHA)
            old_view=self.elite_view;self.elite_view=False
            self.animate(image,key,image.get_rect());self.elite_view=old_view
            if not available:image.set_alpha(35)
            surface.blit(image,rect.topleft)
            wrapped(surface,self.title(key),(rect.x+78,rect.y+12),128,WHITE if available else (68,86,106),11,2)
            label(surface,self.type_name(key),(rect.x+78,rect.bottom-21),GOLD if available else MUTED,9,False)
            if not available:self.lock(surface,(rect.x+35,rect.centery))
        rect=pygame.Rect(522,127,393,430)
        pygame.draw.rect(surface,(14,29,46),rect,border_radius=12)
        if self.selected:
            key=self.selected
            label(surface,self.title(key),(718,151),GOLD,17)
            label(surface,self.type_name(key)+(" (ELITE)" if self.elite_view else ""),(718,176),CYAN,11)
            self.animate(surface,key,pygame.Rect(570,190,296,108))
            if key.startswith("enemy:") and not ENEMY_TYPES[key[6:]].get("miniboss"):
                for index,title in enumerate(("STANDARD","ELITE")):
                    unlocked=index==0 or "elite:"+key[6:] in self.game.profile["discoveries"]
                    self.game.button(surface,pygame.Rect(542+index*180,296,170,25),title if unlocked else "ELITE (LOCKED)",
                                     GOLD if self.elite_view==bool(index) else MUTED,True,unlocked)
            for index,(title,value,fraction) in enumerate(self.metrics(key)):
                stat_tile(surface,pygame.Rect(535+index%2*187,327+index//2*47,179,43),title,value,
                          (196,125,255) if self.elite_view else CYAN,fraction)
            wrapped(surface,self.description(key),(537,515),363,MUTED,10,2)
            if upgrade:
                self.game.icons.draw(surface,"upgrades",key,(715,470),95)
        else:
            self.lock(surface,(718,267))
            wrapped(surface,"Encounter enemies or install upgrades to unlock their files. Locked entries cannot be inspected.",
                    (553,320),330,MUTED,14,6)
        self.game.button(surface,pygame.Rect(45,566,180,36),"BACK",small=True)
        self.game.button(surface,pygame.Rect(300,566,50,36),"<",small=True)
        self.game.button(surface,pygame.Rect(430,566,50,36),">",small=True)
        label(surface,f"{self.page+1}/{pages}",(390,584),GOLD)

    def handle(self,event):
        if event.type==pygame.KEYDOWN and event.key==pygame.K_ESCAPE:
            self.game.change_mode("main_menu")
        elif event.type==pygame.MOUSEWHEEL:
            self.page=max(0,self.page-event.y)
        elif event.type==pygame.MOUSEBUTTONDOWN and event.button==1:
            p=self.game.ui_mouse_position(event.pos)
            if self.game.mode=="codex":
                for chapter in range(5):
                    if pygame.Rect(45+chapter*174,82,165,31).collidepoint(p):
                        self.chapter=chapter;self.page=0;self.selected=None;self.elite_view=False;return True
            if pygame.Rect(45,566,180,36).collidepoint(p):
                self.game.change_mode("main_menu")
            elif pygame.Rect(300,566,50,36).collidepoint(p):self.page=max(0,self.page-1)
            elif pygame.Rect(430,566,50,36).collidepoint(p):self.page+=1
            else:
                for index,key in enumerate(self.entries()[self.page*8:self.page*8+8]):
                    if self.card(index).collidepoint(p) and self.unlocked(key):
                        self.selected=key;self.elite_view=False;return True
                key=self.selected
                if key and key.startswith("enemy:") and not ENEMY_TYPES[key[6:]].get("miniboss"):
                    for index in (0,1):
                        if pygame.Rect(542+index*180,296,170,25).collidepoint(p):
                            if index==0 or "elite:"+key[6:] in self.game.profile["discoveries"]:
                                self.elite_view=bool(index)
        return True

    ATTACK_ROLES = {
        "patrol": "SCOUT PURSUER", "runner": "FAST CHASER", "turret": "HEAVY ARTILLERY",
        "shield": "SHIELD VANGUARD", "repair": "COMBAT MEDIC", "drill": "BEAM DRILLER",
        "crawler": "ROCK STALKER", "bomber": "MINE LAYER", "armor": "ARMORED BRUISER",
        "crystal": "CRYSTAL CANNON", "plasma": "HOMING PLASMA", "lightning": "ARC CONDUCTOR",
        "hunter": "BLINK ASSASSIN", "leech": "ENERGY DRAINER", "splitter": "CELL SPLITTER",
        "heat_beam": "THERMAL BEAM", "magma": "HAZARD BURNER", "radiation": "RADIATION UNIT",
        "charge": "SOLAR CHARGER", "shockwave": "SHOCKWAVE TANK", "gravity": "VOID LANCE",
        "stealth": "CLOAK PREDATOR", "jumper": "RIFT TELEPORTER", "singularity": "VOID SPIRAL",
        "guardian": "AEGIS SENTINEL", "custodian": "MINI BOSS: GUARDIAN",
        "interdictor": "MINI BOSS: INTERDICTOR", "reaver": "MINI BOSS: REAVER",
        "bulwark": "MINI BOSS: BULWARK", "weaver": "MINI BOSS: ION WEAVER",
        "manta": "MINI BOSS: STRIKER", "juggernaut": "MINI BOSS: JUGGERNAUT",
        "harbinger": "MINI BOSS: HARBINGER", "gravity_reaper": "MINI BOSS: REAPER",
        "wraith": "MINI BOSS: WRAITH",
    }

    def intro_role(self, key):
        if key.startswith("mission:"):
            return MISSION_INTROS.get(key[8:], MISSION_INTROS["waves"])["role"]
        if key.startswith("ship:"):
            ship = SHIPS[key[5:]]
            return f"TIER {ship['tier']} WARSHIP  |  {ship['mode'].upper()}"
        if key.startswith("boss:"):
            actor = self.preview(key)
            return f"CHAPTER {actor.chapter + 1} BOSS  |  {CHAPTERS[actor.chapter]['name']}"
        data = ENEMY_TYPES[key[6:]]
        role = self.ATTACK_ROLES.get(data["attack"], "HOSTILE")
        return f"CHAPTER {data['chapter'] + 1}: {CHAPTERS[data['chapter']]['name']}  |  {role}"

    def intro_tiles(self, key):
        if key.startswith("mission:"):
            return MISSION_INTROS.get(key[8:], MISSION_INTROS["waves"])["tiles"]
        if key.startswith("ship:"):
            ship = SHIPS[key[5:]]
            return (
                ("HULL", str(ship["max_health"]), ship["max_health"] / 1400),
                ("ARMOR", str(ship["armor"]), ship["armor"] / 250),
                ("DAMAGE", f"{ship['damage']:g}", ship["damage"] / 150),
                ("SPEED", str(ship["move_speed"]), ship["move_speed"] / 220),
            )
        if key.startswith("boss:"):
            actor = self.preview(key)
            return (
                ("HULL", f"{actor.max_hp:,}", actor.max_hp / 65000),
                ("SPEED", f"{actor.definition['speed']}", actor.definition["speed"] / 250),
                ("PHASES", "1 PHASE" if actor.rank == 1 else "2 PHASES", 0.5 if actor.rank == 1 else 1.0),
                ("SKILLS", str(len(actor.definition["skills"])), len(actor.definition["skills"]) / 5),
            )
        data = ENEMY_TYPES[key[6:]]
        stats = enemy_stats(key[6:], data["chapter"], 1, False)
        return (
            ("BASE HP", f"{round(stats['hp']):,}", min(1.0, stats["hp"] / 1400)),
            ("SPEED", f"{stats['speed']:.0f}", min(1.0, stats["speed"] / 240)),
            ("DAMAGE", f"{stats['damage']:.0f}", min(1.0, stats["damage"] / 60)),
            ("RANGE", f"{data['range']:g}", min(1.0, data["range"] / 500)),
        )

    def draw_intro(self,surface):
        if not self.game.intro_queue:
            return
        key=self.game.intro_queue[0]
        remaining=len(self.game.intro_queue)
        accent=(MISSION_INTROS.get(key[8:], MISSION_INTROS["waves"])["color"] if key.startswith("mission:") else
                SHIPS[key[5:]]["color"] if key.startswith("ship:") else
                self.preview(key).color if key.startswith("boss:") else
                ENEMY_TYPES[key[6:]]["color"])
        panel=pygame.Rect(100,72,760,486)
        pygame.draw.rect(surface,(9,21,38),panel,border_radius=18)
        pygame.draw.rect(surface,accent,panel,2,border_radius=18)
        # Top classification header bar
        header_tag=("MISSION BRIEFING" if key.startswith("mission:") else
                    "NEW WARSHIP DEPLOYED" if key.startswith("ship:") else
                    "BOSS INTEL" if key.startswith("boss:") else "NEW HOSTILE CONTACT")
        label(surface,header_tag,(panel.x+24,panel.y+22),CYAN,13,False)
        if remaining>1:
            badge=pygame.Rect(panel.right-122,panel.y+15,98,24)
            pygame.draw.rect(surface,(24,42,64),badge,border_radius=6)
            pygame.draw.rect(surface,GOLD,badge,1,border_radius=6)
            label(surface,f"{remaining} NEW",badge.center,GOLD,11)
        label(surface,self.title(key),(panel.centerx,panel.y+58),accent,29)
        label(surface,self.intro_role(key),(panel.centerx,panel.y+88),GOLD,12)

        # Left animated showcase frame with tactical radar grid & scanline
        preview_rect=pygame.Rect(panel.x+24,panel.y+112,282,280)
        pygame.draw.rect(surface,(6,16,30),preview_rect,border_radius=12)
        pygame.draw.rect(surface,(44,78,104),preview_rect,1,border_radius=12)
        cx,cy=preview_rect.center
        for rad in (52,92):
            pygame.draw.circle(surface,(20,44,64),(cx,cy),rad,1)
        pygame.draw.line(surface,(20,44,64),(preview_rect.x+16,cy),(preview_rect.right-16,cy),1)
        pygame.draw.line(surface,(20,44,64),(cx,preview_rect.y+16),(cx,preview_rect.bottom-16),1)
        scan_y=preview_rect.y+14+int((self.game.menu_time*95)%(preview_rect.height-28))
        pygame.draw.line(surface,(*accent,110),(preview_rect.x+8,scan_y),(preview_rect.right-8,scan_y),1)
        self.animate(surface,key,preview_rect.inflate(-16,-16))

        # Right column: 2x2 stat tiles + Tactical Characteristics dossier box
        right_x=preview_rect.right+20
        right_w=panel.right-right_x-24
        tile_w=(right_w-12)//2
        for idx,(tname,tval,tfrac) in enumerate(self.intro_tiles(key)):
            tx=right_x+(idx%2)*(tile_w+12)
            ty=preview_rect.y+(idx//2)*58
            stat_tile(surface,pygame.Rect(tx,ty,tile_w,50),tname,tval,accent,tfrac)

        trait_rect=pygame.Rect(right_x,preview_rect.y+122,right_w,158)
        pygame.draw.rect(surface,(12,28,46),trait_rect,border_radius=10)
        pygame.draw.rect(surface,(46,80,104),trait_rect,1,border_radius=10)
        pygame.draw.rect(surface,accent,(trait_rect.x,trait_rect.y+10,4,trait_rect.height-20),border_radius=2)
        label(surface,"CHARACTERISTICS",(trait_rect.x+16,trait_rect.y+12),CYAN,12,False)
        wrapped(surface,self.description(key),(trait_rect.x+16,trait_rect.y+36),trait_rect.width-28,WHITE,13,6)

        # Bottom action buttons
        btn_label="NEXT" if remaining>1 else "GOT IT"
        self.game.button(surface,pygame.Rect(354,494,252,44),btn_label,GOLD)
        if remaining>1:
            self.game.button(surface,pygame.Rect(624,499,116,34),"SKIP ALL",CYAN,True)

    TREE_BRANCHES = (
        ("raptor", ("tempest", "prism")),
        ("bulwark", ("titan", "lance")),
        ("specter", ("hydra", "nova")),
        ("vanguard", ("reaper", "aegis")),
    )

    @classmethod
    def workshop_tree_rects(cls):
        """Tree node layout: Tier 0 (left) -> Tier 1 (middle) -> Tier 2 (right)."""
        rects = {"falcon": pygame.Rect(42, 290, 128, 66)}
        for b_idx, (tier1, children) in enumerate(cls.TREE_BRANCHES):
            base_y = 128 + b_idx * 104
            rects[tier1] = pygame.Rect(216, base_y + 18, 146, 56)
            for c_idx, child in enumerate(children):
                rects[child] = pygame.Rect(410, base_y + c_idx * 48, 194, 42)
        return rects

    def draw_workshop(self,surface):
        game=self.game
        pygame.draw.rect(surface,(9,22,39),(23,22,914,596),border_radius=17)
        label(surface,"SHIP WORKSHOP",(480,50),CYAN,30)
        label(surface,f"SECURED CREDITS: {game.profile['parts']:,} - PARTS UNLOCK AND TUNE YOUR HULLS",(480,82),GOLD,12)
        rects = self.workshop_tree_rects()
        crafted = set(game.profile["crafted"])
        for tx, title in ((106, "TIER 0"), (289, "TIER 1"), (507, "TIER 2")):
            label(surface, title, (tx, 110), MUTED, 11)
        root_r = rects["falcon"]
        trunk_x = (root_r.right + rects["raptor"].left) // 2
        for tier1, children in self.TREE_BRANCHES:
            t1_r = rects[tier1]
            t1_unlocked = tier1 in crafted
            line_col = SHIPS[tier1]["color"] if t1_unlocked else (44, 68, 90)
            pygame.draw.lines(surface, line_col, False, [
                (root_r.right, root_r.centery), (trunk_x, root_r.centery),
                (trunk_x, t1_r.centery), (t1_r.left, t1_r.centery)], 2)
            branch_x = (t1_r.right + rects[children[0]].left) // 2
            for child in children:
                c_r = rects[child]
                c_unlocked = child in crafted
                c_col = SHIPS[child]["color"] if c_unlocked else (70, 108, 132) if t1_unlocked else (38, 58, 78)
                pygame.draw.lines(surface, c_col, False, [
                    (t1_r.right, t1_r.centery), (branch_x, t1_r.centery),
                    (branch_x, c_r.centery), (c_r.left, c_r.centery)], 2)
        for key, rect in rects.items():
            ship = SHIPS[key]
            unlocked = key in crafted
            selected = key == game.workshop_selected
            parent = PARENTS.get(key)
            parent_locked = bool(parent and parent not in crafted)
            bg = (24, 48, 72) if selected else (14, 30, 48) if unlocked else (10, 21, 35)
            border = WHITE if selected else ship["color"] if unlocked else (48, 72, 94)
            pygame.draw.rect(surface, bg, rect, border_radius=7)
            pygame.draw.rect(surface, border, rect, 2 if selected else 1, border_radius=7)
            tier = ship["tier"]
            if tier == 2:
                icon_w = 42
                preview = pygame.Surface((icon_w, rect.height), pygame.SRCALPHA)
                draw_ship(preview, (icon_w / 2, rect.height / 2), key, -math.pi / 2 + math.sin(game.menu_time) * .12, .42, game.menu_time, unlocked)
                if not unlocked:
                    preview.set_alpha(65)
                surface.blit(preview, rect.topleft)
                label(surface, ship["name"], (rect.x + 46, rect.y + 8), ship["color"] if unlocked else MUTED, 11, False)
                status_txt = "UNLOCKED" if unlocked else ("PREREQ" if parent_locked else "LOCKED")
                status_col = CYAN if unlocked else ((255, 132, 120) if parent_locked else MUTED)
                label(surface, status_txt, (rect.x + 46, rect.y + 24), status_col, 9, False)
            else:
                icon_w = 46
                preview = pygame.Surface((icon_w, rect.height), pygame.SRCALPHA)
                draw_ship(preview, (icon_w / 2, rect.height / 2), key, -math.pi / 2 + math.sin(game.menu_time) * .14, .48, game.menu_time, unlocked)
                if not unlocked:
                    preview.set_alpha(65)
                surface.blit(preview, rect.topleft)
                label(surface, ship["name"], (rect.x + 48, rect.y + 13), ship["color"] if unlocked else MUTED, 11, False)
                label(surface, "UNLOCKED" if unlocked else "LOCKED", (rect.x + 48, rect.y + 33), CYAN if unlocked else MUTED, 9, False)
        key=game.workshop_selected
        ship=SHIPS[key]
        unlocked=key in crafted
        parent=PARENTS.get(key)
        parent_locked=bool(not unlocked and parent and parent not in crafted)
        pygame.draw.rect(surface,(14,31,48),(623,114,290,482),border_radius=12)
        label(surface,ship["name"],(768,138),ship["color"],19)
        self.animate(surface,"ship:"+key,pygame.Rect(651,150,235,108))
        label(surface,f"DMG: {game.hull_stat('damage',key):.1f}   RATE: {1/game.hull_stat('fire_delay',key):.2f}/s",(768,264),WHITE,12)
        label(surface,f"HP: {game.hull_stat('max_health',key)}   ARMOR: {game.hull_stat('armor',key)}",(768,282),WHITE,12)
        label(surface,f"SPEED: {game.hull_stat('move_speed',key):.0f}   CRIT: {game.hull_stat('crit_chance',key)*100:.1f}% ({game.hull_stat('crit_damage',key)*100:.0f}%)",(768,299),WHITE,11)
        from game.systems.heavy_weapons import HEAVY_SPECS
        heavy=HEAVY_SPECS[key]
        cost_txt=f"{heavy['cost']}+ EN" if key=="lance" else f"{heavy['cost']} EN"
        label(surface,f"RMB: {heavy['name']} ({cost_txt}, {heavy['cooldown']:g}s)",(768,316),GOLD,10)
        ranks=tuning_ranks(ship,game.profile["tuning"].get(key,{}))
        limit=tuning_limit(ship)
        if key=="falcon":
            label(surface,"STARTER HULL (UNLOCKED)",(768,382),CYAN,12)
        cheat_free = bool(getattr(game, "cheat_enabled", False))
        for index,kind in enumerate(PART_TYPES if key!="falcon" else ()):
            x=674+index*94
            part=f"{key}:{kind}"
            amount=game.profile["components"].get(part,0)
            rank=ranks.get(kind,0)
            need=rank+1 if unlocked else 1
            game.icons.draw(surface,"components",part,(x,356),54)
            label(surface,{"chassis":"HULL","weapon":"WEAPON","core":"CORE"}[kind],(x,390),TUNING[kind]["color"],11)
            maxed=unlocked and rank>=limit
            label(surface,str(amount) if maxed else f"{amount}/{need}",(x,409),CYAN if cheat_free or maxed or amount>=need else (255,140,133),14)
            label(surface,(f"MAX {limit}" if rank>=limit else f"RANK {rank}/{limit}" if unlocked else f"MISSING {max(0,1-amount)}"),(x,427),MUTED,10)
            if unlocked and key!="falcon":
                game.button(surface,pygame.Rect(x-41,442,83,26),"UPGRADE",TUNING[kind]["color"],True,
                            enabled=(cheat_free or amount>=need) and rank<limit)
        if cheat_free and key != "falcon":
            label(surface, "CHEAT ACTIVE: FREE UNLOCK & UPGRADE", (768, 486), GOLD, 10)
        elif parent_locked:
            label(surface, f"Need {SHIPS[parent]['name']} to unlock", (768, 486), (255, 130, 120), 12)
        elif unlocked and key != "falcon":
            label(surface, "PART COST = NEXT RANK", (768, 486), GOLD, 11)
        if not unlocked:
            game.button(surface, pygame.Rect(634, 504, 146, 36), "UNLOCK", GOLD, True, enabled=cheat_free or not parent_locked)
            game.button(surface, pygame.Rect(788, 504, 114, 36), "TRIAL", CYAN, True)
        else:
            game.button(surface, pygame.Rect(686, 504, 164, 36), "TRIAL", CYAN, True)
        wrapped(surface,"Hull: HP & armor. Weapon: damage & crit dmg. Core: speed, crit & energy regen.",(638,548),262,MUTED,10,3)
        game.button(surface,pygame.Rect(42,564,170,34),"BACK",small=True)
        wrapped(surface,game.workshop_status or "Follow the evolution branches to unlock ships. Use TRIAL to test any ship.",(226,556),384,GOLD,11,3)

    def handle_workshop(self,event):
        game=self.game
        if event.type==pygame.KEYDOWN and event.key==pygame.K_ESCAPE:
            game.change_mode("main_menu")
            return True
        if event.type==pygame.MOUSEBUTTONDOWN and event.button==1:
            p=game.ui_mouse_position(event.pos)
            for key,rect in self.workshop_tree_rects().items():
                if rect.collidepoint(p):
                    game.workshop_selected=key
                    game.workshop_status=game.profile_error
                    game.audio.play("ui")
                    return True
            if pygame.Rect(42,564,170,34).collidepoint(p):
                game.change_mode("main_menu")
                return True
            key=game.workshop_selected
            unlocked=key in game.profile["crafted"]
            if not unlocked:
                if pygame.Rect(634,504,146,36).collidepoint(p):
                    game.craft_ship(key)
                    return True
                if pygame.Rect(788,504,114,36).collidepoint(p):
                    game.start_trial(key)
                    return True
            else:
                if pygame.Rect(686,504,164,36).collidepoint(p):
                    game.start_trial(key)
                    return True
                for index,kind in enumerate(PART_TYPES):
                    if pygame.Rect(633+index*94,442,83,26).collidepoint(p):
                        game.tune_ship(key,kind)
                        return True
        return True
