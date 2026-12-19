"""Seeded clusters of sunlit foliage, drawn once per species and variant."""
import math
import random
import pygame
from assets.components.diorama import shade


def make_tree(kind, variant, season):
    rng = random.Random(variant+11)
    image = pygame.Surface((236, 334), pygame.SRCALPHA)
    x, y = 118, 318
    bark = (112, 83, 57)
    dry = season=='summer'
    snow = season=='winter'
    rain = season=='rain'
    if kind == 'PohonPalem':
        lean = (16,-16,7)[variant]
        points = [(x+lean*(i/9)**2, y-i*20) for i in range(10)]
        pygame.draw.lines(image,bark,False,points,9)
        for i,(u,v) in enumerate(points[1:]):
            pygame.draw.line(image,(179,137,85),(u-4,v),(u+3,v-1),3)
        x,y = points[-1]
        for i in range(11):
            ang = i*2.4
            dx, dy = math.cos(ang)*rng.randint(69,101), math.sin(ang)*47
            color = (((148,122,56),(182,140,58),(196,167,85),(137,122,56)) if dry else
                     ((61,136,82),(92,161,76),(139,178,70),(51,122,85)))[i%4]
            if rain:
                color = shade(color,.82)
            def leaf(t):
                return x+t*dx,y+t*dy-100*t*(1-t)+t*t*28
            for j in range(10):
                t = j/10
                a,b = leaf(t),leaf(t+.13)
                w = 14*math.sin(t*math.pi)
                pygame.draw.polygon(image,color,[a,b,(b[0]+dx*.09,b[1]+w*1.5)])
                pygame.draw.polygon(image,shade(color,1.17),[a,b,(b[0]+dx*.08,b[1]-w*.72)])
            pygame.draw.aalines(image,shade(color,1.15),False,[leaf(j/10) for j in range(11)])
            if snow:
                pygame.draw.lines(image,(232,242,238),False,[leaf(j/10) for j in range(1,9)],6)
    else:
        pygame.draw.polygon(image,bark,[(x-7,y),(x-3,y-125),(x+4,y-130),(x+7,y)])
        pygame.draw.line(image,(166,118,79),(x-3,y),(x-2,y-100),3)
        if kind == 'PohonPinus':
            for i in range(4):
                w = 76-i*12+variant*4
                z = y-45-i*45
                ring = [(x+math.cos(t*math.pi/6)*w,z+math.sin(t*math.pi/6)*w*.31) for t in range(12)]
                for j in range(7):
                    col = shade(((72,139,91),(63,123,97),(89,151,86))[variant],.78+j*.06+i*.025)
                    if dry:
                        col = shade((158,134,66),.73+j*.055+i*.04)
                    elif rain:
                        col = shade((49,118,81),.78+j*.06+i*.025)
                    tip = x-6,z-102
                    pygame.draw.polygon(image,col,[ring[j-1],ring[j],tip])
                    if snow:
                        def cap(p,k):
                            return tip[0]+(p[0]-tip[0])*k,tip[1]+(p[1]-tip[1])*k
                        pygame.draw.polygon(image,shade((245,250,249),.77+j*.035),
                                            [tip,cap(ring[j-1],.79),cap(ring[j],.79)])
        else:
            base = ((213,121,132),(235,151,159),(221,137,159))[variant] if kind == 'PohonSakura' else (
                (91,150,75),(108,163,72),(63,140,92))[variant]
            if dry:
                base = ((207,140,57),(178,106,56),(211,161,72))[variant]
            elif snow:
                base = ((80,121,96),(109,148,117),(92,134,131))[variant]
            elif rain:
                base = ((43,123,73),(61,145,85),(65,131,75))[variant]
            for u in (-48,44):
                pygame.draw.line(image,bark,(x,y-54),(x+u,y-98),6)
            if dry:
                for j in (-1,1):
                    pygame.draw.lines(image,bark,False,[(x,y-48),(x+j*43,y-111),(x+j*72,y-125),(x+j*89,y-159)],5)
                    pygame.draw.line(image,bark,(x+j*68,y-125),(x+j*68,y-151),3)
            for i in range(18):
                a = i*2.4
                reach = 61*(1-i/21)
                cx,cy = int(x+math.cos(a)*reach), int(y-127+math.sin(a)*reach*.67-i*3)
                radius = rng.randint(34, 53)-(11 if dry else 0)
                for k, f in enumerate((.68,.85,1,1.12)):
                    color = shade(base,f*(.96+variant*.04))
                    pygame.draw.circle(image,color,(cx-k*4,cy-k*6),radius-k*5)
                if snow:
                    for j in range(3):
                        rx,ry = radius-6-j*5,radius//2-j*3
                        pygame.draw.ellipse(image,((168,203,211),(216,232,235),(250,252,250))[j],
                                            (cx-7-rx,cy-radius-j*3,rx*2,ry*2))
    # Keep the footprint and base identical when the season changes.
    return image, None, (118,318)
