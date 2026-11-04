"""Live pilot sheet, shortcut guide and paged debug stat controls."""
import math
import pygame
from game.entities.content import label, wrapped
from game.entities.ships import SHIPS, draw_ship

V=pygame.Vector2
CYAN=(95,231,245)
GOLD=(255,220,104)
WHITE=(230,245,255)
MUTED=(133,160,185)
# Minimum, maximum, +/- increment, display label. Shared with save validation.
STAT_LIMITS={
    "damage":(.1,100000,5,"DAMAGE"), "rate":(.1,60,1,"FIRE RATE / SEC"),
    "health":(1,100000,100,"MAX HP"), "hp":(1,100000,100,"CURRENT HP"),
    "armor_cap":(0,2000,25,"ARMOR CAPACITY"), "armor":(0,2000,25,"CURRENT ARMOR"),
    "energy":(0,1000,10,"ENERGY"), "speed":(10,1200,10,"FLIGHT SPEED"),
    "magnet":(10,600,10,"XP PICKUP RANGE"), "regen":(0,200,1,"HP REGEN / SEC"),
    "energy_regen":(0,100,1,"ENERGY REGEN / SEC"), "max_shield":(0,12,1,"SHIELD CAPACITY"),
    "shield":(0,12,1,"SHIELD CHARGES"), "lives":(1,9,1,"LIVES"),
    "level":(1,25,1,"EXP LEVEL"), "xp":(0,1000000,100,"CURRENT XP"),
    "credits":(0,100000000,100,"CREDITS"),
    "energy_cap":(25,1000,25,"ENERGY CAPACITY"),
    "shield_recharge":(.2,60,1,"SHIELD RECHARGE / SEC"),
    "lifesteal":(0,50,1,"HP PER KILL"),
    "damage_buff":(0,50,5,"DAMAGE BUFF / SEC"), "rapid_buff":(0,50,5,"FIRE RATE BUFF / SEC"),
    "speed_buff":(0,50,5,"SPEED BUFF / SEC"), "phase_buff":(0,50,2,"INVULNERABILITY / SEC"),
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

    def value(self,name):
        g=self.game
        direct={"hp":g.health,"armor":g.armor,"energy":g.energy,"lives":g.lives,
                "level":g.level,"xp":g.xp,"credits":g.wallet(),"shield":g.shield,
                "health":g.max_health,"damage":g.weapon_damage(),"rate":1/g.weapon_delay(),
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
            if name=="level":g.xp_needed=g.xp_for_level(value);g.xp=0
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
        for index,(text,color) in enumerate((("SPAWN RIFT SUPPLY",CYAN),("+1000 CREDITS",GOLD),
                                          ("GOD: "+("ON" if g.god_mode else "OFF"),GOLD),("RESET OVERRIDES",(255,131,170)))):
            g.button(surface,pygame.Rect(80+index*202,500,193,33),text,color,True)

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
        for index in range(4):
            if not pygame.Rect(80+index*202,500,193,33).collidepoint(p):continue
            if index==0:
                if not g.at_station:g.spawn_rift_cache();g.cheat_status="SUPPLY SPAWNED IN VIEW."
                else:g.cheat_status="SPAWN SUPPLIES DURING A COMBAT SECTION."
            elif index==1:self.apply("credits",min(100000000,g.wallet()+1000))
            elif index==2:g.god_mode=not g.god_mode
            else:
                g.extra["cheats"].clear();g.cheat_damage=g.cheat_rate=g.cheat_health=0
                g.god_mode=False;g.sync_health(heal=True);g.armor=min(g.armor,g.armor_value())
                g.max_shield=SHIPS[g.ship_id].get("max_shield",0)+g.perks.get("shield",0)
                g.shield=min(g.shield,g.max_shield);g.energy=min(g.energy,g.energy_capacity())

    def rect(self):
        w,h=self.game.world_size()
        return pygame.Rect((w-900)//2,(h-550)//2,900,550)

    def handle_live(self,event):
        g=self.game
        if g.mode not in ("playing","rest"):return False
        if event.type==pygame.KEYDOWN and event.key in (pygame.K_c,pygame.K_F1,pygame.K_u,pygame.K_b):
            g.card_panels.toggle({pygame.K_c:"character",pygame.K_F1:"help",pygame.K_u:"upgrades",pygame.K_b:"inventory"}[event.key])
            pygame.mouse.set_visible(bool(g.info_panel) or g.mode=="rest")
            return True
        if g.info_panel not in ("character","help"):return False
        if event.type==pygame.MOUSEBUTTONDOWN:
            p=g.mouse_position(event.pos)
            if pygame.Rect(self.rect().right-38,self.rect().top,38,38).collidepoint(p):g.info_panel=""
            return self.rect().collidepoint(p)
        return False

    def draw_live(self,surface):
        g=self.game;r=self.rect()
        pygame.draw.rect(surface,(7,21,38),r,border_radius=14)
        pygame.draw.rect(surface,CYAN,r,2,border_radius=14)
        label(surface,"CHARACTER STATUS / C" if g.info_panel=="character" else "SHORTCUT GUIDE / F1",(r.centerx,r.y+29),CYAN,25)
        label(surface,"X",(r.right-20,r.y+19),WHITE,18)
        if g.info_panel=="help":
            rows=(("WASD / ARROWS","Move and steer"),("MOUSE / LEFT CLICK","Aim / fire / charge and release"),
                  ("SHIFT / SPACE","Nitro / invulnerable boost"),("E","Dock, trade, relay or depart station"),
                  ("B / DRAG / 1-9","Inventory / drag slots / use quick items"),("RIGHT CLICK SLOT","Rebind a quick-item key"),
                  ("C / U","Pilot stats & buffs / installed upgrades"),("F1 / ESC","This guide / Settings (pause)"),
                  ("H / F11","Cheat Control after code / fullscreen"))
            for row,(key,text) in enumerate(rows):
                y=r.y+79+row*39
                label(surface,key,(r.x+24,y),GOLD,13,False)
                label(surface,text,(r.x+290,y),WHITE,12,False)
            return
        values=(("HP",f"{g.health:.0f}/{g.max_health:.0f}",g.health/g.max_health),
                ("ARMOR",f"{g.armor:.0f}/{g.armor_value():g}",g.armor/max(1,g.armor_value())),
                ("ENERGY",f"{g.energy:.0f}/{g.energy_capacity():g}",g.energy/g.energy_capacity()),("SHIELD / LIVES",f"{g.shield}/{g.max_shield} / {g.lives}",1),
                ("DAMAGE",f"{g.weapon_damage():.1f}",g.weapon_damage()/200),("FIRE RATE",f"{1/g.weapon_delay():.2f}/s",1/g.weapon_delay()/25),
                ("FLIGHT SPEED",f"{g.move_speed()*(1.35 if g.buffs['speed'] else 1):.0f}",g.move_speed()/400),
                ("XP PICKUP",f"{g.pickup_radius():g}",g.pickup_radius()/150),
                ("HP REGEN",f"{g.hp_regen():.1f}/s",g.hp_regen()/10),("ENERGY REGEN",f"{g.energy_recovery_rate():.1f}/s",.36),
                ("LEVEL / XP",f"{g.level} / {g.xp}/{g.xp_needed}",g.xp/g.xp_needed),("CREDITS",f"{g.wallet():,}",1),
                ("HP PER KILL",f"{g.stat_override('lifesteal',.4*g.perks.get('lifesteal',0)):.1f}",.2),
                ("SHIELD RECHARGE",f"{g.stat_override('shield_recharge',SHIPS[g.ship_id].get('shield_recharge',9)):g}s",.5),
                ("ARMOR BLOCK",f"{min(100,g.armor):.0f}%",min(1,g.armor/100)),("WEAPON RANGE",str(SHIPS[g.ship_id]["range"]),.7))
        viewport=pygame.Rect(r.x+18,r.y+65,246,280)
        pygame.draw.rect(surface,(11,31,48),viewport,border_radius=12)
        pygame.draw.rect(surface,(54,100,121),viewport,1,border_radius=12)
        center=V(viewport.centerx,viewport.y+128)
        for radius in (72,101):
            pygame.draw.circle(surface,(27,67,84),center,radius,1)
            pygame.draw.arc(surface,SHIPS[g.ship_id]["color"],(center.x-radius,center.y-radius,radius*2,radius*2),
                            g.menu_time*.5,g.menu_time*.5+1.4,2)
        draw_ship(surface,center,g.ship_id,-math.pi/2+math.sin(g.menu_time*.65)*.16,1.8,g.menu_time)
        label(surface,"CURRENT HULL / TIER "+str(SHIPS[g.ship_id]["tier"]),(viewport.centerx,viewport.y+22),GOLD,12)
        label(surface,SHIPS[g.ship_id]["name"],(viewport.centerx,viewport.bottom-33),SHIPS[g.ship_id]["color"],21)
        label(surface,f"LEVEL {g.level} / {g.lives} LIVES",(viewport.centerx,viewport.bottom-13),WHITE,11)
        wrapped(surface,SHIPS[g.ship_id]["description"],(r.x+26,r.y+361),230,MUTED,12,6)
        label(surface,"SYSTEMS ONLINE",(viewport.centerx,r.bottom-45),CYAN,13)
        for index,(name,value,fraction) in enumerate(values):
            color=((105,245,156),(111,173,255),(105,230,255),GOLD)[index%4] if index<4 else CYAN
            stat_tile(surface,pygame.Rect(r.x+282+index%4*150,r.y+65+index//4*64,142,57),name,value,color,fraction)
        active=[(k,t) for k,t in g.buffs.items() if t>0]
        active += [("SERUM "+k,data[0]) for k,data in g.extra["serums"].items()]
        if g.nitro:active.append(("NITRO x1.75",g.energy/7.333))
        if g.cloak_time>0:active.append(("CLOAK",g.cloak_time))
        if g.player_slowed:active.append(("SLOWED",math.inf))
        if g.invincible>0:active.append(("INVULNERABLE",g.invincible))
        if g.cheat_enabled and g.god_mode:active.append(("GOD MODE",math.inf))
        label(surface,"ACTIVE EFFECTS / SERUMS",(r.x+286,r.y+341),GOLD,14,False)
        if not active:
            pygame.draw.rect(surface,(17,37,51),(r.x+282,r.y+365,592,85),border_radius=9)
            label(surface,"NO TEMPORARY EFFECTS",(r.x+578,r.y+408),MUTED,15)
        for index,(name,left) in enumerate(active):
            rect=pygame.Rect(r.x+282+index%4*150,r.y+364+index//4*48,142,44)
            stat_tile(surface,rect,name.upper(),f"{left:.1f}s" if math.isfinite(left) else "ACTIVE",GOLD,min(1,left/50))
        label(surface,"LIVE BATTLE / ESC SETTINGS TO PAUSE",(r.centerx,r.bottom-20),MUTED,11)
