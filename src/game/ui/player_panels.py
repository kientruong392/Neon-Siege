"""Live pilot sheet, shortcut guide and paged debug stat controls."""
import math
import pygame
from game.entities.content import label, wrapped, level_scale, font as content_font
from game.entities.ships import SHIPS, draw_ship
from game.systems.progression import UPGRADES, MAX_LEVEL

V=pygame.Vector2
CYAN=(95,231,245)
GOLD=(255,220,104)
WHITE=(230,245,255)
MUTED=(133,160,185)
# Minimum, maximum, +/- increment, display label. Shared with save validation.
STAT_LIMITS={
    "damage":(.1,100000,5,"DAMAGE"), "rate":(.1,60,1,"FIRE RATE (PER SEC)"),
    "crit_chance":(0,100,5,"CRIT CHANCE (%)"), "crit_damage":(100,500,25,"CRIT DAMAGE (%)"),
    "health":(1,100000,100,"MAX HP"),
    "armor_cap":(0,2000,25,"ARMOR CAPACITY"),
    "energy":(0,1000,10,"ENERGY"), "speed":(10,1200,10,"FLIGHT SPEED"),
    "magnet":(10,600,10,"XP PICKUP RANGE"), "regen":(0,200,1,"HP REGEN (PER SEC)"),
    "energy_regen":(0,100,1,"ENERGY REGEN (PER SEC)"), "max_shield":(0,12,1,"SHIELD CAPACITY"),
    "shield":(0,12,1,"SHIELD CHARGES"), "lives":(1,9,1,"LIVES"),
    "level":(1,25,1,"EXP LEVEL"), "xp":(0,1000000,100,"CURRENT XP"),
    "credits":(0,100000000,100,"CREDITS"),
    "energy_cap":(25,1000,25,"ENERGY CAPACITY"),
    "shield_recharge":(.2,60,1,"SHIELD RECHARGE (SEC)"),
    "lifesteal":(0,50,1,"HP PER KILL"),
    "damage_buff":(0,50,5,"DAMAGE BUFF (SEC)"), "rapid_buff":(0,50,5,"FIRE RATE BUFF (SEC)"),
    "speed_buff":(0,50,5,"SPEED BUFF (SEC)"), "phase_buff":(0,50,2,"INVULNERABILITY (SEC)"),
}


def stat_tile(surface,rect,title,value,color=CYAN,fraction=1):
    pygame.draw.rect(surface,(18,37,57),rect,border_radius=7)
    pygame.draw.rect(surface,(47,79,101),rect,1,border_radius=7)
    # Geometric icon and a colored meter make comparisons legible at a glance.
    p=V(rect.x+15,rect.y+16)
    pygame.draw.polygon(surface,color,[p+V(0,-6),p+V(6,0),p+V(0,6),p-V(6,0)],2)
    label(surface,title,(rect.x+28,rect.y+(6 if rect.height<50 else 10)),MUTED,9 if rect.height<50 else 10,False)
    label(surface,value,(rect.x+12,rect.y+(20 if rect.height<50 else 29)),WHITE,14 if rect.height<50 else 16,False)
    width=max(0,round((rect.width-24)*max(0,min(1,fraction))))
    pygame.draw.rect(surface,(32,57,76),(rect.x+12,rect.bottom-7,rect.width-24,3))
    if width:pygame.draw.rect(surface,color,(rect.x+12,rect.bottom-7,width,3))


