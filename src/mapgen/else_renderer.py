import pygame
from src.ui.hud import label
from src.ui.marks import PAPER


class ElseRenderer:
    def __init__(self, screen, cam):
        self.screen = screen
        self.cam = cam

    def draw_pin(self, node, color, text):
        x,y = self.cam.world_to_screen(node.x,node.y)
        x,y = round(x),round(y)
        r = max(11,min(17,round(self.cam.zoom*24)))
        pygame.draw.ellipse(self.screen,(79,74,63),(x-6,y-2,12,5))
        pygame.draw.line(self.screen,PAPER,(x,y-21),(x,y),3)
        pygame.draw.circle(self.screen,PAPER,(x,y-24),r+2)
        pygame.draw.circle(self.screen,color,(x,y-24),r)
        label(self.screen,text,(x,y-24),14,PAPER,True,'center')
