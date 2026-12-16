"""Bounded, code-native fleet effects; cosmetic rendering never consumes combat RNG."""
import math
import pygame
from game.entities.ships import SHIPS
from game.rendering.effects import draw_neon_halo

V=pygame.Vector2
WHITE=(235,250,255)


def draw_projectile(surface,bullet,camera):
    key="hydra" if bullet.source=="hydra_heavy" else "titan" if bullet.source in ("titan_salvo","titan_pellet") else bullet.source
    if key not in SHIPS:return False
    pos=bullet.pos-camera
    if not surface.get_rect().inflate(180,180).collidepoint(pos):return True
    direction=bullet.vel.normalize() if bullet.vel.length_squared() else V(1,0)
    side=direction.rotate(90);color=bullet.color
    phase=(3-bullet.life)*12
    if bullet.homing:
        if bullet.source=="titan_salvo":
            for i in range(1,7):
                point=pos-direction*(22+i*10)+side*math.sin(phase-i)*2.6
                trail_col=(255,196,120) if i<=2 else color
                pygame.draw.circle(surface,tuple(c//(i+1) for c in trail_col),point,max(2,9-i))
        else:
            for i in range(1,5):
                point=pos-direction*(14+i*8)+side*math.sin(phase-i)*1.8
                pygame.draw.circle(surface,tuple(c//(i+2) for c in color),point,max(1,4-i))
        return False
    if bullet.kind=="charged":
        r=bullet.radius+11
        pygame.draw.arc(surface,color,(pos.x-r,pos.y-r,r*2,r*2),phase,phase+2.2,2)
        pygame.draw.arc(surface,(255,221,135),(pos.x-r,pos.y-r,r*2,r*2),phase+math.pi,phase+math.pi+1.5,2)
        return False
    radius=max(3,bullet.radius)
    if key=="titan":
        # Solid round laser bolts (shared by primary side bolts and skill rapid-fire nose orbs).
        # Short circular afterimages preserve the silhouette at any heading.
        for index in (3,2,1):
            point=pos-direction*(index*radius*.8)
            ink=tuple(round(c/(index+3)) for c in color)
            pygame.draw.circle(surface,ink,point,max(2,round(radius*(1-index*.18))))
        draw_neon_halo(surface,pos,color,radius+14,140)
        pygame.draw.circle(surface,tuple(c//3 for c in color),pos,radius+2)
        pygame.draw.circle(surface,color,pos,radius)
        pygame.draw.circle(surface,WHITE,pos,max(2,round(radius*.62)))
        pygame.draw.circle(surface,(220,195,255),pos,radius+2,1)
        return True
    length={"falcon":19,"raptor":29,"bulwark":22,"specter":24,"tempest":34,"hydra":31,"nova":16}.get(key,22)
    pygame.draw.line(surface,tuple(c//5 for c in color),pos-direction*length,pos,radius+4)
    draw_neon_halo(surface,pos,color,radius+10,100)
    if key=="tempest":
        points=[pos-direction*34,pos-direction*23+side*4,pos-direction*18-side*4,pos-direction*9+side*3,pos]
        pygame.draw.lines(surface,color,False,points,3)
        pygame.draw.line(surface,WHITE,pos-direction*12,pos,2)
    elif key=="hydra":
        points=[pos+direction*11,pos-direction*9+side*5,pos-direction*4,pos-direction*9-side*5]
        pygame.draw.polygon(surface,(62,133,174),points)
        pygame.draw.lines(surface,(181,245,255),True,points,2)
        pygame.draw.line(surface,WHITE,pos-direction*4,pos+direction*8,2)
    elif key=="nova":
        for i in range(3):
            petal=pos+V(radius*.7,0).rotate(phase*27+i*120)
            pygame.draw.circle(surface,color,petal,max(2,radius-2),1)
        pygame.draw.circle(surface,WHITE,pos,max(2,radius//2))
        pygame.draw.circle(surface,color,pos,radius+3,1)
    elif key=="specter":
        pygame.draw.polygon(surface,color,[pos+direction*9,pos-direction*7+side*5,pos-direction*3,pos-direction*7-side*5],2)
        pygame.draw.line(surface,WHITE,pos-direction*4,pos+direction*6,2)
    elif key=="bulwark":
        for sign in (-1,1):pygame.draw.line(surface,color,pos-direction*14+side*sign*3,pos+side*sign*3,2)
        pygame.draw.circle(surface,WHITE,pos,3)
    else:
        pygame.draw.line(surface,color,pos-direction*length*.65,pos,radius+1)
        pygame.draw.line(surface,WHITE,pos-direction*length*.4,pos,max(1,radius//2))
        pygame.draw.circle(surface,WHITE,pos,max(2,radius//2))
    return True


class FleetVisuals:
    def __init__(self,game):
        self.g=game
        self.events=[]
        self.wake=[]
        self.last_pos=game.player.copy()
        self.wake_clock=0

    def emit(self,kind,position,direction=None,ship=None,scale=1):
        ship=ship or self.g.ship_id
        if ship not in SHIPS:return
        d=V(direction) if direction is not None else V(1,0)
        if d.length_squared():d.normalize_ip()
        else:d=V(1,0)
        duration={"muzzle":.15,"impact":.18,"slash":.24,"ring":.35}.get(kind,.2)
        self.events.append(dict(kind=kind,pos=V(position),direction=d,ship=ship,life=duration,maximum=duration,scale=scale))
        if len(self.events)>96:del self.events[:-96]

    def update(self,dt):
        g=self.g
        for fx in self.events:fx["life"]-=dt
        self.events=[fx for fx in self.events if fx["life"]>0]
        self.wake=[(p,left-dt,ship,fast) for p,left,ship,fast in self.wake if left>dt]
        self.wake_clock-=dt
        moving=(g.player-self.last_pos).length_squared()>.05
        if moving and not g.docked and self.wake_clock<=0:
            fast=g.nitro or g.boost_left>0 or g.dash_remaining>0
            self.wake.append((g.player.copy(),.62 if fast else .38,g.ship_id,fast))
            self.wake=self.wake[-24:]
            self.wake_clock=.025 if fast else .045
        self.last_pos=g.player.copy()

    def draw(self,surface,camera):
        last=None
        for index,(point,left,ship,fast) in enumerate(self.wake):
            p=point-camera;color=SHIPS[ship]["color"]
            fade=max(0,min(1,left/(.62 if fast else .38)))
            ink=tuple(round(c*.5*fade) for c in color)
            if last is not None and (p-last).length_squared()<150**2:
                pygame.draw.line(surface,ink,last,p,5 if fast else 2)
                if fast:pygame.draw.line(surface,tuple(round(c*.65*fade) for c in WHITE),last,p,1)
            last=p
            if index%3==0 and surface.get_rect().inflate(50,50).collidepoint(p):
                draw_neon_halo(surface,p,color,18 if fast else 10,round(70*fade))
        view=surface.get_rect().inflate(220,220)
        for fx in self.events:
            p=fx["pos"]-camera
            if not view.collidepoint(p):continue
            f=fx["life"]/fx["maximum"];age=1-f;scale=fx["scale"]
            color=SHIPS[fx["ship"]]["color"];ink=tuple(round(c*(.35+.65*f)) for c in color)
            d=fx["direction"];side=d.rotate(90);kind=fx["kind"]
            if kind=="muzzle":
                reach=(10+20*age)*scale
                draw_neon_halo(surface,p,color,round(23*scale),round(100*f))
                pygame.draw.lines(surface,ink,False,[p-side*reach*.45,p+d*reach*.5,p+side*reach*.45],2)
                pygame.draw.line(surface,WHITE,p-d*4,p+d*reach*.7,max(1,round(4*f)))
                if fx["ship"] in ("hydra","specter","nova"):
                    for sign in (-1,1):pygame.draw.line(surface,ink,p,p+d.rotate(sign*28)*reach,2)
            elif kind=="impact":
                for i in range(5):
                    ray=d.rotate(-80+i*40)
                    pygame.draw.line(surface,ink,p+ray*age*22,p+ray*(8+age*29),1)
                pygame.draw.circle(surface,ink,p,max(1,round(3+age*13)),1)
            elif kind=="slash":
                reach=(29+age*34)*scale;angle=-math.atan2(d.y,d.x)
                for r in (reach,reach*.72):
                    pygame.draw.arc(surface,ink,(p.x-r,p.y-r,r*2,r*2),angle-.65,angle+.65,max(1,round(4*f)))
            else:
                r=max(1,round((14+age*47)*scale))
                pygame.draw.circle(surface,ink,p,r,max(1,round(3*f)))
                for i in range(6):
                    q=p+V(r,0).rotate(i*60+age*40)
                    pygame.draw.circle(surface,WHITE,q,2)

    def hull(self,surface,center,forward):
        g=self.g;key=g.ship_id;color=SHIPS[key]["color"];center=V(center)
        t=g.elapsed;side=forward.rotate(90)
        if g.nitro or g.boost_left>0 or g.dash_remaining>0:
            rear=center-forward*30
            for i in range(3):
                u=(t*4+i/3)%1
                p=rear-forward*(u*68)
                extent=5+(1-u)*13
                ink=tuple(round(c*(1-u)*.7) for c in color)
                pygame.draw.lines(surface,ink,False,[p+side*extent+forward*6,p,p-side*extent+forward*6],2)
        if g.charge_time>0:
            fraction=g.charge_time/max(.01,SHIPS[key].get("charge_max",1))
            point=center+forward*39
            for i in range(3):
                radius=20+fraction*40+i*7
                angle=t*(3+i)+i*2
                pygame.draw.arc(surface,color,(point.x-radius,point.y-radius,radius*2,radius*2),angle,angle+1.15,2)
                spark=point+V(radius,0).rotate(math.degrees(angle))
                pygame.draw.circle(surface,WHITE,spark,2)
        if key=="prism" and g.beam_end is not None:
            end=g.beam_end-g.camera
            for i in range(7):
                u=(t*1.5+i/7)%1
                p=center.lerp(end,u)+side*math.sin(t*14+i)*g.prism_width()*.35
                pygame.draw.circle(surface,WHITE,p,2)
        if key=="reaper" and g.fan_hold>0:
            reach,half_angle=g.fan_geometry();angle=-math.atan2(forward.y,forward.x)
            for i in range(3):
                radius=reach*(.45+i*.2)
                phase=math.sin(t*13+i)*half_angle*.4
                pygame.draw.arc(surface,color,(center.x-radius,center.y-radius,radius*2,radius*2),angle-half_angle+phase,angle+phase,max(1,3-i))

    def reaper_blood(self,surface,center,radius):
        """Living red/black ribbons, separate recall flow and stable charge marks.

        One complete charge mark owns one 25-point ribbon (ten at most per
        field). Drawing never consumes encounter RNG or accumulates particles.
        """
        g=self.g;center=V(center);t=g.elapsed
        stored=g.reaper_charge_fraction()

        def weave(fraction,collapse=1.0,recalling=False):
            if fraction<=0 or collapse<=.015:return
            bands=min(SHIPS["reaper"]["blood_levels"],math.floor(fraction*SHIPS["reaper"]["blood_levels"]+1e-6))
            scale=collapse**1.15
            recall_spin=(1-collapse)*math.tau*1.2 if recalling else 0
            for index in range(bands):
                phase=index*2.39996
                sign=1 if index%2 else -1
                points=[]
                widths=[]
                for step in range(25):
                    u=step/24
                    angle=phase+t*(.6+index%3*.13)+sign*u*1.65+recall_spin
                    angle+=.16*math.sin(t*2.6+u*math.tau*2+phase)
                    reach=radius+5+fraction*14
                    reach+=11*math.sin(u*math.tau*1.3-t*2+phase)
                    reach+=6*math.sin(u*math.tau*3+t*3.2+phase*.5)
                    # Released blood curls along tightening spirals into the hull.
                    if recalling:reach*=.35+.65*u
                    points.append(center+V(math.cos(angle),math.sin(angle))*reach*scale)
                    widths.append((1+u*2.4)*(0.65+fraction*.45)*max(.2,scale))
                left=[];right=[]
                for i,p in enumerate(points):
                    tangent=points[min(24,i+1)]-points[max(0,i-1)]
                    normal=tangent.normalize().rotate(90) if tangent.length_squared() else V(0,1)
                    left.append(p+normal*widths[i]);right.append(p-normal*widths[i])
                pygame.draw.lines(surface,(57,4,24),False,points,max(2,round(7*max(.3,scale))))
                pygame.draw.polygon(surface,(12,2,9),left+list(reversed(right)))
                pygame.draw.lines(surface,(215,22+index%3*7,65),False,left,2)
                pygame.draw.lines(surface,(106,7,35),False,right,2)
                pygame.draw.lines(surface,(64,3,22),False,points,1)
                head=points[-1]
                draw_neon_halo(surface,head,(231,22,73),9+fraction*9,100+round(fraction*55))
                pygame.draw.circle(surface,(255,106,128),head,max(1,round(2*max(.5,scale))))

        weave(stored)
        if g.blood_recall>0:
            weave(g.reaper_charge_fraction(g.blood_recall_amount),min(1,g.blood_recall),True)

        # Match Tempest X's small-circle arc, instead of a detached horizontal bar.
        # Recall consumes the bank immediately; its marks empty while the old
        # ribbons travel inward, independently of any newly harvested charge.
        levels=SHIPS["reaper"]["blood_levels"]
        for index in range(levels):
            p=center+V(radius,0).rotate(190+index*16)
            filled=stored*levels+1e-6>=index+1
            if filled:draw_neon_halo(surface,p,(252,54,98),8,105)
            pygame.draw.circle(surface,(8,9,18),p,4)
            pygame.draw.circle(surface,(255,79,113) if filled else (82,34,52),p,3,2 if filled else 1)
