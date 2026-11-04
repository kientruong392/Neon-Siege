"""Dedicated supply freighter, distinct from the smaller part brokers."""
from functools import lru_cache
import math
import pygame
from game.entities.content import draw_item
from game.rendering.effects import draw_neon_halo, draw_exhaust
from game.rendering.assets import load_sprite

V=pygame.Vector2
GOLD=(255,208,111)
TEAL=(89,232,228)
WHITE=(228,248,255)


@lru_cache(maxsize=1)
def freighter_sprite():
    return load_sprite("ships/supply_freighter.png", _render_freighter_sprite)


def _render_freighter_sprite():
    image=pygame.Surface((380,350),pygame.SRCALPHA)
    center=V(190,175)
    def points(values):return [center+V(value) for value in values]
    draw_neon_halo(image,center,GOLD,153,72)
    # Wide cargo outriggers, articulated docking arms and four separate drives.
    for sign in (-1,1):
        wing=[(sign*x,y) for x,y in ((34,-92),(99,-114),(150,-58),(160,82),(113,125),(48,94))]
        pygame.draw.polygon(image,(30,48,63),points(wing))
        pygame.draw.polygon(image,GOLD,points(wing),2)
        pygame.draw.lines(image,TEAL,False,points([(sign*56,-69),(sign*122,-48),(sign*139,71),(sign*105,101)]),2)
        for row in range(4):
            rect=pygame.Rect(center.x+sign*104-23,center.y-61+row*39,46,31)
            pygame.draw.rect(image,(13,32,46),rect,border_radius=5)
            pygame.draw.rect(image,TEAL if row%2 else GOLD,rect,2,border_radius=5)
            for x in (11,22,33):
                pygame.draw.line(image,(102,133,153),(rect.x+x,rect.y+7),(rect.x+x,rect.bottom-7),1)
            pygame.draw.line(image,WHITE,(rect.x+6,rect.y+4),(rect.x+18,rect.y+4),2)
        for x,y in ((59,102),(127,105)):
            rect=pygame.Rect(center.x+sign*x-12,center.y+y,24,35)
            pygame.draw.rect(image,(18,43,64),rect,border_radius=5)
            pygame.draw.rect(image,TEAL,rect,2,border_radius=5)
            pygame.draw.rect(image,WHITE,(rect.x+5,rect.bottom-7,14,4))
        arm=points([(sign*46,-80),(sign*67,-138),(sign*106,-147),(sign*131,-122)])
        pygame.draw.lines(image,(39,61,79),False,arm,8)
        pygame.draw.lines(image,GOLD,False,arm,2)
        for p in arm[1:-1]:pygame.draw.circle(image,WHITE,p,4,1)
    hull=points([(0,-154),(37,-116),(51,-60),(45,51),(31,124),(-31,124),(-45,51),(-51,-60),(-37,-116)])
    pygame.draw.polygon(image,(20,37,55),hull)
    pygame.draw.polygon(image,GOLD,hull,3)
    pygame.draw.polygon(image,(24,97,126),points([(0,-127),(25,-90),(19,-62),(-19,-62),(-25,-90)]))
    pygame.draw.lines(image,WHITE,True,points([(0,-127),(25,-90),(19,-62),(-19,-62),(-25,-90)]),2)
    for sign in (-1,1):
        pygame.draw.lines(image,TEAL,False,points([(sign*30,-47),(sign*32,43),(sign*19,96)]),2)
        for y in (-28,-11,6,23):
            pygame.draw.line(image,GOLD,center+V(sign*22,y),center+V(sign*10,y),2)
    # Orbital trade crest and an illuminated loading elevator.
    badge=center+V(0,50)
    pygame.draw.circle(image,TEAL,badge,24,2)
    pygame.draw.polygon(image,WHITE,[badge+V(15,0).rotate(index*72-90) for index in range(5)],2)
    pygame.draw.circle(image,GOLD,badge,8)
    for y in (91,103,115):pygame.draw.line(image,WHITE,center+V(-16,y),center+V(16,y),2)
    return image


def draw_freighter(surface,point,time):
    p=V(point)
    forward=V(0,-1)
    draw_exhaust(surface,p,forward,TEAL,rear=137,lateral=126,length=22+7*math.sin(time*4),width=4)
    draw_exhaust(surface,p,forward,GOLD,rear=135,lateral=59,length=28,width=3)
    image=freighter_sprite()
    surface.blit(image,image.get_rect(center=p))
    for sign,key in ((-1,"heal_short"),(1,"tesla_trap")):
        q=p+V(sign*74,-12+math.sin(time*1.7)*4)
        draw_neon_halo(surface,q,TEAL,32,100)
        draw_item(surface,key,q,39,time)
        for offset in (-22,22):pygame.draw.line(surface,TEAL,q+V(offset,-23),q+V(offset,23),1)
    for sign in (-1,1):
        lamp=p+V(sign*149,55)
        draw_neon_halo(surface,lamp,GOLD,17,round(90+40*math.sin(time*3+sign)))
        pygame.draw.circle(surface,WHITE,lamp,3)
