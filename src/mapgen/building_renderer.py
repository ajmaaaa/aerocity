"""Only decode visible model tiles, at the smallest useful native resolution."""
from collections import OrderedDict
import json
from pathlib import Path
import struct
import zlib

import pygame


class _Surfaces:
    def __init__(self, budget):
        self.budget = budget
        self.bytes = 0
        self.items = OrderedDict()

    def get(self, key):
        image = self.items.get(key)
        if image is not None:
            self.items.move_to_end(key)
        return image

    def add(self,key,pic):
        cost = pic.get_pitch()*pic.get_height()
        while self.items and self.bytes+cost > self.budget:
            _,old = self.items.popitem(last=False)
            self.bytes -= old.get_pitch()*old.get_height()
        if cost <= self.budget:
            self.items[key] = pic
            self.bytes += cost
        return pic


class _Atlas:
    def __init__(self):
        self.file = (Path(__file__).resolve().parents[2]/'assets'/'city.pak').open('rb')
        self.file.seek(-4,2)
        n = struct.unpack('<I',self.file.read(4))[0]
        self.file.seek(-4-n,2)
        self.models = json.loads(self.file.read(n))
        self.raw = _Surfaces(3*1024**2)
        self.scaled = _Surfaces(5*1024**2)

    def tile(self, chunk, size, dest, snow=None):
        key = chunk[0],dest,snow is not None
        image = self.scaled.get(key)
        if image is not None:
            return image
        source = self.raw.get(chunk[0])
        if source is None:
            offset,length = chunk
            self.file.seek(offset)
            data = zlib.decompress(self.file.read(length))
            source = pygame.image.frombuffer(data,size,'BGRA')
            if size[0]*size[1] <= 160000:
                self.raw.add(offset,source)
        if size == dest:
            image = source.copy() if snow else source
        else:
            image = pygame.transform.smoothscale(source,dest)
        if snow:
            image.blit(self.tile(snow,size,dest),(0,0),special_flags=pygame.BLEND_PREMULTIPLIED)
        return self.scaled.add(key,image)


def _parts(buildings):
    for building in buildings:
        kind = building['type']
        if kind=='Taman':
            yield 'TamanDasar',building
        yield kind,building
        if kind=='Bandara':
            yield 'Apron',building
            yield 'BandaraTerminal',building
        elif kind=='Pelabuhan':
            yield 'Hoist',building


