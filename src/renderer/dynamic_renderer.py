"""Draw the search front and route on the pavement, beneath vehicles."""
import pygame
from src.core.lanes import Track


class DynamicRenderer:
    def __init__(self, screen, cam):
        self.screen, self.cam = screen, cam
        self.overlay = None

    def draw_anim_layer_ground(self, search, path, progress):
        if self.overlay is None or self.overlay.get_size() != self.screen.get_size():
            self.overlay = pygame.Surface(self.screen.get_size(),pygame.SRCALPHA)
        ov = self.overlay
        ov.fill((0,0,0,0))
        ws = self.cam.world_to_screen
        driving = path and progress >= path[0]['start']
        for leg in search:
            if progress <= leg['start']:
                break
            points = leg['curve']
            active = progress < leg['end']
            if active:
                line = Track(points)
                points = line.portion(0,line.length*(progress-leg['start'])/(leg['end']-leg['start']))
            color = (245,148,98) if leg['dir'] == 'b' else (122,237,179)
            pts = [ws(*p) for p in points]
            thickness = max(2,round(self.cam.zoom*13))
            pygame.draw.lines(ov,(*color,70 if driving else 186),False,pts,thickness)
            if active:
                pygame.draw.circle(ov, (255,251,222,240),pts[-1],max(3,thickness))
        if driving:
            for leg in path:
                line = [ws(*p) for p in leg['curve']]
                col = (252,215,103,236) if progress >= leg['start'] else (255,244,189,169)
                width = max(3,round(self.cam.zoom*14))
                pygame.draw.lines(ov,(91,66,45,140),False,line,width+2)
                pygame.draw.lines(ov,col,False,line,width)
                pygame.draw.aalines(ov,col,False,line)
        self.screen.blit(ov,(0,0))
