"""Tiny articulated figures. Shoulders face across the path, feet travel along it."""
from functools import lru_cache
import math

import pygame


def _shade(rgb,k):
    return tuple(min(255,round(ch*k)) for ch in rgb[:3])


@lru_cache(maxsize=300)
def _figure(height,heading,step,shirt,skin,hair,pants,bag):
    # Drawing in local coordinates keeps the near arm in front of the body,
    # and shows the back of the head while walking away from the camera.
    scale = 3*height/21
    angle = math.pi*heading/8
    dx,dy = math.cos(angle),math.sin(angle)
    side = 1 if dx>=0 else -1
    width = math.ceil(height*.94)+4
    anchor = width//2,height+math.ceil(height*.12)+1
    sprite = pygame.Surface((width*3,(height+width//3+4)*3),pygame.SRCALPHA)
    def pt(forward,lateral,z):
        return (round(anchor[0]*3+scale*(dx*forward-dy*lateral)),
                round(anchor[1]*3+scale*((dy*forward+dx*lateral)*.5-z)))
    def line(c,a,b,w):
        radius = max(1,round(scale*w*.5))
        pygame.draw.line(sprite,c,a,b,radius*2)
        pygame.draw.circle(sprite,c,a,radius)
        pygame.draw.circle(sprite,c,b,radius)
    def dot(c,f,r,z,size):
        pygame.draw.circle(sprite,c,pt(f,r,z),max(1,round(size*scale)))
    stride = step/3
    lift = abs(stride)*.45
    centre = pt(0,0,0)
    pygame.draw.ellipse(sprite,(7,10,13,51),(centre[0]-3*scale,centre[1]-2*scale,9*scale,4*scale))
    for s in (-side,side):
        a = s*stride*3.6
        knee = pt(a*.55+.55,s,4.6+lift)
        foot = pt(a,s,1+max(0,-a*.38))
        col = _shade(pants,.77) if s!=side else pants
        line(col,pt(0,s,9+lift),knee,1.95)
        line(col,knee,foot,1.85)
        line((61,54,55),foot,pt(a+1.45,s,1+max(0,-a*.38)),1.6)
    def arm(s):
        elbow = pt(-stride*s*1.65,s*2.85,11+lift)
        line(_shade(shirt,.86),pt(.2,s*2.15,14.6+lift),elbow,1.7)
        line(skin,elbow,pt(1-s*stride*3.3,s*2.5,8.6+lift),1.4)
    arm(-side)
    line(_shade(shirt,.78),pt(-.7,0,10+lift),pt(-.6,0,14.1+lift),5.6)
    line(shirt,pt(.4,0,10.1+lift),pt(.7,0,14.7+lift),5.2)
    if bag:
        line((119,75,48),pt(-2.45,.7*side,10+lift),pt(-2.45,.7*side,13.8+lift),3.65)
        line((215,162,96),pt(-2.6,2*side,12+lift),pt(-2.7,2*side,13+lift),1)
    arm(side)
    dot(skin,.7,0,17.6+lift,2.8)
    if dy>-.38:
        dot(skin,3,0,17.5+lift,.86)
    dot(hair,-.3,0,19.1+lift,2.92)
    dot(hair,-1.38,0,17.7+lift,2.06)
    if dy<-.3:
        dot(hair,-.75,0,18+lift,2.52)
    dot(_shade(hair,1.27),.17,-1,20.3+lift,1.4)
    size = sprite.get_width()//3,sprite.get_height()//3
    return pygame.transform.smoothscale(sprite,size),anchor


def person(screen,base,axis,z,gait,shirt,skin,hair,pants,bag=False):
    heading = round(math.atan2(axis[1],axis[0])*8/math.pi)%16
    pic,anchor = _figure(max(5,round(21*z)),heading,round(gait*3),shirt,skin,hair,pants,bag)
    screen.blit(pic,(round(base[0])-anchor[0],round(base[1])-anchor[1]),
                special_flags=pygame.BLEND_PREMULTIPLIED)
