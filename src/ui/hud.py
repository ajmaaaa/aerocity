"""Crisp small type and antialiased map controls."""
from functools import lru_cache
import pygame
from src.ui.marks import INK, PAPER, WARM


@lru_cache(maxsize=22)
def _font(size,bold,display):
    family = ('manropeextrabold,manrope,segoeui,dejavusans,arial' if display else
              'manrope,plusjakartasans,segoeui,dejavusans,arial')
    return pygame.font.SysFont(family,size,bold=bold)


@lru_cache(maxsize=152)
def text_image(text,size,color,bold,display):
    # Supersample the glyph coverage, not the whole HUD or window.
    aa = 2
    pic = _font(size*aa,bold,display).render(text,True,color)
    w,h = pic.get_size()
    pic = pygame.transform.smoothscale(pic,(max(1,round(w/aa)),max(1,round(h/aa))))
    pic.fill((*color,0),special_flags=pygame.BLEND_RGB_MAX)
    return pic


def label(screen,text,pos,size=14,color=INK,bold=False,anchor='midleft',display=False):
    pic = text_image(text,size,color,bold,display)
    rect = pic.get_rect(**{anchor:pos})
    screen.blit(pic,rect)
    return rect


@lru_cache(maxsize=32)
def _shape(size,radius,col,shadow):
    w,h = size
    factor = 3 if w*h<52000 else 2
    extra = 3 if shadow else 0
    pic = pygame.Surface((w*factor,(h+extra)*factor),pygame.SRCALPHA)
    rect = pygame.Rect(0,0,w*factor,h*factor)
    if shadow:
        pygame.draw.rect(pic,(28,46,38,75),rect.move(0,extra*factor),border_radius=radius*factor)
    pygame.draw.rect(pic,col,rect,border_radius=radius*factor)
    if shadow:
        pic = pic.premul_alpha()
    return pygame.transform.smoothscale(pic,(w,h+extra))


def panel(surf,rect,radius=11,col=PAPER,shadow=True):
    surf.blit(_shape(rect.size,radius,col,shadow),rect,special_flags=pygame.BLEND_PREMULTIPLIED)


def draw_badge(screen,text,W,top):
    pic = text_image(text,14,INK,True,False)
    r = pic.get_rect(midtop=(W//2,top))
    panel(screen,r.inflate(28,14),9,WARM)
    screen.blit(pic,r)


def draw_tooltip(screen,building,mx,my,palette,weather):
    name = weather.plaza_name if building['type']=='AlunAlun' else building['name']
    title = text_image(name,14,palette.text,True,False)
    category = text_image(building['category'],12,palette.muted,False,False)
    rect = pygame.Rect(0,0,max(title.get_width(),category.get_width())+28,55)
    rect.midbottom = mx,my-14
    rect.clamp_ip(screen.get_rect().inflate(-14,-14))
    panel(screen,rect,11,palette.surface)
    screen.blit(title,(rect.x+14,rect.y+7))
    screen.blit(category,(rect.x+14,rect.y+29))
