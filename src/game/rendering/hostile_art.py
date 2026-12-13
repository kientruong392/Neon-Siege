"""Animated neon silhouettes that expose a hostile's combat role at a glance."""
import math
import pygame
from game.entities.content import label

V=pygame.Vector2
WHITE=(230,247,255)
GOLD=(255,222,110)


def draw_hostile_details(surface, actor, pos, attack):
    r=actor.radius
    forward=actor.facing
    side=forward.rotate(90)
    c=actor.color
    t=actor.age
    def line(a,b,width=2,color=c):
        pygame.draw.line(surface,color,pos+forward*a[0]+side*a[1],pos+forward*b[0]+side*b[1],width)
    if attack in ("runner","charge","reaver"):
        for sign in (-1,1):
            line((-r*.7,sign*r*.65),(r*.7,sign*r*.3),3)
            line((-r,sign*r*.85),(-r*.3,sign*r*.4),2,WHITE)
    elif attack in ("turret","drill","heat_beam"):
        line((0,0),(r*1.65,0),5)
        line((r*.5,-r*.35),(r*1.4,-r*.35))
        if actor.warning:
            pygame.draw.line(surface,GOLD,pos,pos+actor.locked_direction*min(330,140+r*3),1)
    elif attack in ("shield","custodian","guardian"):
        angle=math.atan2(-forward.y,forward.x)
        pygame.draw.arc(surface,(112,184,255) if actor.protected else (58,75,100),
                        (pos.x-r-7,pos.y-r-7,r*2+14,r*2+14),angle-.9,angle+.9,4)
        for sign in (-1,1):
            line((-r*.4,sign*r*.8),(r*.5,sign*r*.75),3)
    elif attack=="repair":
        pygame.draw.line(surface,(110,255,166),pos-V(7,0),pos+V(7,0),3)
        pygame.draw.line(surface,(110,255,166),pos-V(0,7),pos+V(0,7),3)
        for sign in (-1,1):
            pygame.draw.circle(surface,c,pos+side*sign*(r+3),4,2)
    elif attack in ("crawler","armor","bulwark"):
        for sign in (-1,1):
            for i in (-1,0,1):
                line((i*r*.5,sign*r*.6),(i*r*.5-r*.3,sign*r*1.25),3)
        if actor.armor_hp>0:
            pygame.draw.arc(surface,GOLD,(pos.x-r-5,pos.y-r-5,r*2+10,r*2+10),
                            0,math.tau*actor.armor_hp/max(1,actor.max_armor),3)
    elif attack=="bomber":
        for sign in (-1,1):
            pygame.draw.circle(surface,GOLD,pos+side*sign*r*.65,5,2)
    elif attack in ("crystal","interdictor"):
        for i in range(4):
            vector=V(r+4,0).rotate(i*90+t*20)
            pygame.draw.polygon(surface,c,[pos+vector*1.25,pos+vector.rotate(12),pos+vector*.65,pos+vector.rotate(-12)],2)
    elif attack in ("plasma","splitter","manta"):
        for sign in (-1,1):
            wing=[pos+side*sign*r*1.4,pos+forward*r*.65,pos-forward*r*.65+side*sign*r*.8]
            pygame.draw.polygon(surface,c,wing,2)
        pygame.draw.circle(surface,WHITE,pos,max(3,round(r*.22+math.sin(t*5)*2)),1)
    elif attack in ("lightning","weaver"):
        points=[pos+V((i-2)*r*.6,math.sin(t*6+i)*r*.5) for i in range(5)]
        pygame.draw.lines(surface,WHITE,False,points,3)
    elif attack in ("hunter","jumper","wraith"):
        for sign in (-1,1):
            pygame.draw.ellipse(surface,c,(pos.x+sign*r*.75-r*.2,pos.y-r*.8,r*.4,r*1.6),2)
        if actor.warning:
            destination=actor.teleport_target-actor.pos+pos
            pygame.draw.circle(surface,GOLD,destination,actor.radius+8,2)
    elif attack=="leech":
        line((r*.4,-r*.7),(r*1.3,-r*.4),3)
        line((r*.4,r*.7),(r*1.3,r*.4),3)
        if actor.warning:
            label(surface,"DRAIN",pos+V(0,-r-17),GOLD,10)
    elif attack in ("magma","juggernaut"):
        for i in range(5):
            point=pos+V(r*.6,0).rotate(i*72+t*35)
            pygame.draw.circle(surface,(255,213,101),point,3)
    elif attack in ("radiation","harbinger"):
        for i in range(3):
            angle=i*math.tau/3+t*.3
            pygame.draw.arc(surface,GOLD,(pos.x-r*.7,pos.y-r*.7,r*1.4,r*1.4),angle,angle+.65,4)
    elif attack=="shockwave":
        for radius in (r*.55,r*.85+math.sin(t*4)*3):
            pygame.draw.circle(surface,c,pos,max(1,round(radius)),2)
    elif attack in ("gravity","singularity","gravity_reaper"):
        pygame.draw.circle(surface,(4,2,13),pos,max(4,round(r*.5)))
        pygame.draw.ellipse(surface,c,(pos.x-r*1.4,pos.y-r*.35,r*2.8,r*.7),2)
    elif attack=="stealth":
        for sign in (-1,1):
            line((-r,sign*r*.7),(r*1.2,0),2)
    else:  # patrol engine forks
        for sign in (-1,1):
            line((-r*.7,sign*r*.7),(-r*.1,sign*r*.7),3)
    if actor.warning:
        pygame.draw.circle(surface,GOLD,pos,r+8,1)


