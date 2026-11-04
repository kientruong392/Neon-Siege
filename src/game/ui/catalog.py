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

V=pygame.Vector2
CYAN=(95,233,243)
WHITE=(231,247,255)
GOLD=(255,221,108)
MUTED=(130,158,185)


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
        pool=set(kind for stage in LEVELS[self.chapter*10:self.chapter*10+10] for kind in stage.pool)
        return ["enemy:"+key for key,data in ENEMY_TYPES.items() if key in pool and not data.get("miniboss")]+[
                "enemy:"+key for key in MINIBOSS_TYPES[self.chapter]]+[f"boss:{self.chapter}"]

    def unlocked(self,key):
        token="upgrade:"+key if key in UPGRADES else key
        return token in self.game.profile["discoveries"] or key in UPGRADES and self.game.perks.get(key,0)>0

    @staticmethod
    def type_name(key):
        if key in UPGRADES:return "SYSTEM UPGRADE"
        if key.startswith("boss:"):return "CHAPTER BOSS"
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
            actor=self.preview(key);xp=1800+int(key[5:])*1200
            return [("HULL",f"{actor.max_hp:,}",actor.max_hp/50000),("PHASE 2","50% HP",.5),
                    ("CONTACT DMG",f"{35*(1+int(key[5:])*10*.025):.1f}",.6),
                    ("BASE XP",str(xp),xp/10000),("GOLD XP / 20%",str(xp*2),.2),("PURPLE XP / 2%",str(xp*10),.02),
                    ("SHOT DAMAGE",f"{16*(1+int(key[5:])*10*.018):.1f}",.5),("PATTERNS",str(len(actor.pattern)),1)]
        data=ENEMY_TYPES[key[6:]];stage_index=self.chapter*10+(5 if self.elite_view else 0)
        factor=2.7 if self.elite_view else 1
        hp=round(data["hp"]*20*(1+stage_index*.045)*factor)
        xp=max(1,round(data["xp"]*.55*(1+stage_index*.025)))*(3 if self.elite_view else 1)
        dmg=(28 if key[6:] in ("tank","charger") else 20)*(1+stage_index*.025)*(1.5 if self.elite_view else 1)
        speed=data["speed"]*(1+stage_index*.004)*(1.15 if self.elite_view else 1)
        return [("HULL",f"{hp:,}",hp/2000),("SPEED",f"{speed:.0f}",speed/300),("CONTACT DMG",f"{dmg:.1f}",dmg/100),
                ("BASE XP",str(xp),xp/1500),("GOLD XP / 20%",str(xp*2),.2),("PURPLE XP / 2%",str(xp*10),.02),
                ("SHOT DAMAGE",f"{16*(1+stage_index*.018)*(1.5 if self.elite_view else 1):.1f}" if data.get("attack") or key[6:] in ("gunner","warden") else "NONE",.5),
                ("ATTACK PERIOD",("2.2s" if data.get("miniboss") else "3.0s") if data.get("attack") else "2.4s" if key[6:]=="gunner" else "3.5s" if key[6:]=="warden" else "CONTACT",.5)]

    def preview(self,key):
        if key not in self.previews:
            state=random.getstate()
            try:
                if key.startswith("boss:"):
                    actor=Boss(int(key[5:]))
                else:
                    kind=key[6:]
                    actor=Enemy(kind=kind,chapter=int(kind.split("_")[1]) if kind.startswith("mini_") else 0,position=V())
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
                actor.phase2=int(t/8)%2==1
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
        if key in UPGRADES:
            return UPGRADES[key]["name"]
        if key.startswith("ship:"):
            return SHIPS[key[5:]]["name"]
        if key.startswith("boss:"):
            return CHAPTERS[int(key[5:])]["boss"]
        return ENEMY_TYPES[key[6:]]["name"]

    def description(self,key):
        if key in UPGRADES:
            return UPGRADES[key]["text"]+f" Maximum rank: {UPGRADES[key]['limit']}."
        if key.startswith("ship:"):
            return SHIPS[key[5:]]["description"]
        if key.startswith("boss:"):
            chapter=int(key[5:])
            return ("Chapter boss. Two phases; summons limited reinforcement waves. "
                    +" / ".join(SKILL_NAMES.get(x,x) for x in CHAPTERS[chapter]["skills"]))
        return " ".join(ENEMY_TYPES[key[6:]]["intel"])

    def stats(self,key):
        if key in UPGRADES:
            return [f"LIMIT {UPGRADES[key]['limit']} RANKS",f"INSTALLED THIS RUN {self.game.perks.get(key,0)}"]
        if key.startswith("ship:"):
            ship=SHIPS[key[5:]]
            return [f"DAMAGE {ship['damage']:g} / RATE {1/ship['fire_delay']:.2f}/s",f"HP {ship['max_health']} / ARMOR {ship['armor']}",f"SPEED {ship['move_speed']}"]
        if key.startswith("boss:"):
            chapter=int(key[5:]); actor=self.preview(key)
            base=1800+chapter*1200
            return [f"HP {actor.max_hp:,}","PHASE 2 BELOW 50% HP",f"BASE XP {base:,} / MANY GEMS","GOLD x2 (20%) / PURPLE x10 (2%)"]
        data=ENEMY_TYPES[key[6:]]
        xp=max(1,round(data["xp"]*.55))
        return [f"BASE HP {data['hp']*20} / SPEED {data['speed']}",f"BASE CONTACT DMG {28 if key[6:] in ('tank','charger') else 20}",
                f"BASE XP {xp} / GOLD {xp*2} / PURPLE {xp*10}","HP, SPEED, DAMAGE & XP SCALE BY SECTION","XP DROP: NORMAL 78% / GOLD 20% / PURPLE 2%"]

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
            label(surface,self.type_name(key)+(" / ELITE" if self.elite_view else ""),(718,176),CYAN,11)
            self.animate(surface,key,pygame.Rect(570,190,296,108))
            if key.startswith("enemy:") and not ENEMY_TYPES[key[6:]].get("miniboss"):
                for index,title in enumerate(("STANDARD","ELITE")):
                    unlocked=index==0 or "elite:"+key[6:] in self.game.profile["discoveries"]
                    self.game.button(surface,pygame.Rect(542+index*180,296,170,25),title if unlocked else "ELITE / LOCKED",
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
        self.game.button(surface,pygame.Rect(45,566,180,36),"BACK / ESC",small=True)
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

    def draw_intro(self,surface):
        if not self.game.intro_queue:
            return
        key=self.game.intro_queue[0]
        panel=pygame.Rect(170,75,620,495)
        pygame.draw.rect(surface,(9,22,40),panel,border_radius=18)
        pygame.draw.rect(surface,CYAN,panel,2,border_radius=18)
        label(surface,"NEW WARSHIP" if key.startswith("ship:") else "NEW HOSTILE CONTACT",(480,110),CYAN,19)
        label(surface,self.title(key),(480,145),GOLD,25)
        self.animate(surface,key,pygame.Rect(345,170,270,170))
        wrapped(surface,self.description(key),(210,354),540,WHITE,15,4)
        stats=self.stats(key)
        if stats:
            label(surface,stats[0],(480,445),MUTED,13)
        self.game.button(surface,pygame.Rect(354,494,252,44),"GOT IT",GOLD)

    def draw_workshop(self,surface):
        game=self.game
        pygame.draw.rect(surface,(9,22,39),(23,22,914,596),border_radius=17)
        label(surface,"SHIP WORKSHOP",(480,55),CYAN,31)
        label(surface,f"SECURED CREDITS {game.profile['parts']} / PARTS UNLOCK AND TUNE YOUR HULLS",(480,96),GOLD,12)
        for index,(key,ship) in enumerate(SHIPS.items()):
            rect=game.workshop_card(index)
            unlocked=key in game.profile["crafted"]
            pygame.draw.rect(surface,(23,43,62) if key==game.workshop_selected else (12,25,40),rect,border_radius=7)
            pygame.draw.rect(surface,CYAN if key==game.workshop_selected else (48,72,94),rect,2,border_radius=7)
            preview=pygame.Surface((rect.width,56),pygame.SRCALPHA)
            draw_ship(preview,(rect.width/2,29),key,-math.pi/2+math.sin(game.menu_time)*.15,.57,game.menu_time,unlocked)
            if not unlocked:
                preview.set_alpha(62)
            surface.blit(preview,rect.topleft)
            if not unlocked:
                pygame.draw.rect(surface,MUTED,(rect.centerx-6,rect.y+20,12,11),2,border_radius=2)
                pygame.draw.arc(surface,MUTED,(rect.centerx-4,rect.y+13,8,12),0,math.pi,2)
            label(surface,ship["name"],(rect.centerx,rect.y+59),ship["color"] if unlocked else MUTED,11)
            label(surface,"UNLOCKED" if unlocked else "LOCKED",(rect.centerx,rect.y+74),CYAN if unlocked else MUTED,10)
        key=game.workshop_selected
        ship=SHIPS[key]
        unlocked=key in game.profile["crafted"]
        pygame.draw.rect(surface,(14,31,48),(623,120,290,474),border_radius=12)
        label(surface,ship["name"],(768,146),ship["color"],19)
        self.animate(surface,"ship:"+key,pygame.Rect(651,158,235,114))
        label(surface,f"DMG {game.hull_stat('damage',key):.1f} / RATE {1/game.hull_stat('fire_delay',key):.2f}/s",(768,280),WHITE,12)
        label(surface,f"HP {game.hull_stat('max_health',key)} / ARMOR {game.hull_stat('armor',key)}",(768,301),WHITE,12)
        label(surface,f"SPEED {game.hull_stat('move_speed',key):.0f}",(768,322),WHITE,12)
        ranks=tuning_ranks(ship,game.profile["tuning"].get(key,{}))
        limit=tuning_limit(ship)
        if key=="falcon":
            label(surface,"STARTER HULL / NO PARTS REQUIRED",(768,395),CYAN,12)
        for index,kind in enumerate(PART_TYPES if key!="falcon" else ()):
            x=674+index*94
            part=f"{key}:{kind}"
            amount=game.profile["components"].get(part,0)
            rank=ranks.get(kind,0)
            need=rank+1 if unlocked else 1
            game.icons.draw(surface,"components",part,(x,371),57)
            label(surface,{"chassis":"HULL","weapon":"WEAPON","core":"CORE"}[kind],(x,407),TUNING[kind]["color"],11)
            maxed=unlocked and rank>=limit
            label(surface,str(amount) if maxed else f"{amount}/{need}",(x,426),CYAN if maxed or amount>=need else (255,140,133),15)
            label(surface,(f"MAX {limit}" if rank>=limit else f"RANK {rank}/{limit}" if unlocked else f"MISSING {max(0,1-amount)}"),(x,446),MUTED,10)
            if unlocked and key!="falcon":
                game.button(surface,pygame.Rect(x-41,463,83,28),"TUNE +",TUNING[kind]["color"],True,
                            enabled=amount>=need and rank<limit)
        if not unlocked:
            game.button(surface,pygame.Rect(644,507,244,36),"UNLOCK / USE 3 PARTS",GOLD,True)
        else:
            label(surface,"PART COST = NEXT RANK",(768,516),GOLD,11)
        wrapped(surface,"Hull: HP/armor. Weapon: damage/rate. Core: speed/energy regen.",(640,550),260,MUTED,11,3)
        game.button(surface,pygame.Rect(52,564,190,34),"BACK / ESC",small=True)
        wrapped(surface,game.workshop_status or "Secure NPC parts by retreating. Permanent tuning: tier 1 max 10, tier 2 max 20 per component.",(261,550),340,GOLD,12,4)

    def handle_workshop(self,event):
        game=self.game
        if event.type==pygame.KEYDOWN and event.key==pygame.K_ESCAPE:
            game.change_mode("main_menu")
        if event.type==pygame.MOUSEBUTTONDOWN and event.button==1:
            p=game.ui_mouse_position(event.pos)
            for index,key in enumerate(SHIPS):
                if game.workshop_card(index).collidepoint(p):
                    game.workshop_selected=key
                    return True
            if pygame.Rect(52,564,190,34).collidepoint(p):
                game.change_mode("main_menu")
            elif pygame.Rect(644,507,244,36).collidepoint(p):
                game.craft_ship(game.workshop_selected)
            else:
                for index,kind in enumerate(PART_TYPES):
                    if pygame.Rect(633+index*94,463,83,28).collidepoint(p):
                        game.tune_ship(game.workshop_selected,kind)
        return True
