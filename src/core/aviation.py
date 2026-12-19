"""Runway, taxi lights and aircraft use the same local airport coordinates."""
from bisect import bisect_right
from itertools import accumulate
import math

from src.core.graph import project


HALF_FIELD = 213
RUNWAY = -158
TAXI = -91
GATES = (0, -119, 119)
STAND = -22
ROLLOUT = 138
LINE_UP = -132
LIFT_OFF = 156
TOUCHDOWN = -108
RADIUS = 228
EXTENT = 624
SPEED = 120
TURN_TIME = math.pi*RADIUS/SPEED
SCHEDULE = (('parked',4),('pushback',4.5),('taxi_out',10),('takeoff',4.8),
            ('climb',(EXTENT-LIFT_OFF)/SPEED),('turn_out',TURN_TIME),
            ('cruise',2*EXTENT/SPEED),('turn_in',TURN_TIME),
            ('approach',(EXTENT+TOUCHDOWN)/SPEED),('landing',3.5),('taxi_in',9))
STARTS = tuple(accumulate((seconds for _,seconds in SCHEDULE),initial=0))
PERIOD = STARTS[-1]


def _smooth(t):
    t = max(0,min(1,t))
    return t*t*(3-2*t)


def _bearing(a,b):
    return math.atan2(b[1]-a[1],b[0]-a[0])


class Taxiway:
    """Straight segments with tangent quarter-circles at orthogonal corners."""
    def __init__(self,points,radius):
        self.segments = []
        self.ends = []
        self.length = 0
        start = points[0]
        def add(length,origin,angle,curvature):
            self.segments.append((origin,angle,curvature,self.length))
            self.length += length
            self.ends.append(self.length)
        for a,b,c in zip(points,points[1:],points[2:]):
            angle = _bearing(a,b)
            next_angle = _bearing(b,c)
            add(math.dist(start,b)-radius,start,angle,0)
            arc = b[0]-radius*math.cos(angle),b[1]-radius*math.sin(angle)
            sign = math.copysign(1,math.sin(next_angle-angle))
            add(math.pi*radius/2,arc,angle,sign/radius)
            start = b[0]+radius*math.cos(next_angle),b[1]+radius*math.sin(next_angle)
        end = points[-1]
        add(math.dist(start,end),start,_bearing(start,end),0)

    def pose(self,t):
        s = t*self.length
        i = min(bisect_right(self.ends,s),len(self.ends)-1)
        (x,y),a,k,base = self.segments[i]
        d = s-base
        if not k:
            return x+d*math.cos(a),y+d*math.sin(a),a
        b = a+k*d
        return x+(math.sin(b)-math.sin(a))/k,y+(math.cos(a)-math.cos(b))/k,b


# Reverse out of the stand, nose facing west. Arrivals use the opposite exit.
PUSH = {u:Taxiway(((u,STAND),(u,TAXI),(u+30,TAXI)),26) for u in GATES}
OUT = {u:Taxiway(((u+30,TAXI),(-163,TAXI),(-163,RUNWAY),(LINE_UP,RUNWAY)),26) for u in GATES}
IN = {u:Taxiway(((ROLLOUT,RUNWAY),(162,RUNWAY),(162,TAXI),(u,TAXI),(u,STAND)),20) for u in GATES}


class Airport:
    """One traffic pattern, one active clearance, three independently parked planes."""
    def __init__(self,building):
        self.x,self.y = building['x'],building['y']
        # The model's cropped base includes one paint pixel and two units of bleed.
        self.scale = building['width']/(4*HALF_FIELD+2.25)
        self.planes = []
        for i,(gate,color) in enumerate(zip(GATES,((222,83,53),(16,136,117),(218,137,23)))):
            plane = dict(kind='prop' if i==2 else 'airliner',gate=gate,phase=i*2.1,
                         accent=color,size=self.scale*(.58 if i==2 else .455))
            self._place(plane,'parked',gate,STAND,math.pi/2)
            self.planes.append(plane)
        self.active = self.planes[0]

    def _place(self,p,state,u,v,angle,alt:float=0,pitch:float=0,bank:float=0):
        x,y = project(u,v)
        fx,fy = project(math.cos(angle),math.sin(angle))
        p['x'],p['y'] = self.x+x*self.scale,self.y+y*self.scale
        p['ang'] = math.atan2(fy,fx)
        p['alt'] = (3+alt)*self.scale+17*p['size']
        p['u'],p['v'],p['height'] = u,v,alt
        p['pitch'],p['bank'] = pitch,bank
        p['gear'] = 1-_smooth((alt-22)/48)
        p['state'] = state
        p['on_field'] = abs(u)<=HALF_FIELD+10 and alt<62

    def update(self,time):
        turn,t = divmod(time,PERIOD)
        p = self.planes[int(turn)%len(self.planes)]
        if self.active is not p:
            self._place(self.active,'parked',self.active['gate'],STAND,math.pi/2)
            self.active = p
        gate = p['gate']
        index = bisect_right(STARTS,t)-1
        state,seconds = SCHEDULE[index]
        t = (t-STARTS[index])/seconds
        u,v,ang = gate,STAND,math.pi/2
        h = pitch = bank = 0
        if state=='pushback':
            u,v,ang = PUSH[gate].pose(_smooth(t))
            ang += math.pi
        elif state=='taxi_out':
            u,v,ang = OUT[gate].pose(_smooth(t))
        elif state=='takeoff':
            u,v,ang = LINE_UP+(LIFT_OFF-LINE_UP)*t*t,RUNWAY,0
            pitch = .145*_smooth((t-.65)/.27)
            h = 24*max(0,(t-.82)/.18)**2
        elif state=='climb':
            u,v,ang = LIFT_OFF+(EXTENT-LIFT_OFF)*t,RUNWAY,0
            h = 24+282*t*(2-t)
            pitch = .145*(1-_smooth(t))
        elif state in ('turn_out','turn_in'):
            out = state=='turn_out'
            ang = -math.pi*(t if out else 1+t)
            u = (EXTENT if out else -EXTENT)-RADIUS*math.sin(ang)
            v = RUNWAY+RADIUS*(math.cos(ang)-1)
            h,bank = 306,-.23*math.sin(math.pi*t)
        elif state=='cruise':
            u,v,ang = EXTENT*(1-2*t),RUNWAY-2*RADIUS,math.pi
            h = 306
        elif state=='approach':
            u,v,ang = -EXTENT+(EXTENT+TOUCHDOWN)*t,RUNWAY,0
            h = 306*(1-_smooth(t))
            pitch = -.07*math.sin(math.pi*t)+.07*_smooth((t-.73)/.27)
        elif state=='landing':
            u,v,ang = TOUCHDOWN+420*t-174*t*t,RUNWAY,0
            pitch = .07*(1-_smooth(t*4))
        elif state=='taxi_in':
            path = IN[gate]
            # Match the braking speed as the nose wheel leaves the centreline.
            progress = _smooth(t)+(72/3.5)*seconds/path.length*t*(1-t)**2
            u,v,ang = path.pose(progress)
        self._place(p,state,u,v,ang,h,pitch,bank)
