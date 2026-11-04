"""Item/part cards, drag-and-drop quick slots and rest-station consumable shops."""
import pygame
from game.entities.content import ITEMS, draw_item, label

WHITE=(230,247,255)
CYAN=(91,231,243)
GOLD=(255,221,105)
MUTED=(133,156,183)


class LoadoutUI:
    def clean_loadout(self):
        self.extra["items"]={key:count for key,count in self.extra["items"].items() if key in ITEMS and count>0}
        self.extra["hotbar"]=[key if self.extra["items"].get(key,0)>0 else None for key in self.extra["hotbar"]]
        if self.inventory_selected in ITEMS and self.inventory_selected not in self.extra["items"]:
            self.inventory_selected=None

    def hotbar_rect(self):
        w,h=self.world_size()
        return pygame.Rect((w-480)//2,h-83,480,55)

    def quick_slot_rect(self,index):
        base=self.hotbar_rect()
        return pygame.Rect(base.x+index*54,base.y,48,48)

    def inventory_rect(self):
        w,h=self.world_size()
        rect=pygame.Rect(0,0,854,474)
        rect.center=(w//2,h//2)
        return rect

    def inventory_keys(self):
        if self.inventory_tab=="items":
            return [key for key in ITEMS if self.extra["items"].get(key,0)]
        return sorted(set(self.profile["components"])|set(self.cargo))

    def inventory_card_rect(self,index):
        panel=self.inventory_rect()
        return pygame.Rect(panel.x+16+index%3*176,panel.y+79+index//3*135,164,124)

    def draw_hotbar(self,surface):
        if not self.has_run:
            return
        self.clean_loadout()
        for index,key in enumerate(self.extra["hotbar"]):
            rect=self.quick_slot_rect(index)
            pygame.draw.rect(surface,(10,25,42),rect,border_radius=7)
            pygame.draw.rect(surface,GOLD if self.bind_slot==index else (72,107,135),rect,1,border_radius=7)
            binding=pygame.key.name(self.extra["bindings"][index]).upper()
            label(surface,binding,(rect.x+7,rect.y+7),GOLD,10)
            if key:
                draw_item(surface,key,rect.center,30,self.elapsed)
                label(surface,self.extra["items"].get(key,0),(rect.right-8,rect.bottom-8),WHITE,10)
        if self.bind_slot is not None:
            label(surface,"PRESS A NEW KEY / ESC CANCEL",(self.hotbar_rect().centerx,self.hotbar_rect().y-13),GOLD,12)

    def draw_inventory(self,surface):
        self.commerce.inventory(surface)

    def drop_dialog_rect(self):
        rect=pygame.Rect(0,0,350,190);rect.center=self.inventory_rect().center
        return rect

    def draw_drop_dialog(self,surface):
        key=self.drop_quantity
        if not key:return
        shade=pygame.Surface(surface.get_size(),pygame.SRCALPHA);shade.fill((0,0,0,150));surface.blit(shade,(0,0))
        r=self.drop_dialog_rect()
        pygame.draw.rect(surface,(9,26,43),r,border_radius=12)
        pygame.draw.rect(surface,GOLD,r,2,border_radius=12)
        label(surface,"DROP QUANTITY",(r.centerx,r.y+24),GOLD,20)
        label(surface,f"OWNED: {self.extra['items'].get(key,0)} / TYPE A NUMBER",(r.centerx,r.y+53),MUTED,11)
        label(surface,str(self.drop_count),(r.centerx-22,r.y+91),WHITE,25)
        for x,title in ((18,"-"),(250,"+"),(294,"ALL")):
            self.button(surface,pygame.Rect(r.x+x,r.y+72,38,34),title,GOLD,True,screen_space=True)
        self.button(surface,pygame.Rect(r.x+18,r.y+133,148,36),"DROP / ENTER",GOLD,True,screen_space=True)
        self.button(surface,pygame.Rect(r.x+184,r.y+133,148,36),"CANCEL / ESC",CYAN,True,screen_space=True)

    def drop_dialog_event(self,event):
        key=self.drop_quantity
        if not key:return False
        owned=self.extra["items"].get(key,0)
        if not owned:self.drop_quantity=None;return True
        if event.type==pygame.KEYDOWN:
            if event.key==pygame.K_ESCAPE:self.drop_quantity=None
            elif event.key in (pygame.K_RETURN,pygame.K_KP_ENTER):
                self.drop_item(key,self.drop_count);self.drop_quantity=None
            elif event.key==pygame.K_BACKSPACE:
                self.drop_edit=self.drop_edit[:-1];self.drop_count=max(1,min(owned,int(self.drop_edit or "1")))
            elif len(getattr(event,"unicode",""))==1 and event.unicode in "0123456789":
                self.drop_edit=(self.drop_edit+event.unicode)[-3:]
                self.drop_count=max(1,min(owned,int(self.drop_edit or "1")))
            return True
        if event.type==pygame.MOUSEBUTTONDOWN and event.button==1:
            p=self.mouse_position(event.pos);r=self.drop_dialog_rect()
            for x,amount in ((18,-1),(250,1),(294,owned)):
                if pygame.Rect(r.x+x,r.y+72,38,34).collidepoint(p):
                    self.drop_count=owned if x==294 else max(1,min(owned,self.drop_count+amount));self.drop_edit=""
            if pygame.Rect(r.x+18,r.y+133,148,36).collidepoint(p):
                self.drop_item(key,self.drop_count);self.drop_quantity=None
            elif pygame.Rect(r.x+184,r.y+133,148,36).collidepoint(p):self.drop_quantity=None
        return True

    def loadout_event(self,event):
        if self.mode not in ("playing","rest"):
            return False
        if self.drop_quantity:return self.drop_dialog_event(event)
        if event.type==pygame.MOUSEMOTION and self.drag_candidate:
            p=self.mouse_position(event.pos)
            if (p-self.drag_start).length_squared()>=8**2:
                self.drag_item=self.drag_candidate
            return True
        if event.type==pygame.MOUSEBUTTONUP and event.button==1:
            self.card_panels.capture=False
            if self.drag_candidate:
                p=self.mouse_position(event.pos)
                if self.drag_item and self.extra["items"].get(self.drag_item,0):
                    destination=next((i for i in range(9) if self.quick_slot_rect(i).collidepoint(p)),None)
                    if destination is not None:
                        if self.drag_origin is not None:
                            slots=self.extra["hotbar"];origin=self.drag_origin
                            slots[origin],slots[destination]=slots[destination],slots[origin]
                        else:self.assign_item(destination,self.drag_item)
                    elif self.info_panel=="inventory" and self.inventory_rect().collidepoint(p) and self.drag_origin is not None:
                        self.extra["hotbar"][self.drag_origin]=None
                        self.inventory_selected=self.drag_item;self.inventory_tab="items"
                self.drag_item=None
                self.drag_candidate=self.drag_origin=self.drag_start=None
                return True
        if self.bind_slot is not None and event.type==pygame.KEYDOWN:
            if event.key==pygame.K_ESCAPE:
                self.bind_slot=None
                return True
            reserved=(pygame.K_w,pygame.K_a,pygame.K_s,pygame.K_d,pygame.K_b,pygame.K_e,pygame.K_h,pygame.K_c,pygame.K_u,
                      pygame.K_F1,pygame.K_F11,pygame.K_SPACE,pygame.K_LSHIFT,pygame.K_RSHIFT,
                      pygame.K_UP,pygame.K_DOWN,pygame.K_LEFT,pygame.K_RIGHT)
            if event.key not in reserved and 1<=event.key<=2**31-1:
                keys=self.extra["bindings"]
                old=keys[self.bind_slot]
                if event.key in keys:
                    keys[keys.index(event.key)]=old
                keys[self.bind_slot]=event.key
                self.bind_slot=None
            else:
                self.notice("THIS KEY IS RESERVED FOR SHIP CONTROLS")
            return True
        if event.type==pygame.KEYDOWN:
            if (self.info_panel=="inventory" and self.inventory_tab=="items" and self.inventory_selected in ITEMS
                    and pygame.K_1<=event.key<=pygame.K_9):
                self.assign_item(event.key-pygame.K_1,self.inventory_selected)
                return True
            if event.key in self.extra["bindings"]:
                slot=self.extra["bindings"].index(event.key)
                self.use_item(self.extra["hotbar"][slot])
                return True
            if self.info_panel=="inventory" and event.key in (pygame.K_PAGEUP,pygame.K_PAGEDOWN):
                self.inventory_page=max(0,self.inventory_page+(-1 if event.key==pygame.K_PAGEUP else 1))
                return True
        p=self.mouse_position(getattr(event,"pos",None))
        if event.type==pygame.MOUSEBUTTONDOWN:
            for index in range(9):
                if self.quick_slot_rect(index).collidepoint(p):
                    self.card_panels.capture=True
                    if event.button==3:
                        self.bind_slot=index
                    elif event.button==1:
                        key=self.extra["hotbar"][index]
                        if key and self.extra["items"].get(key,0):
                            self.drag_candidate=key;self.drag_origin=index;self.drag_start=p.copy()
                            if self.info_panel=="inventory":
                                self.inventory_selected=key;self.inventory_tab="items"
                    return True
        if self.info_panel!="inventory":
            return False
        panel=self.inventory_rect()
        if event.type==pygame.MOUSEWHEEL and panel.collidepoint(p):
            self.inventory_page=max(0,self.inventory_page-event.y)
            return True
        if event.type==pygame.MOUSEBUTTONDOWN and panel.collidepoint(p):
            self.card_panels.capture=True
            if event.button!=1:
                return True
            if pygame.Rect(panel.right-36,panel.y,36,36).collidepoint(p):
                self.info_panel=""
                self.inventory_selected=None
                return True
            for index,tab in enumerate(("items","parts")):
                if pygame.Rect(panel.x+17+index*128,panel.y+46,118,24).collidepoint(p):
                    self.inventory_tab=tab
                    self.inventory_page=0
                    self.inventory_selected=None
                    return True
            for index,key in enumerate(self.inventory_keys()[self.inventory_page*6:self.inventory_page*6+6]):
                if self.inventory_card_rect(index).collidepoint(p):
                    self.inventory_selected=key
                    if self.inventory_tab=="items":
                        self.drag_candidate=key;self.drag_origin=None;self.drag_start=p.copy()
                    return True
            if pygame.Rect(panel.x+550,panel.bottom-57,136,34).collidepoint(p):
                self.use_item(self.inventory_selected)
            elif pygame.Rect(panel.x+698,panel.bottom-57,136,34).collidepoint(p):
                if self.inventory_selected in ITEMS and self.extra["items"].get(self.inventory_selected,0):
                    self.drop_quantity=self.inventory_selected;self.drop_count=1;self.drop_edit=""
            elif pygame.Rect(panel.x+385,panel.bottom-57,32,30).collidepoint(p):
                self.inventory_page=max(0,self.inventory_page-1)
            elif pygame.Rect(panel.x+490,panel.bottom-57,32,30).collidepoint(p):
                self.inventory_page+=1
            return True
        return False

    def shop_keys(self):
        return [key for key in ITEMS if ("SERUM" in ITEMS[key]["name"])==(self.shop_tab=="serums")]

    def shop_tabs(self):
        names=("parts",) if self.station_vendor<3 else ("serums","equipment")
        return {name:pygame.Rect(60+index*274,135,264,32) for index,name in enumerate(names)}

    def draw_expanded_shop(self,surface):
        self.commerce.shop(surface)

    def shop_event(self,event):
        return self.commerce.event(event)
