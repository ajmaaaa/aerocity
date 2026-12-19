"""A title over the working harbor. Secondary commands stay in a small menu."""
import pygame
from src.ui.hud import label, panel, text_image
from src.ui.marks import INK, PAPER, WARM, icon, city_mark


class TitleScreen:
    def __init__(self,W,H):
        self.active = True
        self.exiting = False
        self.show_guide = False
        self.more = False
        self.pointer = (-1,-1)
        self.fade = 1.0
        self.action = 'start'
        self.layout(W,H)

    def layout(self,W,H):
        self.W,self.H = W,H
        s = self.scale = max(.62,min(1.3,W/1080,H/705))
        self.left = x = max(25,round(W*.072))
        self.cy = cy = int(H*.495)
        width = max(212,round(264*s))
        self._btn_rects = {
            'start':pygame.Rect(x,cy+int(43*s),width,max(44,round(60*s))),
            'guide':pygame.Rect(x,cy+int(125*s),width//2,round(40*s)),
            'more':pygame.Rect(x+width//2,cy+int(125*s),width//2,round(40*s)),
        }
        row = max(31,round(39*s))
        self.options = {k:pygame.Rect(x+6,cy+round(25*s)+i*row,width-12,row)
                        for i,k in enumerate(('demo','regen','quit','back'))}
        self.guide = pygame.Rect(0,0,min(W-34,454),min(H-30,362))
        self.guide.center = W//2,H//2
        self.close = pygame.Rect(0,0,110,36)
        self.close.midbottom = self.guide.centerx,self.guide.bottom-20
        self._art = None

    def open(self):
        self.active = True
        self.more = self.show_guide = self.exiting = False
        self.fade = 1.0

    def start_exit(self, action='start'):
        if not self.exiting:
            self.action = action
            self.exiting = True
            self.show_guide = self.more = False

    def update(self,dt_ms,mx,my):
        self.pointer = mx,my
        if self.exiting:
            self.fade = max(0, self.fade-dt_ms/310)
            if self.fade == 0:
                self.active = self.exiting = False
                self._art = None
                return self.action

    def handle_click(self,mx,my):
        if self.exiting:
            return
        if self.show_guide:
            if self.close.collidepoint(mx,my) or not self.guide.collidepoint(mx,my):
                self.show_guide = False
            return
        buttons = self.options if self.more else self._btn_rects
        key = next((k for k,v in buttons.items() if v.collidepoint(mx,my)),None)
        self.more = key == 'more'
        if key in ('start','demo'):
            self.start_exit(key)
            return 'transition'
        if key == 'guide':
            self.show_guide = True
        if key in ('regen','quit'):
            return key

    def _lettering(self):
        s,x,y = self.scale,self.left,self.cy
        lettering = round(84*s)
        aero = text_image('Aero',lettering,PAPER,True,True)
        city = text_image('City',lettering,WARM,True,True)
        end = x+aero.get_width()+city.get_width()
        width = min(self.W,max(round(self.W*.66),end+round(202*s)))
        art = pygame.Surface((width,self.H),pygame.SRCALPHA)
        ramp = pygame.Surface((width,1),pygame.SRCALPHA)
        for i in range(width):
            t = max(0,(i-width*.24)/(width*.76))
            ramp.set_at((i,0),(16,46,40,round(226*(1-t*t*(3-2*t)))))
        pygame.transform.scale(ramp,art.get_size(),art)
        seal = city_mark(round(72*s))
        sy = y-round(141*s)
        art.blit(seal,seal.get_rect(midleft=(x-2,sy)),special_flags=pygame.BLEND_PREMULTIPLIED)
        start = x+round(84*s)
        label(art,'K O T A   P E S I S I R',(start,sy+round(4*s)),max(10,round(s*12)),PAPER,True)
        line = y-round(45*s)
        left = x-round(4*s)
        art.blit(aero,aero.get_rect(midleft=(left,line)))
        art.blit(city,city.get_rect(midleft=(left+aero.get_width(),line)))
        return art

    def draw(self,screen,palette):
        if self._art is None:
            self._art = self._lettering()
        self._art.set_alpha(round(255*self.fade))
        screen.blit(self._art,(0,0))
        if self.exiting:
            return
        s = self.scale
        if self.more:
            labels = {'demo':'Demo rute A*', 'regen':'Kota baru','quit':'Keluar','back':'Kembali'}
            menu = self.options['demo'].union(self.options['back']).inflate(14,14)
            panel(screen,menu,12,palette.surface)
            for k,r in self.options.items():
                if r.collidepoint(self.pointer):
                    panel(screen,r,8,palette.hover,False)
                label(screen,labels[k],(r.left+10,r.centery),max(12,round(15*s)),palette.text,k=='demo')
            return
        r = self._btn_rects['start']
        hovered = r.collidepoint(self.pointer)
        panel(screen,r,round(16*s),(255,216,120) if hovered else WARM)
        label(screen,'Mulai',(r.x+round(24*s),r.centery-1),max(16,round(21*s)),INK,True)
        icon(screen,'go',(r.right-round((30 if hovered else 35)*s),r.centery),max(23,round(29*s)))
        for key,text in (('guide','Panduan'),('more','Lainnya')):
            r = self._btn_rects[key]
            col = WARM if r.collidepoint(self.pointer) else PAPER
            size = max(12,round(15*s))
            img = text_image(text,size,col,True,False)
            icon_size = max(17,round(22*s))
            left = r.centerx-(icon_size+8+img.get_width())//2
            icon(screen,key,(left+icon_size//2,r.centery),icon_size,col)
            screen.blit(img,img.get_rect(midleft=(left+icon_size+8,r.centery)))
        if self.show_guide:
            self.draw_guide(screen,palette)

    def draw_guide(self,screen,palette):
        box = self.guide
        panel(screen,box,17,palette.surface)
        x = box.x+25
        label(screen,'Jelajahi kota',(x,box.y+35),23,palette.text,True,'midleft',True)
        items = [('Geser peta','Klik dan seret'),('Perbesar','Gulir ke atas'),
                 ('Susun rute','Pilih Asal, lalu Tujuan'),('Jalankan A*','Mulai atau Spasi'),
                 ('Waktu dan musim','Pilih jam atau cuaca'),('Jelajahi kota','Buka Lokasi')]
        for i,(k,v) in enumerate(items):
            y = box.y+74+i*min(35,(box.height-146)//6)
            label(screen,k,(x,y),13,palette.muted)
            label(screen,v,(box.right-25,y),13,palette.text,True,'midright')
        panel(screen,self.close,10,WARM,False)
        label(screen,'Kembali',self.close.center,14,INK,True,'center')
