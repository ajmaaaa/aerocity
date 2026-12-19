"""Map controls stay out of the city; timeline and metrics appear with a route."""
import pygame
from src.core.lanes import oriented
from src.ui.hud import panel, label, text_image
from src.ui.marks import INK, PAPER, WARM, DAY, NIGHT, icon, city_mark


class Slider:
    def __init__(self):
        self.rect = pygame.Rect(0,0,0,0)
        self.dragging = False
        self.val = self.max_val = 0.0

    def seek(self, x):
        self.val = self.max_val*max(0,min(1,(x-self.rect.left)/self.rect.width))
        return self.val

    def draw(self,screen,palette):
        r = self.rect
        x = round(r.left+r.width*self.val/self.max_val)
        pygame.draw.line(screen,palette.hover,r.midleft,r.midright,4)
        pygame.draw.line(screen,palette.green,r.midleft,(x,r.centery),4)
        icon(screen,'thumb',(x,r.centery),20,palette.text)


class Ribbon:
    OPTIONS = {
        'menu': [('gen','Kota baru','N'),('graph','Graf jalan','G'),('living','Gerak kota','L'),
                 ('map','Peta kecil','M'),('hide','Sembunyikan panel','H'),('home','Menu utama','Esc')],
        'places': [('center','Seluruh kota','C'),('skyline','Pusat kota','D'),('tower','Menara jam','J'),
                   ('festival','Alun-alun','F'),('mosque','Masjid','I'),('school','Sekolah','S'),
                   ('station','Stasiun Sentral','T'),('airport','Bandara','V'),('port','Pelabuhan','P'),
                   ('park','Taman','Y'),('island','Pulau berikutnya','U'),('whale','Paus','W')],
        'theme': [('theme:auto','Ikuti waktu kota',''),('theme:light','Terang',''),('theme:dark','Gelap','')],
        'climate': [('weather:auto','Otomatis','4'),('weather:spring','Musim semi','5'),
                    ('weather:summer','Musim panas','6'),('weather:rain','Hujan','7'),
                    ('weather:winter','Salju','8')],
        'clock': [('atmo:auto','Otomatis','0'),('atmo:day','Siang','1'),('atmo:sunset','Senja','2'),
                  ('atmo:night','Malam','3')],
    }

    def __init__(self,W,H):
        self.visible = True
        self.appearance = 'auto'
        self.popup = None
        self.map_visible = False
        self.slider = Slider()
        self.layout(W,H)

    def layout(self,W,H):
        self.W,self.H = W,H
        wide = W >= 660
        pad = self.pad = 18 if wide else 10
        self.menu = pygame.Rect(pad,pad,153 if wide else 113 if W>=508 else 44,44)
        self.places = pygame.Rect(self.menu.right+8,pad,117 if wide else 88,44)
        self.clock = pygame.Rect(W-pad-(119 if wide else 103),pad,119 if wide else 103,44)
        climate_w = 119 if wide else (105 if W>=490 else 50)
        self.climate = pygame.Rect(self.clock.left-climate_w-8,pad,climate_w,44)
        self.theme = pygame.Rect(self.climate.left-52,pad,44,44)
        self.hidden = pygame.Rect(W-55,12,43,43)
        width = min(W-2*pad,548)
        self.dock = pygame.Rect((W-width)//2,H-pad-58,width,58)
        self.buttons = {}
        for k,a,b in (('start',0,.185),('end',.185,.406),('acak',.406,.584),
                      ('play',.584,.811),('reset',.811,1)):
            left = round(a*(width-12))
            self.buttons[k] = pygame.Rect(self.dock.x+left+7,self.dock.y+6,
                                          round(b*(width-12))-left-2,46)
        self.timeline = pygame.Rect(self.dock.x,self.dock.y-45,width,38)
        self.slider.rect = self.timeline.inflate(-110,-8)
        self.stats = pygame.Rect(0,0,min(510,W-2*pad),50)
        self.stats.midtop = (W//2,pad if W>=1170 else pad+52)
        self.menu_items = {}
        for k,items in self.OPTIONS.items():
            r = getattr(self,k)
            columns = 2 if k=='places' else 1
            cell = min(208,(W-2*pad-10)//columns)
            left = min(r.x,W-pad-cell*columns-10)
            row_h = min(35,(self.dock.top-r.bottom-24)//6)
            self.menu_items[k] = [(key,name,shortcut,pygame.Rect(left+5+cell*(i//6),r.bottom+13+(i%6)*row_h,cell,row_h))
                                  for i,(key,name,shortcut) in enumerate(items)]

    def hit(self, point):
        if not self.visible:
            return 'hide' if self.hidden.collidepoint(point) else None
        for key in self.OPTIONS:
            if getattr(self,key).collidepoint(point):
                return key
        if self.popup:
            for key,_,_,rect in self.menu_items[self.popup]:
                if rect.collidepoint(point):
                    return key
            return 'dismiss'
        if self.dock.collidepoint(point):
            return next((k for k,r in self.buttons.items() if r.collidepoint(point)),'dismiss')
        if self.slider.max_val > 0:
            if self.stats.collidepoint(point):
                return 'dismiss'
            if self.timeline.collidepoint(point):
                if point[0] < self.slider.rect.left:
                    return 'prev'
                if point[0] > self.slider.rect.right:
                    return 'next'
                return 'seek'
        return None

    def click(self, point):
        key = self.hit(point)
        if key in self.OPTIONS:
            self.popup = None if self.popup == key else key
            return 'dismiss'
        self.popup = None
        return key

    def palette(self,clock):
        dark = self.appearance=='dark' or self.appearance=='auto' and clock.intensity>=.5
        return NIGHT if dark else DAY

    def draw(self,screen,app,p):
        if not self.visible:
            panel(screen,self.hidden,14,p.surface)
            seal = city_mark(36)
            screen.blit(seal,seal.get_rect(center=self.hidden.center),special_flags=pygame.BLEND_PREMULTIPLIED)
            return
        pointer = app.mouse_pos
        clock,weather = app.daylight,app.weather
        wide = self.W >= 660
        panel(screen,self.menu,14,p.hover if self.popup=='menu' else p.surface)
        seal = city_mark(35 if wide else 32)
        screen.blit(seal,seal.get_rect(midleft=(self.menu.left+6,self.menu.centery)),
                    special_flags=pygame.BLEND_PREMULTIPLIED)
        if self.menu.width>44:
            label(screen,'AeroCity',(self.menu.x+(49 if wide else 42),self.menu.centery-1),
                  18 if wide else 14,p.text,True,'midleft',True)
        if wide:
            icon(screen,'down',(self.menu.right-16,self.menu.centery),16,p.muted)
        for name,kind,text,color in (
                ('places','places','Lokasi',p.green),('theme','theme','',p.text),
                ('climate',weather.season,weather.NAMES[weather.season],p.green),
                ('clock','moon' if clock.intensity>.67 else 'summer',clock.label,
                 WARM if p is NIGHT else INK if clock.intensity>.67 else (192,102,16))):
            r = getattr(self,name)
            panel(screen,r,14,p.hover if self.popup==name or r.collidepoint(pointer) else p.surface)
            if r.w<64:
                icon(screen,kind,r.center,24,color)
                continue
            icon(screen,kind,(r.left+(23 if wide else 17),r.centery),23 if wide else 19,color)
            label(screen,text,(r.x+(41 if wide else 31),r.centery),14 if wide else 12,p.text,True)
            icon(screen,'down',(r.right-(16 if wide else 11),r.centery),15 if wide else 13,p.muted)
        panel(screen,self.dock,18,p.surface)
        compact = self.W < 510
        size = 13 if compact else 14
        for k,text in (('start','Asal'),('end','Tujuan'),('acak','Acak'),('play',app.play_text),('reset','Hapus')):
            r = self.buttons[k]
            hover = r.collidepoint(pointer)
            selected = app.mode==k
            if k=='play':
                panel(screen,r,13,(255,211,117) if hover else WARM,False)
            elif selected or hover:
                panel(screen,r,13,p.text if selected else p.hover,False)
            fg = p.surface if selected else INK if k=='play' else p.text
            color = fg if selected else p.green if k=='start' else p.red if k=='end' else fg
            kind = 'pause' if k=='play' and app.is_playing else k
            glyph = 18 if compact else 21
            if compact and k in ('reset','acak'):
                icon(screen,kind,r.center,23,color)
                continue
            text_pic = text_image(text,size,fg,k=='play',False)
            gap = 4 if compact else 7
            x = r.centerx-(glyph+gap+text_pic.get_width())//2
            icon(screen,kind,(x+glyph//2,r.centery),glyph,color)
            screen.blit(text_pic,text_pic.get_rect(midleft=(x+glyph+gap,r.centery)))
        if self.slider.max_val>0:
            panel(screen,self.timeline,12,p.surface)
            self.slider.draw(screen,p)
            for sign,kind in ((-1,'prev'),(1,'next')):
                x = self.timeline.centerx+sign*(self.timeline.width//2-24)
                icon(screen,kind,(x,self.timeline.centery),20,p.text)
            self._metrics(screen,app,p)
        if self.popup:
            opts = self.menu_items[self.popup]
            panel(screen,opts[0][3].union(opts[-1][3]).inflate(10,10),12,p.surface)
            active = {'graph':app.static_ren.show_graph,'living':app.living_world.enabled,
                      'map':self.map_visible,'atmo:'+clock.mode:True,'weather:'+weather.mode:True,
                      'theme:'+self.appearance:True}
            for key,name,shortcut,r in opts:
                if key=='festival':
                    name = weather.plaza_name
                elif key=='island' and len(app.city['bridges'])==1:
                    name = 'Pulau kecil'
                if r.collidepoint(pointer):
                    panel(screen,r,8,p.hover,False)
                if active.get(key):
                    icon(screen,'check',(r.left+13,r.centery),15,p.green)
                label(screen,name,(r.left+26,r.centery),13,p.text,active.get(key,False))
                if shortcut:
                    label(screen,shortcut,(r.right-12,r.centery),12,p.muted,False,'midright')

    def _metrics(self,screen,app,p):
        panel(screen,self.stats,12,p.surface)
        route = app.final_path_anim
        complete = app.anim_progress >= app.total_anim_steps
        count = sum(leg['from'] is not leg['to'] and leg['end'] <= app.anim_progress for leg in route)
        seen = sum(n.eval_step <= app.anim_progress for n in app.active_nodes)
        shown = bool(route and app.anim_progress >= route[0]['start'])
        metrics = [('Simpul',str(count+int(shown))),('Ruas',str(count)),('Dikunjungi',str(seen)),
                   ('Jarak',f'{app.distance/10000:.2f} km' if shown else '-'),
                   ('Pencarian',f'{app.search_ms:.2f} ms' if shown or complete else '-')]
        for i,(key,val) in enumerate(metrics):
            x = self.stats.left+round((i+.5)*self.stats.w/len(metrics))
            label(screen,key,(x,self.stats.y+13),11,p.muted,False,'center')
            label(screen,val,(x,self.stats.y+32),14 if self.W>600 else 12,p.text,True,'center')


class MiniMap:
    def __init__(self,W,H):
        self.layout(W,H)
        self._key = None

    def layout(self,W,H):
        self.rect = pygame.Rect(16,H-(155 if W>=985 else 252),193,125)

    def _to_mm(self,pt):
        return (self.rect.width/2+(pt[0]-self.cx)*self.scale,
                self.rect.height/2+(pt[1]-self.cy)*self.scale)

    def world(self,point):
        return (self.cx+(point[0]-self.rect.centerx)/self.scale,
                self.cy+(point[1]-self.rect.centery)/self.scale)

    def draw(self,screen,city,cam,plan,progress,palette):
        key = city['seed'],palette
        if self._key != key:
            a,b,c,d = city['bounds']
            self.cx,self.cy = (a+c)/2,(b+d)/2
            self.scale = min((self.rect.w-16)/(c-a),(self.rect.h-16)/(d-b))
            self.map = pygame.Surface(self.rect.size)
            self.map.fill(palette.water)
            for island in city['islands']:
                pygame.draw.polygon(self.map,palette.land,[self._to_mm(p) for p in island.grass])
            for road in city['edges']:
                points = oriented(road,road[0],city['edge_curves'])
                pygame.draw.aalines(self.map,palette.road,False,[self._to_mm(p) for p in points])
            pygame.draw.aalines(self.map,palette.red,False,[self._to_mm(p) for p in city['rail_path'].points])
            for station in city['rail_stops']:
                pygame.draw.circle(self.map,palette.red,self._to_mm(station),2)
            self._key = key
        panel(screen,self.rect.inflate(8,8),5,palette.surface)
        screen.blit(self.map,self.rect)
        old = screen.get_clip()
        screen.set_clip(self.rect)
        def at(p):
            x,y = self._to_mm(p)
            return x+self.rect.left,y+self.rect.top
        for leg in plan:
            if leg['start'] <= progress:
                pygame.draw.lines(screen,WARM,False,[at(p) for p in leg['curve']],2)
        x,y = at(cam.screen_to_world(0,0))
        pygame.draw.rect(screen,PAPER,(x,y,cam.sw*self.scale/cam.zoom,cam.sh*self.scale/cam.zoom),2)
        screen.set_clip(old)


class ZoomControls:
    def __init__(self,W,H):
        self.rect = pygame.Rect(W-59,H-(154 if W>=700 else 252),42,132)
        self.buttons = {name:pygame.Rect(self.rect.x,self.rect.y+i*44,42,44)
                        for i,name in enumerate(('in','out','center'))}

    def click(self,p):
        return next((k for k,r in self.buttons.items() if r.collidepoint(p)),None)

    def draw(self,screen,palette):
        panel(screen,self.rect,13,palette.surface)
        for name,r in self.buttons.items():
            icon(screen,name,r.center,23,palette.text)
            if name!='center':
                pygame.draw.line(screen,palette.hover,(r.centerx-12,r.bottom),(r.centerx+12,r.bottom))
