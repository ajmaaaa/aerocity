"""Independent seasonal clock. Weather never changes the route or traffic clock."""
import math
import random
import pygame


class Weather:
    SEASONS = ('spring','summer','rain','winter')
    NAMES = {'spring':'Semi','summer':'Panas','rain':'Hujan','winter':'Salju'}
    DURATION = 105.0
    SETTLE = 12.0
    GRADES = {'spring':(255,255,255),'summer':(255,244,216),
              'rain':(189,208,218),'winter':(221,240,255)}

    def __init__(self):
        self.mode = 'auto'
        self.season = self.ground = 'spring'
        self.time = self.elapsed = 0.0
        self.snow = self.rain = 0.0
        self.grade = self.GRADES[self.season]
        rng = random.Random(57)
        self.particles = [(rng.random(),rng.random(),rng.uniform(.66,1.48),rng.random()*6.283)
                          for _ in range(340)]

    def select(self,mode):
        self.mode = mode
        self.elapsed = 0.0
        if mode!='auto':
            self.season = mode

    def advance(self,dt):
        if dt<=0:
            return
        self.time += dt
        if self.mode=='auto':
            self.elapsed += dt
            transitions,self.elapsed = divmod(self.elapsed,self.DURATION)
            if transitions:
                self.season = self.SEASONS[(self.SEASONS.index(self.season)+int(transitions))%len(self.SEASONS)]
        if self.season=='winter':
            self.snow = min(1,self.snow+dt/self.SETTLE)
        else:
            self.snow = max(0,self.snow-dt/7)
        self.rain = max(0,min(1,self.rain+(dt if self.season=='rain' else -dt)*.68))
        if self.snow >= .52:
            self.ground = 'winter'
        elif self.season!='winter':
            self.ground = self.season
        elif self.ground!='winter':
            self.ground = 'spring'
        goal = self.GRADES[self.season]
        if goal != self.grade:
            step = max(1,round(dt*38))
            self.grade = tuple(max(a-step,min(a+step,b)) for a,b in zip(self.grade,goal))

    @property
    def plaza(self):
        if self.season=='winter' and self.ground!='winter':
            return 'snowfall'
        return self.season

    @property
    def plaza_name(self):
        return {'spring':'Taman sakura','summer':'Pasar palem','rain':'Taman hujan',
                'winter':'Pohon Natal'}[self.season]

    def draw(self,screen,light):
        if not self.rain and self.season!='winter' and not self.snow:
            return
        w,h = screen.get_size()
        t = self.time
        # Pixel density rather than world area controls the particle budget.
        count = min(340,max(65,w*h//4100))
        if self.rain:
            color = (116,151,166) if light<.45 else (85,109,134)
            for i in range(round(count*self.rain)):
                a,b,s,_ = self.particles[i]
                x = (a*w-t*162*s)%(w+12)-6
                y = (b*h+t*710*s)%(h+45)-17
                pygame.draw.aaline(screen,color,(x,y),(x-3*s,y+14*s))
        if self.season=='winter' or self.snow:
            total = min(1,self.snow*4) if self.season=='winter' else self.snow*.42
            for i in range(round(total*count*.75)):
                a,b,s,phase = self.particles[i]
                x = (a*w+t*21*s+12*math.sin(phase+t*1.45))%w
                y = (b*h+t*66*s)%h
                c = (246,250,248) if s>1.03 else (194,216,225)
                pygame.draw.circle(screen,c,(round(x),round(y)),2 if s>1.18 else 1)
