"""Golden supplies exclusive to the two timed salvage levels per chapter."""
import random
from functools import lru_cache
import pygame
from game.entities.loot import SupplyCrate
from game.entities.content import label
from game.rendering.effects import draw_neon_halo

V=pygame.Vector2
SIZES=("small","medium","large")
WEIGHTS=(72,23,5)
CREDITS={"small":(1,20),"medium":(40,70),"large":(100,200)}


@lru_cache(maxsize=3)
def golden_sprite(size):
    radius={"small":17,"medium":26,"large":37}[size]
    image=pygame.Surface((radius*2+16,radius*2+16),pygame.SRCALPHA)
    center=V(image.get_rect().center)
    corners=[center+V(radius,0).rotate(22.5+i*45) for i in range(8)]
    pygame.draw.polygon(image,(37,29,20),corners)
    pygame.draw.polygon(image,(255,211,80),corners,3)
    pygame.draw.rect(image,(255,238,153),(* (center-V(radius*.5)),radius,radius),2,border_radius=3)
    for sign in (-1,1):
        pygame.draw.line(image,(255,184,55),center+V(sign*radius*.7,-radius*.65),center+V(sign*radius*.7,radius*.65),3)
    pygame.draw.circle(image,(255,246,199),center,3)
    return image


class GoldenSupply(SupplyCrate):
    def __init__(self,key,position,size,chapter=0):
        super().__init__(key,position)
        self.bonus=True
        self.size=size
        self.radius={"small":17,"medium":26,"large":37}[size]
        self.hp=self.max_hp={"small":65,"medium":190,"large":440}[size]*(1+chapter*.32)
        self.color=(255,214,83)
        self.sprite=golden_sprite(size)
        self.velocity=V(random.uniform(-32,32),random.uniform(-32,32))

    def drift(self,dt):
        self.age+=dt
        self.pos+=self.velocity*dt
        self.angle+=dt*12

    def draw(self,surface,camera=V()):
        if self.hp<=0:
            return
        p=self.pos-camera
        draw_neon_halo(surface,p,self.color,self.radius*2.2,125)
        image=pygame.transform.rotate(self.sprite,self.angle)
        surface.blit(image,image.get_rect(center=p))
        label(surface,self.size.upper(),p+V(0,-self.radius-13),self.color,10)
        if self.hp<self.max_hp:
            rect=pygame.Rect(p.x-self.radius,p.y+self.radius+7,self.radius*2,4)
            pygame.draw.rect(surface,(60,50,28),rect)
            rect.width=round(rect.width*self.hp/self.max_hp)
            pygame.draw.rect(surface,self.color,rect)


def update_bonus(game,dt):
    world=game.arena
    world.bonus_crates=[crate for crate in world.bonus_crates if crate.hp>0
                        and (crate.pos-game.player).length_squared()<1550**2]
    for crate in world.bonus_crates:
        crate.drift(dt)
    game.spawn_timer-=dt
    if game.stage_timer<game.stage.duration and game.spawn_timer<=0 and len(world.bonus_crates)<26:
        half=V(game.world_view_size())*.5
        for _ in range(2):
            size=random.choices(SIZES,weights=WEIGHTS,k=1)[0]
            margin={"small":36,"medium":46,"large":58}[size]
            edge=random.randrange(4)
            if edge==0:    # Left edge drifting right
                point=game.player+V(-half.x-margin, random.uniform(-half.y*.85, half.y*.85))
            elif edge==1:  # Right edge drifting left
                point=game.player+V(half.x+margin, random.uniform(-half.y*.85, half.y*.85))
            elif edge==2:  # Top edge drifting down
                point=game.player+V(random.uniform(-half.x*.85, half.x*.85), -half.y-margin)
            else:          # Bottom edge drifting up
                point=game.player+V(random.uniform(-half.x*.85, half.x*.85), half.y+margin)
            target=game.player+V(random.uniform(-half.x*.45, half.x*.45), random.uniform(-half.y*.45, half.y*.45))
            inward=target-point
            speed=random.uniform(58, 102)
            key=f"gold:{game.stage_index}:{game.total_spawned}"
            crate=GoldenSupply(key,point,size,game.stage.chapter)
            crate.velocity=(inward.normalize()*speed) if inward.length_squared() else V(speed,0)
            world.bonus_crates.append(crate)
            game.total_spawned+=1
        game.spawn_timer=.68
    if game.stage_timer>=game.stage.duration:
        game.finish_level()


def reward_bonus(game,crate):
    from game.systems.progression import PART_KEYS
    value=random.randint(*CREDITS[crate.size])
    # Existing loose-credit serialization uses bounded stacks of at most 100.
    while value:
        amount=min(100,value)
        game.add_world_loot(crate.pos+V(random.uniform(-12,12),0),"credits",amount)
        value-=amount
    if random.random()<.01:
        game.add_world_loot(crate.pos+V(24,0),"part",1,random.choice(sorted(PART_KEYS)))
