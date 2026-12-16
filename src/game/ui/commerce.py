"""Visual product inspection shared by cargo and station shops."""
import math
import pygame
from game.entities.content import ITEMS, TUNING, draw_item, label, wrapped
from game.systems.progression import PART_NAMES
from game.entities.ships import SHIPS
from game.ui.player_panels import stat_tile

V=pygame.Vector2
GOLD=(255,221,105)
CYAN=(91,231,243)
WHITE=(230,247,255)
MUTED=(133,156,183)


class CommerceUI:
    def __init__(self,game):
        self.g=game
        self.selected=None
        self.context=None

    @staticmethod
    def select_frame(surface,rect,center,radius=32):
        tint=pygame.Surface(rect.size,pygame.SRCALPHA)
        pygame.draw.rect(tint,(255,209,65,28),tint.get_rect(),border_radius=8)
        surface.blit(tint,rect.topleft)
        pygame.draw.rect(surface,GOLD,rect,2,border_radius=8)
        pygame.draw.circle(surface,GOLD,center,radius,2)
        pygame.draw.circle(surface,(125,105,51),center,radius+4,1)

    def details(self,surface,rect,key,part=False):
        g=self.g
        pygame.draw.rect(surface,(10,25,43),rect,border_radius=10)
        pygame.draw.rect(surface,(124,106,53),rect,1,border_radius=10)
        if key is None:
            label(surface,"SELECT A CARD",V(rect.center)-V(0,18),GOLD,17)
            wrapped(surface,"Inspect the artwork, stats and ownership here before choosing an action.",
                    (rect.x+18,rect.centery+16),rect.width-36,MUTED,12,4)
            return
        center=V(rect.centerx,rect.y+60)
        pygame.draw.circle(surface,(38,43,43),center,46)
        pygame.draw.circle(surface,GOLD,center,48,2)
        if part:
            ship,kind=key.split(":");data=SHIPS[ship]
            g.icons.draw(surface,"components",key,center,84)
            label(surface,data["name"],(rect.centerx,rect.y+122),data["color"],15)
            label(surface,PART_NAMES[kind],(rect.centerx,rect.y+145),GOLD,12)
            secured=g.profile["components"].get(key,0);cargo=g.cargo.get(key,0)
            metrics=(("SAFE",secured,CYAN,min(1,secured)),("RUN",cargo,GOLD,min(1,cargo)),
                     ("MISSING",max(0,1-secured),(255,139,119),max(0,1-secured)))
            text=TUNING[kind]["text"]+" after unlocking this hull."
            note=("Hull unlocked: use spare parts to tune this stat group." if ship in g.profile["crafted"] else
                  "Collect the matching frame, weapon and core. Retreat to secure parts, then unlock in Workshop.")
        else:
            data=ITEMS[key];draw_item(surface,key,center,76,g.menu_time)
            wrapped(surface,data["name"],(rect.x+14,rect.y+119),rect.width-28,WHITE,13,3)
            potency={"damage":"x1.65","rapid":"x1.4","speed":"x1.35"}.get(data["effect"],str(data["amount"]))
            power_fraction={"damage":1.65/2,"rapid":1.4/2,"speed":1.35/2}.get(data["effect"],min(1,data["amount"]/160))
            owned=g.extra["items"].get(key,0)
            metrics=(("DURATION",f"{data['duration']:g}s",data["color"],min(1,data["duration"]/50)),
                     ("POWER",potency,data["color"],power_fraction),("OWNED",owned,GOLD,min(1,owned/10)))
            text=data["text"]
            note="Single-use item. Drag onto a quick slot or select and press 1-9 in inventory."
        for index,(title,value,color,fraction) in enumerate(metrics):
            stat_tile(surface,pygame.Rect(rect.x+10+index*(rect.width-20)//3,rect.y+172,(rect.width-26)//3,47),title,str(value),color,fraction)
        wrapped(surface,text,(rect.x+14,rect.y+237),rect.width-28,WHITE,12,3)
        wrapped(surface,note,(rect.x+14,rect.y+292),rect.width-28,MUTED,10,3)

    def inventory(self,surface):
        g=self.g;panel=g.inventory_rect()
        pygame.draw.rect(surface,(8,22,40),panel,border_radius=13)
        pygame.draw.rect(surface,(67,141,163),panel,2,border_radius=13)
        label(surface,"B: INVENTORY",(panel.x+17,panel.y+17),CYAN,20,False)
        label(surface,f"{g.wallet()} CR",(panel.right-79,panel.y+29),GOLD,14)
        for index,title in enumerate(("ITEMS","PARTS")):
            rect=pygame.Rect(panel.x+17+index*128,panel.y+46,118,24)
            pygame.draw.rect(surface,(57,56,36) if g.inventory_tab==title.lower() else (15,32,48),rect,border_radius=4)
            label(surface,title,rect.center,GOLD if g.inventory_tab==title.lower() else MUTED,12)
        label(surface,"X",(panel.right-20,panel.y+18),WHITE,17)
        keys=g.inventory_keys();pages=max(1,math.ceil(len(keys)/6))
        g.inventory_page=max(0,min(g.inventory_page,pages-1))
        visible=keys[g.inventory_page*6:g.inventory_page*6+6]
        if g.inventory_selected not in keys:g.inventory_selected=None
        for index,key in enumerate(visible):
            rect=g.inventory_card_rect(index);center=V(rect.centerx,rect.y+39)
            pygame.draw.rect(surface,(22,43,61),rect,border_radius=7)
            pygame.draw.rect(surface,(64,94,116),rect,1,border_radius=7)
            if key==g.inventory_selected:self.select_frame(surface,rect,center)
            if g.inventory_tab=="items":
                draw_item(surface,key,center,47,g.elapsed)
                wrapped(surface,ITEMS[key]["name"],(rect.x+8,rect.y+79),rect.width-16,WHITE,10,3)
                label(surface,f"x{g.extra['items'][key]}",(rect.right-20,rect.y+14),GOLD,12)
            else:
                ship,kind=key.split(":")
                g.icons.draw(surface,"components",key,center,57)
                label(surface,SHIPS[ship]["name"],(rect.centerx,rect.y+79),SHIPS[ship]["color"],10)
                label(surface,PART_NAMES[kind],(rect.centerx,rect.y+95),MUTED,10)
                label(surface,f"SAFE: {g.profile['components'].get(key,0)}  RUN: {g.cargo.get(key,0)}",(rect.centerx,rect.y+111),GOLD,9)
        if not visible:label(surface,"NO ITEMS" if g.inventory_tab=="items" else "NO PARTS",(panel.x+270,panel.y+205),MUTED,20)
        detail=pygame.Rect(panel.x+550,panel.y+79,286,335)
        self.details(surface,detail,g.inventory_selected,g.inventory_tab=="parts")
        if g.inventory_selected in ITEMS and g.inventory_tab=="items":
            g.button(surface,pygame.Rect(detail.x,panel.bottom-57,136,34),"USE",CYAN,True,screen_space=True)
            g.button(surface,pygame.Rect(detail.x+148,panel.bottom-57,136,34),"DROP",GOLD,True,screen_space=True)
        wrapped(surface,"Select a card for details. Drag items onto quick slots, or select then press 1-9.",
                (panel.x+20,panel.y+365),510,MUTED,11,3)
        for amount,title in ((-1,"<"),(1,">")):
            rect=pygame.Rect(panel.x+(385 if amount<0 else 490),panel.bottom-57,32,30)
            pygame.draw.rect(surface,(30,52,72),rect,border_radius=4);label(surface,title,rect.center,WHITE)
        label(surface,f"{g.inventory_page+1}/{pages}",(panel.x+452,panel.bottom-42),GOLD,11)
        g.draw_drop_dialog(surface)

    def entries(self):
        g=self.g
        is_parts=getattr(g,"station_vendor_kind","parts" if g.station_vendor<4 else "merchant")=="parts"
        if is_parts:
            g.shop_tab="parts"
            return [f"offer:{i}" for i,offer in enumerate(g.station_offers) if offer["vendor"]==g.station_vendor]
        if g.shop_tab=="parts":g.shop_tab="serums"
        keys=g.shop_keys();pages=max(1,math.ceil(len(keys)/6))
        g.shop_page=max(0,min(g.shop_page,pages-1))
        return keys[g.shop_page*6:g.shop_page*6+6]

    def sync(self):
        keys=self.entries();g=self.g
        context=(g.station_vendor,g.shop_tab,g.shop_page)
        if self.context!=context:self.context=context;self.selected=None
        if self.selected not in keys:self.selected=None
        return keys

    def card(self,index):
        return pygame.Rect(60+index%3*182,190+index//3*143,170,275 if self.g.shop_tab=="parts" else 132)

    @staticmethod
    def buy_rect():return pygame.Rect(624,531,270,39)

    def product(self):
        g=self.g
        if self.selected is None:return None,False,0,False
        if self.selected.startswith("offer:"):
            offer=g.station_offers[int(self.selected[6:])]
            return offer["part"],True,offer["price"],offer["sold"]
        key=self.selected
        return key,False,ITEMS[key]["price"],g.extra["items"].get(key,0)>=999

    def shop(self,surface):
        g=self.g;entries=self.sync()
        pygame.draw.rect(surface,(10,24,42),(36,40,888,568),border_radius=16)
        fallback_titles=("ENGINEER","SALVAGE BROKER","CORE DEALER","PARTS TRADER","EXPEDITION MERCHANT")
        vendor_title=getattr(g,"station_vendor_name",fallback_titles[min(4,max(0,g.station_vendor))])
        label(surface,vendor_title,(480,78),CYAN,28)
        label(surface,f"CREDITS: {g.wallet():,} - SELECT, INSPECT, BUY",(480,111),GOLD,13)
        for key,rect in g.shop_tabs().items():
            g.button(surface,rect,{"parts":"SHIP PARTS","serums":"SERUMS","equipment":"EQUIPMENT"}[key],GOLD if g.shop_tab==key else CYAN,True)
        for slot,key in enumerate(entries):
            rect=self.card(slot);part=key.startswith("offer:")
            pygame.draw.rect(surface,(18,37,55),rect,border_radius=10)
            pygame.draw.rect(surface,(55,84,106),rect,1,border_radius=10)
            center=V(rect.centerx,rect.y+(78 if part else 39))
            if self.selected==key:self.select_frame(surface,rect,center,53 if part else 32)
            if part:
                offer=g.station_offers[int(key[6:])];ship,kind=offer["part"].split(":")
                g.icons.draw(surface,"components",offer["part"],center,93)
                wrapped(surface,SHIPS[ship]["name"],(rect.x+10,rect.y+144),rect.width-20,SHIPS[ship]["color"],12,2)
                label(surface,PART_NAMES[kind],(rect.centerx,rect.y+189),WHITE,11)
                label(surface,f"{offer['price']} CR",(rect.centerx,rect.y+222),GOLD,17)
                label(surface,"SOLD" if offer["sold"] else "SELECT TO INSPECT",(rect.centerx,rect.bottom-19),MUTED,10)
            else:
                draw_item(surface,key,center,49,g.menu_time)
                wrapped(surface,ITEMS[key]["name"],(rect.x+9,rect.y+77),rect.width-18,WHITE,10,2)
                label(surface,f"{ITEMS[key]['price']} CR",(rect.right-34,rect.y+17),GOLD,12)
        key,part,price,sold=self.product()
        self.details(surface,pygame.Rect(624,180,270,342),key,part)
        can_buy=key is not None and not sold and g.wallet()>=price
        title="SELECT A PRODUCT" if key is None else "SOLD OUT" if sold else f"BUY: {price} CR" if can_buy else f"NEED {price-g.wallet()} MORE CR"
        g.button(surface,self.buy_rect(),title,GOLD,True,can_buy)
        if g.shop_tab!="parts":
            pages=max(1,math.ceil(len(g.shop_keys())/6))
            g.button(surface,pygame.Rect(60,479,42,29),"<",small=True)
            g.button(surface,pygame.Rect(217,479,42,29),">",small=True)
            label(surface,f"{g.shop_page+1}/{pages}",(160,493),GOLD,12)
        wrapped(surface,g.station_status or "Clicking a card never spends credits. Use BUY after reviewing details.",
                (60,520),540,GOLD,11,2)
        g.button(surface,pygame.Rect(60,566,200,30),"BACK",small=True)

    def event(self,event):
        g=self.g;entries=self.sync()
        if event.type==pygame.KEYDOWN and event.key==pygame.K_ESCAPE:g.change_mode("rest");return True
        if event.type==pygame.MOUSEWHEEL and g.shop_tab!="parts":
            g.shop_page=max(0,g.shop_page-event.y);self.sync();return True
        if event.type!=pygame.MOUSEBUTTONDOWN or event.button!=1:return True
        p=g.ui_mouse_position(event.pos)
        for key,rect in g.shop_tabs().items():
            if rect.collidepoint(p):g.shop_tab,g.shop_page=key,0;self.selected=None;self.sync();return True
        if pygame.Rect(60,566,200,30).collidepoint(p):g.change_mode("rest");return True
        if self.buy_rect().collidepoint(p):
            key,part,price,sold=self.product()
            if key is not None and not sold and g.wallet()>=price:
                if part:g.buy_station_part(int(self.selected[6:]))
                else:g.buy_item(key)
            return True
        for slot,key in enumerate(entries):
            if self.card(slot).collidepoint(p):self.selected=key;g.audio.play("ui");return True
        if g.shop_tab!="parts":
            for amount,x in ((-1,60),(1,217)):
                if pygame.Rect(x,479,42,29).collidepoint(p):g.shop_page=max(0,g.shop_page+amount);self.sync();return True
        return True
