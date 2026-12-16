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
        s=self.hud_scale_factor() if hasattr(self,"hud_scale_factor") else 1.0
        slot=max(34,round(48*s))
        gap=max(4,round(6*s))
        total=slot*9+gap*8
        skill_sz=max(38,round(54*s))
        skill_gap=max(8,round(12*s))
        combined=total+skill_gap+skill_sz
        left=max(round(14*s),(w-combined)//2)
        return pygame.Rect(left,h-round(30*s)-slot-round(5*s),total,slot+round(7*s))

    def skill_slot_rect(self):
        base=self.hotbar_rect()
        s=self.hud_scale_factor() if hasattr(self,"hud_scale_factor") else 1.0
        slot=max(34,round(48*s))
        skill_sz=max(38,round(54*s))
        skill_gap=max(8,round(12*s))
        y=base.y-(skill_sz-slot)//2
        return pygame.Rect(base.right+skill_gap,y,skill_sz,skill_sz)

    def quick_slot_rect(self,index):
        base=self.hotbar_rect()
        s=self.hud_scale_factor() if hasattr(self,"hud_scale_factor") else 1.0
        slot=max(34,round(48*s))
        gap=max(4,round(6*s))
        return pygame.Rect(base.x+index*(slot+gap),base.y,slot,slot)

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
        if not self.has_run and not getattr(self,"in_trial",False):
            return
        self.clean_loadout()
        s=self.hud_scale_factor() if hasattr(self,"hud_scale_factor") else 1.0
        f_sz=max(8,round(10*s))
        icon_sz=max(20,round(30*s))
        for index,key in enumerate(self.extra["hotbar"]):
            rect=self.quick_slot_rect(index)
            pygame.draw.rect(surface,(10,25,42),rect,border_radius=max(4,round(7*s)))
            pygame.draw.rect(surface,(72,107,135),rect,1,border_radius=max(4,round(7*s)))
            label(surface,str(index+1),(rect.x+round(7*s),rect.y+round(7*s)),GOLD,f_sz)
            if key:
                draw_item(surface,key,rect.center,icon_sz,self.elapsed)
                label(surface,self.extra["items"].get(key,0),(rect.right-round(8*s),rect.bottom-round(8*s)),WHITE,f_sz)
        self.draw_skill_slot(surface,s)

    def draw_skill_slot(self,surface,s=1.0):
        """RPG-style RMB Heavy Skill slot beside the quick-use hotbar with icon, corner timer & descending dim curtain."""
        from game.entities.ships import SHIPS
        from game.systems.heavy_weapons import HEAVY_SPECS, heavy_cost, draw_heavy_skill_icon
        rect=self.skill_slot_rect()
        rad=max(5,round(8*s))
        ship=SHIPS[self.ship_id]
        spec=HEAVY_SPECS[self.ship_id]
        cost=heavy_cost(self)
        cd=max(0.0,getattr(self,"heavy_cooldown",0.0))
        max_cd=max(0.1,getattr(self,"heavy_max_cooldown",spec["cooldown"]))
        active_tag=""
        active_col=ship["color"]
        if getattr(self,"lance_zone",None) is not None:
            active_tag="HOLD";active_col=(255,148,68)
        elif getattr(self,"prism_drag",None) is not None:
            active_tag="DRAG";active_col=(100,224,255)
        elif self.ship_id=="reaper" and getattr(self,"reaper_demon_time",0.0)>0:
            active_tag=f"{self.reaper_demon_time:.0f}s";active_col=(255,62,96)
        elif self.ship_id=="titan" and getattr(self,"titan_salvo_left",0)>0:
            active_tag=str(self.titan_salvo_left);active_col=(196,136,255)
        elif self.ship_id=="aegis" and getattr(self,"aegis_haste_time",0.0)>0:
            active_tag=f"{self.aegis_haste_time:.1f}";active_col=(105,195,255)
        enough_en=bool((getattr(self,"cheat_enabled",False) and getattr(self,"god_mode",False)) or (not self.energy_lock and self.energy>=cost))
        ready=cd<=0.01 and enough_en
        # Slot background
        pygame.draw.rect(surface,(12,26,44) if ready or active_tag else (9,18,32),rect,border_radius=rad)
        # Skill vector icon
        icon_col=active_col if active_tag else (ship["color"] if ready else tuple(max(55,c//2) for c in ship["color"]))
        draw_heavy_skill_icon(surface,rect.inflate(-round(6*s),-round(6*s)),self.ship_id,icon_col)
        # RPG cooldown descending dim overlay (fades down as skill recharges)
        if cd>0.01:
            ratio=max(0.0,min(1.0,cd/max_cd))
            shade_h=max(2,round(rect.height*ratio))
            overlay=pygame.Surface((rect.width,shade_h),pygame.SRCALPHA)
            overlay.fill((3,8,18,195))
            surface.blit(overlay,(rect.x,rect.y))
            edge_y=rect.y+shade_h
            if rect.y<edge_y<rect.bottom:
                pygame.draw.line(surface,(115,220,255),(rect.x+2,edge_y),(rect.right-2,edge_y),2)
        elif not enough_en and not active_tag:
            overlay=pygame.Surface(rect.size,pygame.SRCALPHA)
            overlay.fill((6,14,28,135))
            surface.blit(overlay,rect.topleft)
        # Outer glowing RPG frame
        border_col=active_col if active_tag else (GOLD if ready else (64,90,118))
        pygame.draw.rect(surface,border_col,rect,2 if (ready or active_tag) else 1,border_radius=rad)
        # Top-left keybind ("RMB")
        f_small=max(8,round(9*s))
        label(surface,"RMB",(rect.x+round(13*s),rect.y+round(8*s)),GOLD if ready or active_tag else MUTED,f_small)
        # Top-right cooldown or active countdown
        if cd>0.01:
            cd_txt=f"{cd:.1f}" if cd<10 else f"{int(cd+0.99)}"
            label(surface,cd_txt,(rect.right-round(13*s),rect.y+round(9*s)),WHITE,max(9,round(11*s)))
        elif active_tag:
            label(surface,active_tag,(rect.right-round(14*s),rect.y+round(9*s)),WHITE,max(8,round(10*s)))
        # Bottom-right energy cost
        cost_txt=f"{cost}+" if self.ship_id=="lance" else str(cost)
        label(surface,cost_txt,(rect.right-round(11*s),rect.bottom-round(8*s)),CYAN if enough_en else (255,112,112),f_small)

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
        label(surface,f"OWNED: {self.extra['items'].get(key,0)} (TYPE A NUMBER)",(r.centerx,r.y+53),MUTED,11)
        label(surface,str(self.drop_count),(r.centerx-22,r.y+91),WHITE,25)
        for x,title in ((18,"-"),(250,"+"),(294,"ALL")):
            self.button(surface,pygame.Rect(r.x+x,r.y+72,38,34),title,GOLD,True,screen_space=True)
        self.button(surface,pygame.Rect(r.x+18,r.y+133,148,36),"DROP",GOLD,True,screen_space=True)
        self.button(surface,pygame.Rect(r.x+184,r.y+133,148,36),"CANCEL",CYAN,True,screen_space=True)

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
        if event.type==pygame.MOUSEBUTTONUP:
            self.card_panels.capture=False
            if event.button==1 and self.drag_candidate:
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
        if event.type==pygame.KEYDOWN:
            fixed_slots=(pygame.K_1,pygame.K_2,pygame.K_3,pygame.K_4,pygame.K_5,pygame.K_6,pygame.K_7,pygame.K_8,pygame.K_9)
            keypad_slots=(pygame.K_KP1,pygame.K_KP2,pygame.K_KP3,pygame.K_KP4,pygame.K_KP5,pygame.K_KP6,pygame.K_KP7,pygame.K_KP8,pygame.K_KP9)
            slot_idx=(fixed_slots.index(event.key) if event.key in fixed_slots else
                      keypad_slots.index(event.key) if event.key in keypad_slots else None)
            if (self.info_panel=="inventory" and self.inventory_tab=="items" and self.inventory_selected in ITEMS
                    and slot_idx is not None):
                self.assign_item(slot_idx,self.inventory_selected)
                return True
            if slot_idx is not None:
                self.use_item(self.extra["hotbar"][slot_idx])
                return True
            if self.info_panel=="inventory" and event.key in (pygame.K_PAGEUP,pygame.K_PAGEDOWN):
                self.inventory_page=max(0,self.inventory_page+(-1 if event.key==pygame.K_PAGEUP else 1))
                return True
        p=self.mouse_position(getattr(event,"pos",None))
        if self.info_panel=="inventory" and event.type==pygame.MOUSEBUTTONDOWN and event.button==1:
            for index in range(9):
                if self.quick_slot_rect(index).collidepoint(p):
                    self.card_panels.capture=True
                    key=self.extra["hotbar"][index]
                    if key and self.extra["items"].get(key,0):
                        self.drag_candidate=key;self.drag_origin=index;self.drag_start=p.copy()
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
        is_parts=getattr(self,"station_vendor_kind","parts" if self.station_vendor<4 else "merchant")=="parts"
        names=("parts",) if is_parts else ("serums","equipment")
        return {name:pygame.Rect(60+index*274,135,264,32) for index,name in enumerate(names)}

    def draw_expanded_shop(self,surface):
        self.commerce.shop(surface)

    def shop_event(self,event):
        return self.commerce.event(event)