class BuildingRenderer:
    def __init__(self,screen,cam):
        self.screen, self.cam = screen,cam
        self.atlas = _Atlas()
        self.visible = []
        self.ground = []
        self.shadows = []
        self._shadow_alpha = None
        self.windows = None
        self._key = None
        self._cells = {}

    def prepare(self, city, lit, season='spring', plaza=None):
        cam = self.cam
        w,h = self.screen.get_size()
        z = cam.zoom
        moving = cam.zooming
        key = (city['seed'],cam.cam_x,cam.cam_y,z,w,h,lit,season,plaza,moving)
        if self._key == key:
            return self.visible
        self._key = key
        self.visible.clear()
        self.ground.clear()
        self.shadows.clear()
        self._shadow_alpha = None
        self._cells.clear()
        # One-dimensional columns make each headlight scan every street
        # above and below it in the overview. Bucket both screen axes.
        shift = self._cell_shift = 5 if z<.25 else 6
        if lit:
            if self.windows is None or self.windows.get_size() != (w,h):
                self.windows = pygame.Surface((w,h),pygame.SRCALPHA)
            else:
                self.windows.fill((0,0,0,0))
        else:
            self.windows = None
        ox,oy = w/2-cam.cam_x*z, h/2-cam.cam_y*z
        snowy = season=='winter'
        models = self.atlas.models
        for kind,b in _parts(city['buildings']):
            sx,sy = b['x']*z+ox,b['y']*z+oy
            span = b['width']*z
            if sx < -span*1.65 or sx > w+span or sy < -span*.6 or sy > h+span*2:
                continue
            if kind in ('KincirAngin','Bianglala','Apron','Hoist'):
                self.visible.append((b['y'],kind,b,None))
                continue
            model = models[kind]
            variant_season = plaza if plaza and kind=='AlunAlun' else season
            variants = model.get(variant_season,model['spring'])
            ax,ay,original,levels,stamp = variants[b['variant']%len(variants)]
            if kind in ('PelabuhanMarina','Pelabuhan'):
                span = original*z/2  # quay and live hoist share unscaled world units
            width = max(2,round(span))
            if stamp and width>=4 and not moving:
                self._cast(stamp,sx,sy,width,w,h)
            left,top = round(sx-ax*width),round(sy-ay*width)
            if left >= w or left+width <= 0 or top >= h:
                continue
            index = 0
            requested = width*.72 if moving else width
            while index+1 < len(levels) and levels[index][0] < requested:
                index += 1
            pw,ph,tiles = levels[index]
            ratio = width/pw
            if top+ph*ratio <= 0:
                continue
            for x,y,tw,th,body,light,coat in tiles:
                x0,y0 = round(x*ratio),round(y*ratio)
                dw = max(1,round((x+tw)*ratio)-x0)
                dh = max(1,round((y+th)*ratio)-y0)
                rect = pygame.Rect(left+x0,top+y0,dw,dh)
                if rect.right<=0 or rect.left>=w or rect.bottom<=0 or rect.top>=h:
                    continue
                pic = self.atlas.tile(body,(tw,th),(dw,dh),coat if snowy else None)
                if kind in ('TamanDasar','Bandara'):
                    self.ground.append((pic,rect,None,pygame.BLEND_PREMULTIPLIED))
                else:
                    self.visible.append((b['y'],pic,b,rect))
                entry = rect,pic,b
                cols = range(max(0,rect.left)>>shift,((min(w,rect.right)-1)>>shift)+1)
                for row in range(max(0,rect.top)>>shift,((min(h,rect.bottom)-1)>>shift)+1):
                    for col in cols:
                        self._cells.setdefault((col,row),[]).append(entry)
                if self.windows is not None:
                    self.windows.blit(pic,rect,special_flags=pygame.BLEND_RGBA_SUB)
                    if light:
                        glow = self.atlas.tile(light,(tw,th),(dw,dh))
                        self.windows.blit(glow,rect,special_flags=pygame.BLEND_RGBA_ADD)
        return self.visible

    def _cast(self,stamp,x,y,span,w,h):
        ax,ay,sw,sh,size,chunk = stamp
        left,top = round(x-span*ax),round(y-span*ay)
        dw,dh = max(1,round(span*sw)),max(1,round(span*sh))
        if left>=w or top>=h or left+dw<=0 or top+dh<=0:
            return
        if dw>w or dh>h:
            # A zoomed-in park can be wider than the viewport. Crop in
            # atlas space before scaling so the invisible part costs no RAM.
            pw,ph = size
            x0,y0 = max(0,-left*pw//dw),max(0,-top*ph//dh)
            x1,y1 = min(pw,((w-left)*pw+dw-1)//dw),min(ph,((h-top)*ph+dh-1)//dh)
            source = self.atlas.tile(chunk,tuple(size),tuple(size)).subsurface((x0,y0,x1-x0,y1-y0))
            left += round(x0*dw/pw)
            top += round(y0*dh/ph)
            pic = pygame.transform.smoothscale(source,(max(1,round((x1-x0)*dw/pw)),max(1,round((y1-y0)*dh/ph))))
        else:
            pic = self.atlas.tile(chunk,tuple(size),(dw,dh))
        self.shadows.append((pic,(left,top)))

    def draw_ground(self,night,rain,snow):
        self.screen.blits(self.ground,False)
        # No full-screen shadow buffer. Only the opacity of the reusable
        # stamps changes with the light, not the terrain or model textures.
        alpha = round(51*(1-night)**1.5*(1-.72*rain)*(1-.44*snow))
        if not alpha:
            return 0
        if alpha!=self._shadow_alpha:
            self._shadow_alpha = alpha
            for pic,_ in self.shadows:
                pic.set_alpha(alpha)
        self.screen.blits(self.shadows,False)
        return alpha

    def illuminate(self, intensity):
        if self.windows is not None:
            self.windows.set_alpha(round(255*intensity))
            self.screen.blit(self.windows,(0,0))

    def _at(self,x,y):
        x,y = int(x),int(y)
        shift = self._cell_shift
        for rect,pic,b in reversed(self._cells.get((x>>shift,y>>shift),())):
            if rect.collidepoint(x,y) and pic.get_at((x-rect.x,y-rect.y)).a > 115:
                return b

    def occluded(self,x,y,depth=None):
        item = self._at(x,y)
        return item is not None and (depth is None or item['y']>depth)

    def pick(self,point):
        b = self._at(*point)
        if b and 'name' in b:
            return b
