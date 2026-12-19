import pygame
from src.ui.hud import label
from src.ui.marks import city_mark


def show_loading_screen(screen,palette):
    screen.fill(palette.surface)
    x,y = screen.get_rect().center
    emblem = city_mark(92)
    screen.blit(emblem,emblem.get_rect(center=(x,y-22)),special_flags=pygame.BLEND_PREMULTIPLIED)
    label(screen,'Menyiapkan kota',(x,y+50),16,palette.text,True,'center')
    pygame.display.flip()
    pygame.event.pump()
