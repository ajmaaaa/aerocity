"""Rail centreline in real ground metres, including straight platform approaches."""
from bisect import bisect_right
import math

from src.core.graph import project, unproject, offset
from src.core.lanes import Track


class Alignment(Track):
    def __init__(self, stops):
        # The train fits entirely on a tangent when its doors open. Between
        # stations a cubic easement changes the bearing gradually, not at a kink.
        stations = [unproject(x, y) for x, y, _ in stops]
        self.uv = [stations[0]]
        indexes = [0]
        for (a, b), (c, d) in zip(stations, stations[1:]):
            margin = min(159, (c-a)*.19)
            n = max(12, math.ceil((c-a-2*margin)/29))
            for i in range(n+1):
                t = i/n
                self.uv.append((a+margin+(c-a-2*margin)*t, b+(d-b)*t*t*(3-2*t)))
            indexes.append(len(self.uv))
            self.uv.append((c, d))
        self.u = [p[0] for p in self.uv]
        super().__init__([project(*p) for p in self.uv])
        self.stops = [self.stations[i] for i in indexes]
        self.bearings = [self.axes[0]]
        # A chord across the first curved interval is not the tangent at
        # the platform. Both ends of the straight must have the same bearing.
        straight = {i+d for i in indexes for d in (-1,0,1)}
        for i,((x,y),(xx,yy)) in enumerate(zip(self.axes,self.axes[1:]),1):
            if i in straight:
                self.bearings.append(self.axes[0])
            else:
                k = math.hypot(x+xx,y+yy)
                self.bearings.append(((x+xx)/k,(y+yy)/k))
        self.bearings.append(self.axes[-1])

    def v_at(self, u):
        j = bisect_right(self.u, u)
        if not j or j == len(self.u):
            return self.uv[j-1 if j else 0][1]
        a,b = self.uv[j-1]
        c,d = self.uv[j]
        return b+(u-a)*(d-b)/(c-a)

    def foreground(self, x, y, margin=0):
        return y-x*.5 > self.v_at(y+x*.5)+margin

    def pose(self, s):
        if s <= 0:
            return offset(self.points[0], self.axes[0], s), self.axes[0]
        if s >= self.length:
            return offset(self.points[-1], self.axes[-1], s-self.length), self.axes[-1]
        i = bisect_right(self.stations, s)-1
        ds = s-self.stations[i]
        t = ds/(self.stations[i+1]-self.stations[i])
        x,y = self.bearings[i]
        xx,yy = self.bearings[i+1]
        return offset(self.points[i], self.axes[i], ds), (x+(xx-x)*t,y+(yy-y)*t)