def draw_midpoint_boss(surface,boss,pos):
    r=boss.radius
    c=boss.color
    dark=(230,45,70) if boss.hit_flash>0 else tuple(x//6 for x in c)
    t=boss.age
    if boss.chapter==0:
        hull=[pos+V(x,y)*r for x,y in ((0,-1),(.75,-.4),(.65,.7),(0,1.1),(-.65,.7),(-.75,-.4))]
        pygame.draw.polygon(surface,dark,hull)
        pygame.draw.polygon(surface,c,hull,3)
        for sign in (-1,1):
            p=pos+V(sign*r*1.25,0)
            pygame.draw.line(surface,c,pos,p,6)
            pygame.draw.rect(surface,dark,(p.x-13,p.y-22,26,44))
            pygame.draw.rect(surface,c,(p.x-13,p.y-22,26,44),3)
    elif boss.chapter==1:
        for i in range(3):
            axis=V(1,0).rotate(i*120+t*24)
            tip=pos+axis*r*1.5
            points=[pos+axis*r*.3,tip,tip-axis.rotate(90)*r*.5]
            pygame.draw.polygon(surface,dark,points)
            pygame.draw.polygon(surface,c,points,3)
            pygame.draw.line(surface,WHITE,tip-axis*r*.4,tip,3)
    elif boss.chapter==2:
        for i in range(3):
            axis=V(1,0).rotate(i*120+t*18)
            side=axis.rotate(90)
            points=[pos+axis*r*.35,pos+axis*r*1.6+side*r*.45,pos+axis*r*.9-side*r*.65]
            pygame.draw.polygon(surface,dark,points)
            pygame.draw.polygon(surface,c,points,3)
            pygame.draw.circle(surface,WHITE,pos+axis*r,4)
    elif boss.chapter==3:
        for sign in (-1,1):
            points=[pos+V(sign*x,y)*r for x,y in ((.4,-.6),(1.5,-.8),(1.4,.6),(.5,.8))]
            pygame.draw.polygon(surface,dark,points)
            pygame.draw.polygon(surface,c,points,3)
        pygame.draw.rect(surface,dark,(pos.x-16,pos.y-r*1.4,32,r*2.7))
        pygame.draw.rect(surface,c,(pos.x-16,pos.y-r*1.4,32,r*2.7),3)
        pygame.draw.line(surface,WHITE,pos-V(0,r*1.4),pos+V(0,r*.7),5)
    else:
        for sign in (-1,1):
            p=pos+V(sign*r*1.15,0)
            pygame.draw.ellipse(surface,c,(p.x-17,p.y-r*.9,34,r*1.8),3)
            pygame.draw.line(surface,c,pos,p,3)
        points=[pos+V(r,0).rotate(i*120-t*20) for i in range(3)]
        pygame.draw.polygon(surface,dark,points)
        pygame.draw.polygon(surface,c,points,3)
    pygame.draw.circle(surface,c,pos,round(r*.4),3)
    pygame.draw.circle(surface,WHITE,pos,max(4,round(r*.18)))
    draw_boss_signature(surface,boss,pos)


def draw_boss_signature(surface,boss,pos):
    r=boss.radius
    t=boss.age
    color=boss.color
    # Midpoint bosses have open asymmetric machinery; final bosses have a full
    # moving superstructure that expands visibly in their second phase.
    count=3 if boss.rank==1 else 8
    for i in range(count):
        radial=V(r+(19 if boss.rank==1 else 30),0).rotate(i*360/count+t*(14 if boss.rank==1 else -10))
        tangent=radial.normalize().rotate(90)
        tip=pos+radial*(1.2 if boss.phase2 else 1)
        pygame.draw.lines(surface,color,False,[tip-tangent*10,tip+radial.normalize()*12,tip+tangent*10],3)
    if boss.skill in ("directional_guard","absorber_window","orbital_reversal") and .4<boss.skill_time<1.9:
        pygame.draw.circle(surface,(119,189,255),pos,r+18,4)
