"""Live, paged visual card decks for cargo and installed systems."""
import math
import pygame
from game.systems.progression import UPGRADES, PART_TYPES, PART_NAMES
from game.entities.ships import SHIPS

WHITE = (229, 245, 255)
MUTED = (123, 148, 174)
CYAN = (87, 223, 235)
SAFE = (106, 237, 171)
RISK = (255, 184, 98)
GOLD = (255, 216, 104)


class CardPanels:
    PAGE_SIZE = 12

    def __init__(self, game):
        self.game = game
        self.font = pygame.font.SysFont("consolas", 12, bold=True)
        self.small = pygame.font.SysFont("consolas", 11, bold=True)
        self.micro = pygame.font.SysFont("consolas", 10, bold=True)
        self.heading = pygame.font.SysFont("consolas", 21, bold=True)
        self.detail = pygame.font.SysFont("consolas", 13, bold=True)
        self.state = {}
        self.capture = False

    def rect(self, size):
        if self.game.info_panel == "upgrades":
            return pygame.Rect((size[0] - 820) // 2, (size[1] - 530) // 2, 820, 530)
        return pygame.Rect(size[0] - 600, 126, 576, 472)

    def current(self):
        return self.state.setdefault(self.game.info_panel, dict(page=0, catalog=False, selected=None))

    def all_entries(self):
        if self.game.info_panel == "inventory":
            return [f"{ship}:{kind}" for ship in SHIPS if ship != "falcon" for kind in PART_TYPES]
        return list(UPGRADES)

    def owned(self, key):
        if self.game.info_panel == "inventory":
            return self.game.profile["components"].get(key, 0) + self.game.cargo.get(key, 0)
        return self.game.perks.get(key, 0)

    def entries(self):
        entries = self.all_entries()
        if self.game.info_panel == "upgrades":
            return [key for key in entries if self.owned(key)]
        return entries if self.current()["catalog"] else [key for key in entries if self.owned(key)]

    def page_size(self):
        return 8 if self.game.info_panel == "upgrades" else self.PAGE_SIZE

    def page_count(self):
        return max(1, math.ceil(len(self.entries()) / self.page_size()))

    def visible(self):
        state = self.current()
        state["page"] = min(max(0, state["page"]), self.page_count() - 1)
        start = state["page"] * self.page_size()
        return self.entries()[start:start + self.page_size()]

    @staticmethod
    def controls(rect):
        return dict(close=pygame.Rect(rect.right - 32, rect.y + 12, 20, 20),
                    owned=pygame.Rect(rect.x + 18, rect.y + 43, 120, 23),
                    catalog=pygame.Rect(rect.x + 146, rect.y + 43, 118, 23),
                    previous=pygame.Rect(rect.right - 111, rect.y + 43, 25, 23),
                    next=pygame.Rect(rect.right - 43, rect.y + 43, 25, 23))

    def card_rect(self, rect, index):
        if self.game.info_panel == "upgrades":
            return pygame.Rect(rect.x + 20 + index % 2 * 396, rect.y + 88 + index // 2 * 88, 384, 80)
        return pygame.Rect(rect.x + 20 + index % 4 * 136, rect.y + 81 + index // 4 * 110, 128, 106)

    def toggle(self, name):
        self.capture = False
        self.game.drag_item = None
        self.game.drag_candidate=self.game.drag_origin=self.game.drag_start=None
        self.game.drop_quantity=None
        self.game.inventory_selected = None
        if self.game.info_panel == name:
            self.game.info_panel = ""
        else:
            self.game.info_panel = name
            self.state[name] = dict(page=0, catalog=False, selected=None)
            self.game.charge_time = 0
            self.game.beam_end = None
            self.game.audio.set_laser(False)

    def flip(self, amount):
        state = self.current()
        state["page"] = max(0, min(self.page_count() - 1, state["page"] + amount))
        state["selected"] = None

    def blocks_fire(self):
        if self.game.info_panel:
            return True
        if self.game.mode in ("playing","rest"):
            mouse = self.game.mouse_position()
            if self.game.hotbar_rect().collidepoint(mouse) or self.game.bind_slot is not None:
                return True
            if self.game.info_panel == "inventory":
                return self.capture or self.game.inventory_rect().collidepoint(mouse)
        return self.capture or self.game.info_panel == "upgrades" or bool(self.game.info_panel and
                                    self.rect(self.game.world_size()).collidepoint(self.game.mouse_position()))

    def handle(self, event):
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.capture = False
        if not self.game.info_panel or self.game.mode not in ("playing", "rest"):
            return False
        if self.game.info_panel in ("inventory","character","help"):
            return False
        rect = self.rect(self.game.world_size())
        position = self.game.mouse_position(getattr(event, "pos", None))
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_PAGEUP, pygame.K_PAGEDOWN):
            self.flip(-1 if event.key == pygame.K_PAGEUP else 1)
            return True
        if event.type == pygame.MOUSEWHEEL and rect.collidepoint(position):
            self.flip(-event.y)
            return True
        if event.type == pygame.MOUSEBUTTONDOWN and rect.collidepoint(position):
            if event.button in (4, 5):
                self.flip(-1 if event.button == 4 else 1)
                return True
            if event.button != 1:
                return True
            self.capture = True
            controls = self.controls(rect)
            for name in (("close", "previous", "next") if self.game.info_panel == "upgrades" else ("close", "owned", "catalog", "previous", "next")):
                if not controls[name].collidepoint(position):
                    continue
                if name == "close":
                    self.game.info_panel = ""
                elif name in ("owned", "catalog"):
                    self.current().update(catalog=name == "catalog", page=0, selected=None)
                else:
                    self.flip(-1 if name == "previous" else 1)
                return True
            for index, key in enumerate(self.visible()):
                if self.card_rect(rect, index).collidepoint(position):
                    self.current()["selected"] = key
                    break
            return True
        return False

    @staticmethod
    def label(surface, value, font, color, center=None, pos=None):
        image = font.render(str(value), True, color)
        rect = image.get_rect(center=center) if center is not None else image.get_rect(topleft=pos)
        surface.blit(image, rect)

    def wrap(self, surface, value, font, color, rect, max_lines=2):
        lines, line = [], ""
        for word in value.split():
            candidate = (line + " " + word).strip()
            if font.size(candidate)[0] > rect.width and line:
                lines.append(line)
                line = word
            else:
                line = candidate
        if line:
            lines.append(line)
        for index, value in enumerate(lines[:max_lines]):
            self.label(surface, value, font, color, pos=(rect.x, rect.y + index * 13))

    def chip(self, surface, rect, value, color, selected=False):
        pygame.draw.rect(surface, (25, 52, 70) if selected else (14, 31, 48), rect, border_radius=5)
        pygame.draw.rect(surface, color if selected else (47, 71, 91), rect, 1, border_radius=5)
        self.label(surface, value, self.small, WHITE if selected else color, center=rect.center)

    def draw_card(self, surface, rect, key, hovered, selected):
        inventory = self.game.info_panel == "inventory"
        active = bool(self.owned(key))
        if inventory:
            ship, kind = key.split(":")
            color = SHIPS[ship]["color"]
        else:
            color = UPGRADES[key]["color"]
        pygame.draw.rect(surface, (23, 43, 61) if hovered else (13, 29, 45), rect, border_radius=9)
        pygame.draw.rect(surface, WHITE if hovered else color if active or selected else (48, 65, 84),
                         rect, 2 if hovered or selected else 1, border_radius=9)
        pygame.draw.circle(surface, tuple(c // 9 for c in color), (rect.centerx, rect.y + 34), 29)
        self.game.icons.draw(surface, "components" if inventory else "upgrades", key,
                             (rect.centerx, rect.y + 34), 64, dim=not active and not hovered and not selected)
        badge = pygame.Rect(rect.right - 34, rect.y + 5, 28, 15)
        pygame.draw.rect(surface, (7, 18, 32), badge, border_radius=4)
        if inventory:
            self.label(surface, f"T{SHIPS[ship]['tier']}", self.micro, color if active else MUTED, center=badge.center)
            self.label(surface, SHIPS[ship]["name"], self.small, WHITE if active else MUTED,
                       center=(rect.centerx, rect.y + 69))
            self.label(surface, {"chassis": "HULL FRAME", "weapon": "WEAPON ARRAY", "core": "POWER CORE"}[kind],
                       self.micro, color if active else MUTED, center=(rect.centerx, rect.y + 82))
            bank = self.game.profile["components"].get(key, 0)
            risk = self.game.cargo.get(key, 0)
            left = pygame.Rect(rect.x + 5, rect.bottom - 15, 55, 12)
            right = pygame.Rect(rect.x + 66, rect.bottom - 15, 57, 12)
            pygame.draw.rect(surface, (12, 48, 37) if bank else (17, 32, 42), left, border_radius=3)
            pygame.draw.rect(surface, (57, 37, 24) if risk else (17, 32, 42), right, border_radius=3)
            self.label(surface, f"S {bank}", self.micro, SAFE if bank else MUTED, center=left.center)
            self.label(surface, f"R +{risk}", self.micro, RISK if risk else MUTED, center=right.center)
        else:
            perk, rank = UPGRADES[key], self.game.perks.get(key, 0)
            maximum = rank == perk["limit"]
            self.label(surface, "MAX" if maximum else f"{rank}/{perk['limit']}", self.micro,
                       GOLD if maximum else color if active else MUTED, center=badge.center)
            self.label(surface, perk["name"], self.small, WHITE if active else MUTED,
                       center=(rect.centerx, rect.y + 75))
            total = perk["limit"]
            left = rect.centerx - (total * 8 + (total - 1) * 3) // 2
            for index in range(total):
                pip = pygame.Rect(left + index * 11, rect.y + 92, 8, 5)
                pygame.draw.rect(surface, GOLD if maximum else color if index < rank else (40, 56, 73), pip, border_radius=2)
            if selected:
                pygame.draw.line(surface, color, (rect.x + 8, rect.bottom - 2), (rect.right - 8, rect.bottom - 2), 2)

    def detail_text(self, key):
        if self.game.info_panel == "inventory":
            ship, kind = key.split(":")
            safe = self.game.profile["components"].get(key, 0)
            risk = self.game.cargo.get(key, 0)
            purpose = {"chassis": "Armored frame and structural plates", "weapon": "Primary weapon assembly",
                       "core": "Power reactor and energy couplings"}[kind]
            return (f"{SHIPS[ship]['name']} / {PART_NAMES[kind]}",
                    f"{purpose}. Secured: {safe}; carried at risk: {risk}. Unlock needs 1 frame, 1 weapon and 1 core for this hull.")
        perk, rank = UPGRADES[key], self.game.perks.get(key, 0)
        return f"{perk['name']} / RANK {rank}/{perk['limit']}", perk["text"]

    def draw(self, surface):
        if not self.game.info_panel:
            return
        if self.game.info_panel == "upgrades":
            self.draw_installed(surface)
            return
        rect = self.rect(surface.get_size())
        state = self.current()
        inventory = self.game.info_panel == "inventory"
        pygame.draw.rect(surface, (8, 21, 38), rect, border_radius=13)
        pygame.draw.rect(surface, (54, 126, 149), rect, 2, border_radius=13)
        self.game.icons.draw(surface, "utility" if inventory else "upgrades",
                             "cargo" if inventory else "damage", (rect.x + 28, rect.y + 21), 28)
        self.label(surface, "CARGO / B" if inventory else "SYSTEMS / U", self.heading, CYAN,
                   pos=(rect.x + 49, rect.y + 9))
        if inventory:
            self.game.icons.draw(surface, "utility", "credits", (rect.right - 174, rect.y + 21), 22)
            self.label(surface, f"{self.game.wallet():,} CR", self.font, GOLD, pos=(rect.right - 157, rect.y + 15))
        else:
            self.label(surface, f"{sum(bool(r) for r in self.game.perks.values())} INSTALLED", self.small, GOLD,
                       pos=(rect.right - 155, rect.y + 16))
        controls = self.controls(rect)
        count = len([key for key in self.all_entries() if self.owned(key)])
        self.chip(surface, controls["owned"], f"OWNED {count}" if inventory else f"INSTALLED {count}", CYAN, not state["catalog"])
        self.chip(surface, controls["catalog"], "ALL PARTS" if inventory else "ALL SYSTEMS", MUTED, state["catalog"])
        visible = self.visible()
        self.chip(surface, controls["previous"], "<", CYAN)
        self.chip(surface, controls["next"], ">", CYAN)
        self.label(surface, f"{state['page'] + 1}/{self.page_count()}", self.small, WHITE,
                   center=(rect.right - 64, rect.y + 55))
        self.chip(surface, controls["close"], "X", MUTED)
        if inventory:
            status = f"BANK {self.game.profile['parts']} / RUN +{self.game.currency} / BANK USED {self.game.spent}  |  S: SAFE / R: RISK"
        else:
            status = "RANK PIPS / GOLD = MAX  |  WHEEL OR PGUP/DN  |  LIVE - ESC TO PAUSE"
        self.label(surface, status, self.micro, MUTED, pos=(rect.x + 19, rect.y + 71))
        mouse = self.game.mouse_position()
        hovered = None
        for index, key in enumerate(visible):
            card = self.card_rect(rect, index)
            hover = card.collidepoint(mouse)
            if hover:
                hovered = key
            self.draw_card(surface, card, key, hover, key == state["selected"])
        if not visible:
            self.game.icons.draw(surface, "utility" if inventory else "upgrades", "cargo" if inventory else "laser",
                                 (rect.centerx, rect.y + 205), 108, dim=True)
            self.label(surface, "NO PARTS ABOARD" if inventory else "NO SYSTEMS INSTALLED", self.heading, MUTED,
                       center=(rect.centerx, rect.y + 294))
            self.wrap(surface, "Visit station merchants and buy ship parts. Use ALL PARTS to preview the catalog." if inventory else
                      "Choose upgrades when gaining XP. Use ALL SYSTEMS to preview their artwork and effects.",
                      self.detail, MUTED, pygame.Rect(rect.x + 48, rect.y + 329, rect.width - 96, 42), 3)
        detail_key = hovered or (state["selected"] if state["selected"] in visible else None) or (visible[0] if visible else None)
        pygame.draw.line(surface, (35, 61, 80), (rect.x + 18, rect.bottom - 60), (rect.right - 18, rect.bottom - 60))
        if detail_key:
            heading, description = self.detail_text(detail_key)
            self.label(surface, heading, self.detail, WHITE, pos=(rect.x + 18, rect.bottom - 49))
            self.wrap(surface, description, self.small, MUTED, pygame.Rect(rect.x + 18, rect.bottom - 31, rect.width - 36, 27))
        else:
            self.wrap(surface, "S = secured parts. R = run cargo; retreat to keep it. Cards never spend or equip anything." if inventory else
                      "The battle keeps running. Close with U or X; open Settings with ESC to pause.",
                      self.small, GOLD, pygame.Rect(rect.x + 18, rect.bottom - 44, rect.width - 36, 32))

    def draw_installed(self, surface):
        rect = self.rect(surface.get_size())
        shade = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        shade.fill((0, 4, 12, 100))
        surface.blit(shade, (0, 0))
        pygame.draw.rect(surface, (8, 19, 35), rect, border_radius=14)
        pygame.draw.rect(surface, (77, 174, 202), rect, 2, border_radius=14)
        self.label(surface, "INSTALLED SYSTEMS / U", self.heading, CYAN, pos=(rect.x+22, rect.y+18))
        self.label(surface, f"{len(self.entries())} SYSTEMS / {sum(self.game.perks.values())} TOTAL RANKS",
                   self.detail, GOLD, pos=(rect.x+22,rect.y+52))
        controls = self.controls(rect)
        for key, label in (("close","X"),("previous","<"),("next",">")):
            self.chip(surface, controls[key], label, CYAN)
        self.label(surface, f"{self.current()['page']+1}/{self.page_count()}", self.small, WHITE,
                   center=(rect.right-64, rect.y+55))
        selected = None
        mouse = self.game.mouse_position()
        for index, key in enumerate(self.visible()):
            card = self.card_rect(rect,index)
            perk, rank = UPGRADES[key], self.game.perks[key]
            color = perk["color"]
            hover = card.collidepoint(mouse)
            pygame.draw.rect(surface,(20,43,63) if hover else (13,29,45),card,border_radius=8)
            pygame.draw.rect(surface,WHITE if hover else color,card,2,border_radius=8)
            self.game.icons.draw(surface,"upgrades",key,(card.x+38,card.centery),62)
            self.label(surface,perk["name"],self.detail,WHITE,pos=(card.x+78,card.y+10))
            self.label(surface,f"RANK {rank}/{perk['limit']}" + (" / MAX" if rank==perk["limit"] else ""),
                       self.small,GOLD if rank==perk["limit"] else color,pos=(card.x+78,card.y+30))
            for pip in range(perk["limit"]):
                pygame.draw.rect(surface,color if pip<rank else (39,55,73),(card.x+78+pip*18,card.y+56,13,5))
            if hover or key==self.current()["selected"]:
                selected=key
        if not self.entries():
            self.label(surface,"NO UPGRADES INSTALLED",self.heading,MUTED,center=(rect.centerx,rect.y+240))
            self.label(surface,"Choose an upgrade when gaining an XP level.",self.detail,MUTED,
                       center=(rect.centerx,rect.y+279))
        if selected:
            title,description=self.detail_text(selected)
            self.label(surface,title,self.detail,WHITE,pos=(rect.x+22,rect.bottom-73))
            self.wrap(surface,description,self.detail,MUTED,pygame.Rect(rect.x+22,rect.bottom-49,rect.width-44,30),2)
        else:
            self.label(surface,"ONLY YOUR CHOSEN UPGRADES / WHEEL OR PGUP-DN TO CHANGE PAGE",
                       self.small,MUTED,pos=(rect.x+22,rect.bottom-60))
        self.label(surface,"LIVE BATTLE / U CLOSE / ESC SETTINGS TO PAUSE",self.small,GOLD,
                   center=(rect.centerx,rect.bottom-15))
