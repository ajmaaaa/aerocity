import math


class Camera:
    MIN = .02
    MAX = 2.25

    def __init__(self, sw, sh):
        self.sw, self.sh = sw, sh
        self.cam_x = self.cam_y = 0.0
        self.zoom = .2
        self.target = None

    def world_to_screen(self, wx, wy):
        return (wx-self.cam_x)*self.zoom+self.sw/2, (wy-self.cam_y)*self.zoom+self.sh/2

    def screen_to_world(self, sx, sy):
        return (sx-self.sw/2)/self.zoom+self.cam_x, (sy-self.sh/2)/self.zoom+self.cam_y

    @property
    def zooming(self):
        return self.target is not None and abs(self.target[2]-self.zoom) > .04*self.zoom

    def pan(self, dx, dy):
        self.target = None
        self.cam_x -= dx/self.zoom
        self.cam_y -= dy/self.zoom

    def focus(self, x, y, zoom, instant=False):
        z = min(self.MAX,max(self.MIN,zoom))
        if instant:
            self.cam_x, self.cam_y, self.zoom = x,y,z
            self.target = None
        else:
            self.target = x,y,z

    def magnify(self, factor, pivot=None):
        z = self.target[2] if self.target is not None else self.zoom
        z = min(self.MAX,max(self.MIN,z*factor))
        sx,sy = pivot or (self.sw/2,self.sh/2)
        x,y = self.screen_to_world(sx,sy)
        self.focus(x-(sx-self.sw/2)/z,y-(sy-self.sh/2)/z,z)

    def advance(self, dt, follow=False):
        if self.target is None:
            return
        x,y,z = self.target
        k = 1-math.exp(-dt*(6 if follow else 17))
        # Interpolate the inverse zoom so a wheel gesture keeps the point
        # beneath the cursor stationary throughout, not just at the end.
        self.zoom = 1/((1-k)/self.zoom+k/z)
        self.cam_x += (x-self.cam_x)*k
        self.cam_y += (y-self.cam_y)*k
        if abs(self.zoom-z)<z*.006 and abs(x-self.cam_x)+abs(y-self.cam_y)<2/z:
            self.focus(x,y,z,instant=True)