class PilotPanels:
    def __init__(self,game):
        self.game=game
        self.page=0
        self.upgrades_page=0
        self.cheat_upgrades_page=0

    def value(self,name):
        g=self.game
        direct={"hp":g.health,"armor":g.armor,"energy":g.energy,"lives":g.lives,
                "level":g.level,"xp":g.xp,"credits":g.wallet(),"shield":g.shield,
                "health":g.max_health,"damage":g.weapon_damage(),"rate":1/g.weapon_delay(),
                "crit_chance":round(g.crit_chance()*100,1),"crit_damage":round(g.crit_damage()*100,1),
                "armor_cap":g.armor_value(),"speed":g.move_speed(),"magnet":g.pickup_radius(),
                "regen":g.hp_regen(),"energy_regen":g.energy_recovery_rate(),
                "max_shield":g.max_shield,"energy_cap":g.energy_capacity(),
                "shield_recharge":g.stat_override("shield_recharge",SHIPS[g.ship_id].get("shield_recharge",9)),
                "lifesteal":g.stat_override("lifesteal",.4*g.perks.get("lifesteal",0))}
        if name.endswith("_buff"):
            return g.buffs[{"damage_buff":"damage","rapid_buff":"rapid","speed_buff":"speed","phase_buff":"invulnerable"}[name]]
        if name=="damage":return g.cheat_damage or g.hull_stat("damage")
        if name=="rate":return g.cheat_rate or 1/g.hull_stat("fire_delay")
        return direct[name]

    def apply(self,name,value):
        g=self.game
        lo,hi,_,_=STAT_LIMITS[name]
        value=max(lo,min(hi,value))
        if name in ("damage","rate","health"):
            setattr(g,"cheat_"+name,value)
            if name=="health":g.sync_health(heal=True)
        elif name=="hp":g.health=min(g.max_health,value)
        elif name=="armor":g.armor=min(g.armor_value(),value)
        elif name=="energy":g.energy=min(g.energy_capacity(),value);g.energy_lock=g.energy<25
        elif name in ("shield","lives","level","xp"):
            value=int(value)
            if name=="shield":value=min(g.max_shield,value)
            setattr(g,name,value)
            if name=="level":
                old_max=g.max_health
                old_armor=g.armor_value()
                g.xp_needed=g.xp_for_level(value);g.xp=0
                g.sync_health(heal=False)
                if g.max_health>old_max:g.health=min(g.max_health,g.health+(g.max_health-old_max))
                g.armor=min(g.armor_value(),g.armor+max(0,g.armor_value()-old_armor))
        elif name=="credits":
            difference=int(value)-g.wallet()
            if difference>=0:
                g.currency=min(100000000,g.currency+difference)
                if difference:g.combat_text(g.player,f"+{difference} CREDIT",GOLD)
            else:g.spend_credits(-difference)
        elif name.endswith("_buff"):
            g.buffs[{"damage_buff":"damage","rapid_buff":"rapid","speed_buff":"speed","phase_buff":"invulnerable"}[name]]=value
        else:
            g.extra["cheats"][name]=int(value) if name=="max_shield" else value
            if name=="max_shield":g.max_shield=int(value);g.shield=min(g.shield,g.max_shield)
            if name=="armor_cap":g.armor=min(g.armor,value)
            if name=="energy_cap":g.energy=min(g.energy,value)
        g.cheat_status=f"{STAT_LIMITS[name][3]} UPDATED."

    @staticmethod
    def field(index):
        return pygame.Rect(227+index%2*420,221+index//2*64,162,31)

    def keys(self):
        return list(STAT_LIMITS)[self.page*8:self.page*8+8]

    def draw_stats(self,surface):
        g=self.game
        pages=math.ceil(len(STAT_LIMITS)/8)
        label(surface,f"PLAYER STATS {self.page+1}/{pages}",(480,181),CYAN,15)
        for rect,text in ((pygame.Rect(91,169,43,27),"<"),(pygame.Rect(825,169,43,27),">")):
            g.button(surface,rect,text,small=True)
        for index,name in enumerate(self.keys()):
            r=self.field(index)
            label(surface,STAT_LIMITS[name][3],(r.x-143,r.y-17),MUTED,11,False)
            g.button(surface,pygame.Rect(r.x-42,r.y,32,31),"-",small=True)
            g.button(surface,pygame.Rect(r.right+10,r.y,32,31),"+",small=True)
            pygame.draw.rect(surface,(5,15,28),r,border_radius=5)
            pygame.draw.rect(surface,GOLD if g.cheat_focus==name else CYAN,r,1,border_radius=5)
            label(surface,g.cheat_input+"|" if g.cheat_focus==name else f"{self.value(name):g}",r.center,WHITE,15)
        for index,(text,color) in enumerate((("SPAWN RIFT",CYAN),("+1000 CREDITS",GOLD),
                                          ("+1 LEVEL",(110,245,165)),
                                          ("GOD: "+("ON" if g.god_mode else "OFF"),GOLD),("RESET CHAR",(255,108,136)))):
            g.button(surface,pygame.Rect(65+index*168,500,158,33),text,color,True)

    def cheat_level_up(self):
        g=self.game
        if g.level>=MAX_LEVEL:
            g.cheat_status=f"ALREADY AT MAX LEVEL ({MAX_LEVEL})."
            return
        self.apply("level",g.level+1)
        g.cheat_status=f"LEVELED UP TO LV {g.level}."
        g.audio.play("level")

    def reset_character(self):
        g=self.game
        g.level=1
        g.xp=0
        g.xp_needed=g.xp_for_level(1)
        g.perks.clear()
        g.perk_choices.clear()
        for k in list(g.buffs):
            g.buffs[k]=0.0
        if hasattr(g,"buff_tiers"):
            for k in list(g.buff_tiers):
                g.buff_tiers[k]=0
        g.extra["serums"].clear()
        g.extra["cheats"].clear()
        g.cheat_damage=g.cheat_rate=g.cheat_health=0.0
        g.god_mode=False
        g.lives=3
        g.sync_health(heal=True)
        g.armor=float(g.armor_value())
        g.max_shield=SHIPS[g.ship_id].get("max_shield",0)
        g.shield=g.max_shield
        g.energy=float(g.energy_capacity())
        g.energy_lock=False
        g.heavy_cd=0.0
        g.reaper_demon_time=0.0
        g.aegis_haste_time=0.0
        g.player_burn_time=0.0
        g.player_burn_stacks=0
        g.cheat_reset_confirm=False
        g.cheat_status="CHARACTER RESET TO LV 1 (ALL UPGRADES & OVERRIDES CLEARED)."
        g.audio.play("ui")

    def set_upgrade_rank(self,key,rank):
        g=self.game
        limit=UPGRADES[key]["limit"]
        rank=max(0,min(limit,int(rank)))
        if rank<=0:
            g.perks.pop(key,None)
        else:
            g.perks[key]=rank
        g.sync_health(heal=True)
        g.armor=min(g.armor,g.armor_value())
        g.max_shield=SHIPS[g.ship_id].get("max_shield",0)+g.perks.get("shield",0)
        if "max_shield" in g.extra["cheats"]:
            g.max_shield=int(g.extra["cheats"]["max_shield"])
        g.shield=min(g.shield,g.max_shield)
        g.energy=min(g.energy,g.energy_capacity())
        g.cheat_status=f"{UPGRADES[key]['name']}: RANK {rank}/{limit}"
        g.audio.play("ui")

    def draw_upgrades_cheat(self,surface):
        g=self.game
        keys=list(UPGRADES)
        pages=max(1,math.ceil(len(keys)/8))
        self.cheat_upgrades_page=max(0,min(pages-1,self.cheat_upgrades_page))
        label(surface,f"SYSTEM UPGRADES {self.cheat_upgrades_page+1}/{pages}",(480,181),CYAN,15)
        for rect,text in ((pygame.Rect(91,169,43,27),"<"),(pygame.Rect(825,169,43,27),">")):
            g.button(surface,rect,text,small=True)
        visible=keys[self.cheat_upgrades_page*8:self.cheat_upgrades_page*8+8]
        for idx,key in enumerate(visible):
            perk=UPGRADES[key]
            rank=g.perks.get(key,0)
            limit=perk["limit"]
            col=perk["color"]
            cx=68+(idx%2)*420
            cy=206+(idx//2)*70
            card=pygame.Rect(cx,cy,404,60)
            pygame.draw.rect(surface,(14,31,50),card,border_radius=8)
            pygame.draw.rect(surface,col if rank>0 else (44,72,96),card,2 if rank>0 else 1,border_radius=8)
            g.icons.draw(surface,"upgrades",key,(card.x+28,card.centery),40)
            label(surface,perk["name"],(card.x+56,card.y+10),WHITE if rank>0 else MUTED,12,False)
            label(surface,f"{rank}/{limit}",(card.x+56,card.y+30),GOLD if rank==limit else col if rank>0 else MUTED,11,False)
            for pip in range(limit):
                pygame.draw.rect(surface,col if pip<rank else (38,54,72),(card.x+108+pip*14,card.y+34,10,6))
            minus_r=pygame.Rect(card.right-84,card.y+14,34,32)
            plus_r=pygame.Rect(card.right-42,card.y+14,34,32)
            g.button(surface,minus_r,"-",(255,120,145) if rank>0 else MUTED,True,rank>0)
            g.button(surface,plus_r,"+",(110,245,165) if rank<limit else MUTED,True,rank<limit)
        g.button(surface,pygame.Rect(272,500,196,33),"MAX ALL UPGRADES",GOLD,True)
        g.button(surface,pygame.Rect(492,500,196,33),"CLEAR ALL UPGRADES",(255,120,145),True)

    def handle_upgrades_cheat(self,event):
        g=self.game
        keys=list(UPGRADES)
        pages=max(1,math.ceil(len(keys)/8))
        if event.type==pygame.MOUSEWHEEL:
            self.cheat_upgrades_page=(self.cheat_upgrades_page-event.y)%pages
            return
        if event.type!=pygame.MOUSEBUTTONDOWN or event.button!=1:
            return
        p=g.ui_mouse_position(event.pos)
        for sign,rect in ((-1,pygame.Rect(91,169,43,27)),(1,pygame.Rect(825,169,43,27))):
            if rect.collidepoint(p):
                self.cheat_upgrades_page=(self.cheat_upgrades_page+sign)%pages
                g.audio.play("ui")
                return
        visible=keys[self.cheat_upgrades_page*8:self.cheat_upgrades_page*8+8]
        for idx,key in enumerate(visible):
            cx=68+(idx%2)*420
            cy=206+(idx//2)*70
            card=pygame.Rect(cx,cy,404,60)
            minus_r=pygame.Rect(card.right-84,card.y+14,34,32)
            plus_r=pygame.Rect(card.right-42,card.y+14,34,32)
            rank=g.perks.get(key,0)
            if minus_r.collidepoint(p) and rank>0:
                self.set_upgrade_rank(key,rank-1);return
            if plus_r.collidepoint(p) and rank<UPGRADES[key]["limit"]:
                self.set_upgrade_rank(key,rank+1);return
        if pygame.Rect(272,500,196,33).collidepoint(p):
            for k,data in UPGRADES.items():
                g.perks[k]=data["limit"]
            g.sync_health(heal=True)
            g.max_shield=SHIPS[g.ship_id].get("max_shield",0)+g.perks.get("shield",0)
            g.shield=g.max_shield
            g.cheat_status="ALL 24 UPGRADES MAXED."
            g.audio.play("evolve")
        elif pygame.Rect(492,500,196,33).collidepoint(p):
            g.perks.clear()
            g.sync_health(heal=True)
            g.armor=min(g.armor,g.armor_value())
            g.max_shield=SHIPS[g.ship_id].get("max_shield",0)
            g.shield=min(g.shield,g.max_shield)
            g.cheat_status="ALL UPGRADES CLEARED."
            g.audio.play("ui")

    def draw_reset_confirm(self,surface):
        g=self.game
        dim=pygame.Surface(surface.get_size(),pygame.SRCALPHA)
        dim.fill((4,10,20,185))
        surface.blit(dim,(0,0))
        box=pygame.Rect(220,192,520,248)
        pygame.draw.rect(surface,(16,22,42),box,border_radius=16)
        pygame.draw.rect(surface,(255,96,120),box,2,border_radius=16)
        label(surface,"CONFIRM CHARACTER RESET",(box.centerx,box.y+38),(255,108,132),22)
        wrapped(surface,"Reset current character to Level 1? All installed upgrades, active buffs, serums and stat overrides will be permanently cleared.",
                (box.x+32,box.y+78),box.width-64,WHITE,14,4)
        label(surface,"This action cannot be undone.",(box.centerx,box.y+152),GOLD,12)
        g.button(surface,pygame.Rect(box.x+36,box.bottom-62,210,40),"CONFIRM RESET",(255,96,120),True)
        g.button(surface,pygame.Rect(box.right-246,box.bottom-62,210,40),"CANCEL",CYAN,True)

    def handle_reset_confirm(self,event):
        g=self.game
        if event.type==pygame.KEYDOWN:
            if event.key==pygame.K_ESCAPE:
                g.cheat_reset_confirm=False
            elif event.key in (pygame.K_RETURN,pygame.K_KP_ENTER):
                self.reset_character()
            return
        if event.type!=pygame.MOUSEBUTTONDOWN or event.button!=1:
            return
        p=g.ui_mouse_position(event.pos)
        box=pygame.Rect(220,192,520,248)
        if pygame.Rect(box.x+36,box.bottom-62,210,40).collidepoint(p):
            self.reset_character()
        elif pygame.Rect(box.right-246,box.bottom-62,210,40).collidepoint(p) or not box.collidepoint(p):
            g.cheat_reset_confirm=False
            g.audio.play("ui")

    def handle_stats(self,event):
        g=self.game
        if event.type==pygame.MOUSEWHEEL:
            g.commit_cheat_input();self.page=(self.page-event.y)%math.ceil(len(STAT_LIMITS)/8)
        if event.type!=pygame.MOUSEBUTTONDOWN or event.button!=1:return
        p=g.ui_mouse_position(event.pos)
        for sign,rect in ((-1,pygame.Rect(91,169,43,27)),(1,pygame.Rect(825,169,43,27))):
            if rect.collidepoint(p):
                g.commit_cheat_input();self.page=(self.page+sign)%math.ceil(len(STAT_LIMITS)/8);return
        for index,name in enumerate(self.keys()):
            r=self.field(index)
            if r.collidepoint(p):
                g.commit_cheat_input();g.cheat_focus=name;g.cheat_input=f"{self.value(name):g}"
                pygame.key.start_text_input();return
            for sign,x in ((-1,r.x-42),(1,r.right+10)):
                if pygame.Rect(x,r.y,32,31).collidepoint(p):
                    g.commit_cheat_input();self.apply(name,self.value(name)+sign*STAT_LIMITS[name][2]);return
        g.commit_cheat_input()
        for index in range(5):
            if not pygame.Rect(65+index*168,500,158,33).collidepoint(p):continue
            if index==0:
                if not g.at_station:g.spawn_rift_cache();g.cheat_status="SUPPLY SPAWNED IN VIEW."
                else:g.cheat_status="SPAWN SUPPLIES DURING A COMBAT SECTION."
            elif index==1:self.apply("credits",min(100000000,g.wallet()+1000))
            elif index==2:self.cheat_level_up()
            elif index==3:g.god_mode=not g.god_mode
            else:
                g.cheat_reset_confirm=True
                g.audio.play("ui")

    def rect(self):
        w,h=self.game.world_size()
        return pygame.Rect((w-920)//2,(h-560)//2,920,560)

    @staticmethod
    def draw_effect_icon(surface, rect, kind, color):
        """Distinct vector emblem for each active buff, serum, or status effect."""
        cx, cy = rect.centerx, rect.centery - 3
        pygame.draw.rect(surface, (14, 30, 48), rect, border_radius=6)
        pygame.draw.rect(surface, color, rect, 1, border_radius=6)
        k = kind.lower()
        if "damage" in k or "overdrive" in k:
            # Crossed lightning / sword burst
            pygame.draw.polygon(surface, color, [(cx+2, cy-9), (cx-5, cy+1), (cx, cy+1), (cx-2, cy+9), (cx+5, cy-1), (cx, cy-1)])
        elif "crit_damage" in k:
            # Sharp exploding crit diamond
            pygame.draw.polygon(surface, color, [(cx, cy-9), (cx+7, cy), (cx, cy+9), (cx-7, cy)], 2)
            pygame.draw.line(surface, (255, 240, 180), (cx-5, cy-5), (cx+5, cy+5), 2)
            pygame.draw.line(surface, (255, 240, 180), (cx+5, cy-5), (cx-5, cy+5), 2)
        elif "crit" in k:
            # Precision crit reticle
            pygame.draw.circle(surface, color, (cx, cy), 7, 2)
            pygame.draw.line(surface, color, (cx-10, cy), (cx-4, cy), 2)
            pygame.draw.line(surface, color, (cx+4, cy), (cx+10, cy), 2)
            pygame.draw.line(surface, color, (cx, cy-10), (cx, cy-4), 2)
            pygame.draw.line(surface, color, (cx, cy+4), (cx, cy+10), 2)
            pygame.draw.circle(surface, WHITE, (cx, cy), 2)
        elif "rapid" in k or "cycler" in k:
            # Double forward chevrons
            for dx in (-4, 2):
                pygame.draw.lines(surface, color, False, [(cx+dx-3, cy-6), (cx+dx+3, cy), (cx+dx-3, cy+6)], 2)
        elif "speed" in k or "thrust" in k or "nitro" in k:
            # Sleek thruster wing
            pygame.draw.polygon(surface, color, [(cx+8, cy), (cx-6, cy-7), (cx-2, cy), (cx-6, cy+7)])
        elif "invulnerable" in k or "god" in k or "phase" in k:
            # Hexagon energy shield
            pts = [(cx+math.cos(i*math.tau/6)*8, cy+math.sin(i*math.tau/6)*8) for i in range(6)]
            pygame.draw.polygon(surface, color, pts, 2)
            pygame.draw.circle(surface, color, (cx, cy), 3)
        elif "cloak" in k:
            # Phase eye / ghost diamond
            pygame.draw.polygon(surface, color, [(cx, cy-8), (cx+9, cy), (cx, cy+8), (cx-9, cy)], 2)
            pygame.draw.circle(surface, color, (cx, cy), 2)
        elif "radiation" in k:
            # Radiation trefoil
            pygame.draw.circle(surface, color, (cx, cy), 3)
            for a in (30, 150, 270):
                p = V(cx, cy) + V(6, 0).rotate(a)
                pygame.draw.circle(surface, color, (round(p.x), round(p.y)), 3, 1)
        elif "emp" in k:
            # Jammed spark
            pygame.draw.circle(surface, color, (cx, cy), 7, 1)
            pygame.draw.line(surface, color, (cx-6, cy-6), (cx+6, cy+6), 2)
        elif "slow" in k:
            # Frost crystal
            for a in (0, 60, 120):
                d = V(8, 0).rotate(a)
                pygame.draw.line(surface, color, V(cx, cy) - d, V(cx, cy) + d, 2)
        elif "burn" in k:
            # Flame emblem
            pygame.draw.polygon(surface, color, [(cx, cy-9), (cx+6, cy-1), (cx+4, cy+7), (cx, cy+9), (cx-4, cy+7), (cx-6, cy-1)])
            pygame.draw.polygon(surface, (255, 240, 155), [(cx, cy-3), (cx+3, cy+3), (cx, cy+7), (cx-3, cy+3)])
        else:
            # Serum vial
            pygame.draw.rect(surface, color, (cx-4, cy-4, 8, 11), 2, border_radius=2)
            pygame.draw.line(surface, color, (cx-3, cy-7), (cx+3, cy-7), 2)

    def handle_live(self,event):
        g=self.game
        if g.mode not in ("playing","rest"):return False
        if event.type==pygame.KEYDOWN:
            key_map={g.key_for("character"):"character",g.key_for("help"):"help",g.key_for("inventory"):"inventory"}
            if event.key in key_map:
                g.card_panels.toggle(key_map[event.key])
                pygame.mouse.set_visible(bool(g.info_panel) or g.mode=="rest")
                return True
        if g.info_panel not in ("character","help"):return False
        if g.info_panel=="character":
            installed=[k for k,v in g.perks.items() if v>0]
            pages=max(1,math.ceil(len(installed)/8))
            if event.type==pygame.MOUSEWHEEL:
                self.upgrades_page=max(0,min(pages-1,self.upgrades_page-event.y))
                return True
            if event.type==pygame.KEYDOWN and event.key in (pygame.K_PAGEUP,pygame.K_PAGEDOWN):
                step=-1 if event.key==pygame.K_PAGEUP else 1
                self.upgrades_page=max(0,min(pages-1,self.upgrades_page+step))
                return True
        if event.type==pygame.MOUSEBUTTONDOWN:
            p=g.mouse_position(event.pos)
            r=self.rect()
            if pygame.Rect(r.right-38,r.top,38,38).collidepoint(p):
                g.info_panel=""
                return True
            if g.info_panel=="character" and event.button==1:
                installed=[k for k,v in g.perks.items() if v>0]
                pages=max(1,math.ceil(len(installed)/8))
                if pygame.Rect(r.right-136,r.y+54,28,24).collidepoint(p):
                    self.upgrades_page=max(0,self.upgrades_page-1);return True
                if pygame.Rect(r.right-54,r.y+54,28,24).collidepoint(p):
                    self.upgrades_page=min(pages-1,self.upgrades_page+1);return True
            return r.collidepoint(p)
        return False

    def draw_live(self,surface):
        g=self.game;r=self.rect()
        pygame.draw.rect(surface,(7,21,38),r,border_radius=14)
        pygame.draw.rect(surface,CYAN,r,2,border_radius=14)
        label(surface,"C: CHARACTER STATUS" if g.info_panel=="character" else "F1: SHORTCUT GUIDE",(r.centerx,r.y+26),CYAN,24)
        label(surface,"X",(r.right-20,r.y+19),WHITE,18)
        if g.info_panel=="help":
            move_str=f"{g.key_label('move_up')}{g.key_label('move_left')}{g.key_label('move_down')}{g.key_label('move_right')}, ARROWS"
            rows=((move_str,"Move and steer"),("LEFT CLICK","Aim, fire, charge and release"),
                  ("RIGHT CLICK","Ship Heavy Attack (uses Energy)"),
                  (f"{g.key_label('nitro')}, {g.key_label('boost')}","Nitro and invulnerable boost"),
                  (g.key_label("interact"),"Dock, trade, relay, turret or depart"),
                  (f"{g.key_label('inventory')}, DRAG","Open Inventory & drag items to hotbar"),
                  ("1 - 9 (FIXED)","Use quick-slot items"),
                  (g.key_label("character"),"Character stats, active effects & upgrades"),
                  (f"{g.key_label('help')}, ESC","This guide, Settings & Key Bindings"),
                  (f"H, {g.key_label('fullscreen')}","Cheat Control, fullscreen") if g.cheat_enabled else
                  (g.key_label("fullscreen"),"Toggle fullscreen"))
            for row,(key,text) in enumerate(rows):
                y=r.y+72+row*37
                label(surface,key,(r.x+28,y),GOLD,13,False)
                label(surface,text,(r.x+295,y),WHITE,12,False)
            return

        # --- LEFT COLUMN: Active Effect Icons (top) -> Ship Card -> RPG Core Stats (below) ---
        left_x, left_w = r.x + 18, 316

        # 1. Active Effects / Serums icons bar directly ABOVE the ship card.
        active = []
        buff_colors = {"damage": (255, 165, 82), "rapid": (216, 135, 255), "speed": (65, 230, 244),
                       "invulnerable": (255, 220, 92), "crit_chance": (255, 206, 72), "crit_damage": (255, 118, 86)}
        for k, t in g.buffs.items():
            if t > 0:
                active.append((k, t, buff_colors.get(k, GOLD)))
        for k, data in g.extra["serums"].items():
            active.append(("serum_" + k, data[0], (110, 232, 255)))
        if g.nitro: active.append(("nitro", g.energy / 7.333, (88, 200, 255)))
        if getattr(g, "reaper_demon_time", 0) > 0: active.append(("damage", g.reaper_demon_time, (255, 62, 98)))
        if getattr(g, "aegis_haste_time", 0) > 0: active.append(("rapid", g.aegis_haste_time, (110, 195, 255)))
        if g.cloak_time > 0: active.append(("cloak", g.cloak_time, (190, 167, 255)))
        if getattr(g, "radiation_time", 0) > 0: active.append(("radiation", g.radiation_time, (255, 155, 76)))
        if getattr(g, "player_burn_time", 0) > 0: active.append(("burn", g.player_burn_time, (255, 122, 52)))
        if getattr(g, "jam_time", 0) > 0: active.append(("emp", g.jam_time, (115, 255, 175)))
        env = getattr(g, "environment", None)
        if env is not None and getattr(env, "storm_active", False):
            storm_colors = {"orbital": (82, 224, 255), "meteor": (255, 185, 100), "plasma_storm": (110, 255, 170),
                            "solar_flare": (255, 110, 68), "void_warp": (180, 115, 255)}
            active.append(("emp" if env.storm_kind in ("orbital", "plasma_storm") else "radiation" if env.storm_kind == "solar_flare" else "slow",
                           env.storm_timer, storm_colors.get(env.storm_kind, GOLD)))
        if g.player_slowed: active.append(("slow", math.inf, (130, 220, 255)))
        if g.invincible > 0: active.append(("invulnerable", g.invincible, (190, 240, 255)))
        if g.cheat_enabled and g.god_mode: active.append(("god", math.inf, GOLD))

        fx_bar = pygame.Rect(left_x, r.y + 52, left_w, 46)
        pygame.draw.rect(surface, (11, 27, 45), fx_bar, border_radius=8)
        pygame.draw.rect(surface, (46, 84, 108), fx_bar, 1, border_radius=8)
        if not active:
            label(surface, "NO ACTIVE EFFECTS", fx_bar.center, MUTED, 11)
        else:
            for idx, (ekind, left, ecolor) in enumerate(active[:7]):
                icon_rect = pygame.Rect(fx_bar.x + 6 + idx * 44, fx_bar.y + 5, 38, 36)
                self.draw_effect_icon(surface, icon_rect, ekind, ecolor)
                tag = f"{left:.0f}s" if math.isfinite(left) else "ON"
                label(surface, tag, (icon_rect.centerx, icon_rect.bottom - 7), WHITE, 9)

        # 2. Ship Preview Card.
        viewport = pygame.Rect(left_x, r.y + 104, left_w, 168)
        pygame.draw.rect(surface, (11, 31, 48), viewport, border_radius=10)
        pygame.draw.rect(surface, (54, 100, 121), viewport, 1, border_radius=10)
        ship = SHIPS[g.ship_id]
        center = V(viewport.centerx, viewport.y + 82)
        for radius in (46, 62):
            pygame.draw.circle(surface, (27, 67, 84), center, radius, 1)
            pygame.draw.arc(surface, ship["color"], (center.x - radius, center.y - radius, radius * 2, radius * 2),
                            g.menu_time * .5, g.menu_time * .5 + 1.4, 2)
        draw_ship(surface, center, g.ship_id, -math.pi / 2 + math.sin(g.menu_time * .65) * .16, 1.35, g.menu_time)
        lv_str = f"LV {g.level} (MAX)" if g.level >= MAX_LEVEL else f"LV {g.level}"
        label(surface, f"TIER {ship['tier']}  |  {lv_str} (x{level_scale(g.level):.2f})", (viewport.centerx, viewport.y + 16), GOLD, 11)
        label(surface, ship["name"], (viewport.centerx, viewport.bottom - 18), ship["color"], 18)

        # 3. RPG-Style Core Stats Sheet directly below the ship card.
        stats_box = pygame.Rect(left_x, r.y + 278, left_w, r.bottom - (r.y + 278) - 34)
        pygame.draw.rect(surface, (10, 25, 42), stats_box, border_radius=10)
        pygame.draw.rect(surface, (44, 82, 104), stats_box, 1, border_radius=10)
        label(surface, "ATTRIBUTES", (stats_box.x + 12, stats_box.y + 10), CYAN, 12, False)
        rpg_rows = (
            ("HP", f"{g.health:.0f}/{g.max_health:.0f}", (96, 242, 160)),
            ("ARMOR", f"{g.armor:.0f}/{g.armor_value():g}", (100, 175, 255)),
            ("ENERGY", f"{g.energy:.0f}/{g.energy_capacity():g}", (95, 225, 255)),
            ("SHIELD", f"{g.shield}/{g.max_shield}", (115, 195, 255)),
            ("DAMAGE", f"{g.weapon_damage():.1f}", GOLD),
            ("FIRE RATE", f"{1/g.weapon_delay():.2f}/s", GOLD),
            ("CRIT RATE", f"{g.crit_chance()*100:.1f}%", (255, 198, 72)),
            ("CRIT DMG", f"{g.crit_damage()*100:.0f}%", (255, 148, 82)),
            ("SPEED", f"{g.move_speed()*(1.35 if g.buffs['speed'] else 1):.0f}", CYAN),
            ("BLOCK", f"{min(100, g.armor):.0f}%", CYAN),
            ("HP REGEN", f"{g.hp_regen():.1f}/s", (120, 240, 170)),
            ("E-REGEN", f"{g.energy_recovery_rate():.1f}/s", (110, 215, 245)),
            ("LIFESTEAL", f"{g.stat_override('lifesteal', .4*g.perks.get('lifesteal', 0)):.1f}", (255, 130, 165)),
            ("PICKUP", f"{g.pickup_radius():g}", WHITE),
            ("LIVES", f"{g.lives}/3", WHITE),
            ("CREDITS", f"{g.wallet():,}", GOLD),
        )
        col_w = (stats_box.width - 24) // 2
        for idx, (sname, sval, scolor) in enumerate(rpg_rows):
            col = idx % 2
            row = idx // 2
            rx = stats_box.x + 12 + col * (col_w + 4)
            ry = stats_box.y + 30 + row * 26
            row_rect = pygame.Rect(rx, ry, col_w - 4, 22)
            pygame.draw.rect(surface, (16, 35, 54), row_rect, border_radius=4)
            label(surface, sname, (row_rect.x + 6, row_rect.y + 4), MUTED, 10, False)
            val_img = content_font(11).render(str(sval), True, scolor)
            surface.blit(val_img, (row_rect.right - val_img.get_width() - 6, row_rect.y + 4))

        # --- RIGHT COLUMN: Installed Upgrades ---
        right_x = left_x + left_w + 16
        right_w = r.right - right_x - 18
        upg_panel = pygame.Rect(right_x, r.y + 52, right_w, r.bottom - (r.y + 52) - 34)
        pygame.draw.rect(surface, (10, 25, 42), upg_panel, border_radius=10)
        pygame.draw.rect(surface, (44, 82, 104), upg_panel, 1, border_radius=10)
        installed = [k for k in UPGRADES if g.perks.get(k, 0) > 0]
        pages = max(1, math.ceil(len(installed) / 8))
        self.upgrades_page = max(0, min(pages - 1, self.upgrades_page))
        total_ranks = sum(g.perks.get(k, 0) for k in installed)
        label(surface, f"INSTALLED UPGRADES ({len(installed)} SYSTEMS, {total_ranks} RANKS)",
              (upg_panel.x + 14, upg_panel.y + 12), GOLD, 13, False)
        # Page buttons
        prev_r = pygame.Rect(r.right - 136, r.y + 54, 28, 24)
        next_r = pygame.Rect(r.right - 54, r.y + 54, 28, 24)
        for btn, sym in ((prev_r, "<"), (next_r, ">")):
            pygame.draw.rect(surface, (20, 42, 64), btn, border_radius=4)
            pygame.draw.rect(surface, CYAN, btn, 1, border_radius=4)
            label(surface, sym, btn.center, WHITE, 12)
        label(surface, f"{self.upgrades_page + 1}/{pages}", (r.right - 81, r.y + 66), GOLD, 11)

        visible = installed[self.upgrades_page * 8:self.upgrades_page * 8 + 8]
        mouse = g.mouse_position()
        hovered_key = None
        card_w = (upg_panel.width - 36) // 2
        card_h = 84
        for idx, key in enumerate(visible):
            perk = UPGRADES[key]
            rank = g.perks[key]
            color = perk["color"]
            cx = upg_panel.x + 12 + (idx % 2) * (card_w + 12)
            cy = upg_panel.y + 42 + (idx // 2) * (card_h + 10)
            card = pygame.Rect(cx, cy, card_w, card_h)
            hover = card.collidepoint(mouse)
            if hover:
                hovered_key = key
            pygame.draw.rect(surface, (20, 44, 66) if hover else (14, 31, 49), card, border_radius=8)
            pygame.draw.rect(surface, WHITE if hover else color, card, 2 if hover else 1, border_radius=8)
            g.icons.draw(surface, "upgrades", key, (card.x + 34, card.centery), 52)
            label(surface, perk["name"], (card.x + 68, card.y + 10), WHITE, 12, False)
            rank_txt = f"RANK {rank}/{perk['limit']}" + (" (MAX)" if rank == perk["limit"] else "")
            label(surface, rank_txt, (card.x + 68, card.y + 30), GOLD if rank == perk["limit"] else color, 10, False)
            for pip in range(perk["limit"]):
                pygame.draw.rect(surface, color if pip < rank else (39, 55, 73), (card.x + 68 + pip * 16, card.y + 52, 12, 5))
        if not installed:
            label(surface, "NO UPGRADES INSTALLED", (upg_panel.centerx, upg_panel.y + 190), MUTED, 18)
            label(surface, "Gain XP levels to install system upgrades.", (upg_panel.centerx, upg_panel.y + 224), MUTED, 12)

        # Hover detail strip at bottom of right panel.
        detail_rect = pygame.Rect(upg_panel.x + 12, upg_panel.bottom - 56, upg_panel.width - 24, 46)
        pygame.draw.rect(surface, (13, 28, 46), detail_rect, border_radius=6)
        pygame.draw.rect(surface, (36, 68, 90), detail_rect, 1, border_radius=6)
        if hovered_key:
            perk = UPGRADES[hovered_key]
            label(surface, f"{perk['name']}: {perk['text']}", (detail_rect.x + 10, detail_rect.y + 15), WHITE, 11, False)
        else:
            label(surface, "Hover an upgrade card for details. Scroll or use < > for more pages.",
                  (detail_rect.x + 10, detail_rect.y + 15), MUTED, 11, False)
        label(surface, "LIVE BATTLE - ESC: SETTINGS TO PAUSE", (r.centerx, r.bottom - 17), MUTED, 11)
