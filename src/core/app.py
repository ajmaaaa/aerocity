import random
import pygame
from config import SCREEN_W, SCREEN_H, FPS
from src.algorithm.pathfinder import route_graph, run_astar_anim
from src.core.city_gen import MapGen
from src.core.daylight import Daylight
from src.core.weather import Weather
from src.core.geometry import find_closest_road_point
from src.core.graph import Node, distance
from src.core.living_world import LivingWorld
from src.mapgen.building_renderer import BuildingRenderer
from src.mapgen.else_renderer import ElseRenderer
from src.renderer.camera import Camera
from src.renderer.dynamic_renderer import DynamicRenderer
from src.renderer.static_renderer import StaticRenderer
from src.ui.hud import draw_badge, draw_tooltip
from src.ui.marks import GREEN, RED, city_mark
from src.ui.loading import show_loading_screen
from src.ui.ribbon import Ribbon, ZoomControls, MiniMap
from src.ui.title_screen import TitleScreen


SHORTCUTS = {
    pygame.K_0:'atmo:auto', pygame.K_1:'atmo:day', pygame.K_2:'atmo:sunset', pygame.K_3:'atmo:night',
    pygame.K_4:'weather:auto', pygame.K_5:'weather:spring', pygame.K_6:'weather:summer',
    pygame.K_7:'weather:rain', pygame.K_8:'weather:winter',
    pygame.K_f:'festival', pygame.K_j:'tower', pygame.K_u:'island', pygame.K_v:'airport',
    pygame.K_s:'school', pygame.K_y:'park', pygame.K_k:'theme',
    pygame.K_t:'station', pygame.K_p:'port', pygame.K_d:'skyline', pygame.K_i:'mosque', pygame.K_w:'whale',
    pygame.K_m:'map', pygame.K_n:'gen', pygame.K_c:'center', pygame.K_g:'graph', pygame.K_l:'living',
    pygame.K_a:'start', pygame.K_b:'end', pygame.K_r:'reset', pygame.K_SPACE:'play', pygame.K_RETURN:'play',
    pygame.K_h:'hide', pygame.K_LEFT:'prev', pygame.K_RIGHT:'next', pygame.K_MINUS:'out', pygame.K_EQUALS:'in',
}


# Target model, vertical framing and offset from the ground anchor in lot widths.
LANDMARKS = {
    'mosque':('Masjid',.86,.17), 'festival':('AlunAlun',.91,.18),
    'tower':('MenaraJam',1.22,.29), 'airport':('Bandara',.6,.04),
    'school':('Sekolah',.66,.06), 'park':('Taman',.6,.03),
    'skyline':('PencakarLangit',1.5,.28),
}


class App:
    def __init__(self, seed=None, start_in_title=True):
        pygame.display.init()
        pygame.font.init()
        pygame.display.set_icon(city_mark(64))
        width,height = pygame.display.get_desktop_sizes()[0]
        size = min(SCREEN_W,max(540,width-52)),min(SCREEN_H,max(400,height-90))
        self.screen = pygame.display.set_mode(size,pygame.RESIZABLE)
        pygame.display.set_caption('AeroCity  /  Pencarian rute A*')
        self.running = True
        self.daylight = Daylight()
        self.weather = Weather()
        self.cam = Camera(*size)
        self.title_screen = TitleScreen(*size)
        self.title_screen.active = start_in_title
        self.ribbon = Ribbon(*size)
        self.minimap = MiniMap(*size)
        self.mouse_pos = (-1,-1)
        self.hover_time = 0.0
        self.drag_origin = None
        self.dragging = False
        self.minimap_drag = False
        self._sync_viewport(*size)
        self._do_generate(seed)

    def _sync_viewport(self, W, H):
        self.cam.sw,self.cam.sh = W,H
        self._zoom_plate = None
        self.title_screen.layout(W,H)
        self.ribbon.layout(W,H)
        self.minimap.layout(W,H)
        self.zoom_controls = ZoomControls(W,H)
        if not hasattr(self,'static_ren'):
            self.static_ren = StaticRenderer(self.screen,self.cam)
            self.dynamic_ren = DynamicRenderer(self.screen,self.cam)
            self.building_ren = BuildingRenderer(self.screen,self.cam)
            self.else_ren = ElseRenderer(self.screen,self.cam)
        else:
            for renderer in (self.static_ren,self.dynamic_ren,self.building_ren,self.else_ren):
                renderer.screen = self.screen
        if hasattr(self,'city') and self.title_screen.active:
            self._title_view()

    def _title_view(self):
        x,y = self.city['harbor']
        z = min(self.cam.sw/3130,self.cam.sh/1890)
        self.cam.focus(x-607,y-216,z,instant=True)

    def center_camera_on_island(self):
        a,b,c,d = self.city['bounds']
        z = min((self.cam.sw-56)/(c-a+280),(self.cam.sh-125)/(d-b+220))
        self.cam.focus((a+c)/2,(b+d)/2+8/z,z,instant=True)
        self.auto_cam = 'free'

    def _do_generate(self, seed=None):
        self._zoom_plate = None
        show_loading_screen(self.screen,self.ribbon.palette(self.daylight))
        self.city = MapGen(seed).compile_graph()
        self.island_index = 0
        self.living_world = LivingWorld(self.city)
        self._reset_path()
        if self.title_screen.active:
            self._title_view()
        else:
            self.center_camera_on_island()

    def _clear_search_results(self):
        self.is_playing = False
        self.auto_cam = 'free'
        self.living_world.traffic.remove_player()
        self.search_edges_anim = []
        self.final_path_anim = []
        self.dynamic_ren.overlay = None
        self.anim_progress = self.total_anim_steps = 0.0
        self.active_nodes = self.city['nodes']
        self.ribbon.slider.val = self.ribbon.slider.max_val = 0.0

    def _reset_path(self):
        self.start_node = self.end_node = None
        self.start_edge = self.end_edge = None
        self.mode = None
        self._clear_search_results()

    def _run_astar(self):
        if self.start_node is None or self.end_node is None:
            return
        world = getattr(self,'living_world',None)
        lanes = world.traffic.lanes if world else None
        with route_graph(self.city,self.start_node,self.end_node,self.start_edge,self.end_edge) as graph:
            self.active_nodes,_,curves = graph
            result = run_astar_anim(self.start_node,self.end_node,self.active_nodes,curves,lanes=lanes)
        self.search_edges_anim,self.final_path_anim,self.distance,self.search_ms,self.total_anim_steps = result
        self.ribbon.slider.max_val = self.total_anim_steps
        self.anim_progress = 0.0
        self.mode = None

    @property
    def play_text(self):
        if self.is_playing:
            return 'Jeda'
        if self.anim_progress > 0:
            return 'Ulangi' if self.anim_progress >= self.total_anim_steps else 'Lanjut'
        return 'Mulai'

    def _select_point(self,point):
        pos = self.cam.screen_to_world(*point)
        p,edge = find_closest_road_point(*pos,self.city['edges'],self.city['edge_curves'])
        if p is None or edge is None or distance(p,pos) > max(120,32/self.cam.zoom):
            return
        other = self.end_node if self.mode == 'start' else self.start_node
        if other is not None and distance(other.point,p) < 18:
            return
        self._clear_search_results()
        node = next((n for n in edge if distance(n.point,p)<.01),None)
        if node is None:
            node = Node(*p)
        else:
            edge = None
        if self.mode == 'start':
            self.start_node,self.start_edge = node,edge
            self.mode = 'end' if self.end_node is None else None
        else:
            self.end_node,self.end_edge = node,edge
            self.mode = 'start' if self.start_node is None else None

    def _toggle_play(self):
        if self.is_playing:
            self.is_playing = False
            return
        if self.start_node is None or self.end_node is None:
            self.mode = 'start' if self.start_node is None else 'end'
            return
        self.mode = None
        if not self.final_path_anim:
            self._run_astar()
            if not self.final_path_anim:
                return
        if self.anim_progress >= self.total_anim_steps:
            self.anim_progress = 0.0
        if self.anim_progress == 0:
            self.center_camera_on_island()
            self.auto_cam = 'route'
        self.is_playing = True

    def _seek(self, value):
        if not self.final_path_anim:
            return
        self.is_playing = False
        self.living_world.traffic.remove_player()
        self.anim_progress = max(0,min(self.total_anim_steps,value))
        self.ribbon.slider.val = self.anim_progress
        if self.final_path_anim[0]['start'] <= self.anim_progress < self.total_anim_steps:
            self.living_world.traffic.enter_route(self.final_path_anim,self.anim_progress)

    def _step_anim(self, direction):
        if self.final_path_anim:
            delta = .112 if self.anim_progress < self.final_path_anim[0]['start'] else .38
            self._seek(self.anim_progress+direction*delta)

    def _update_world(self,dt):
        world = self.living_world
        traffic = world.traffic
        play = self.is_playing and not self.title_screen.active
        drive = False
        if play:
            depart = self.final_path_anim[0]['start']
            if self.anim_progress < depart:
                self.anim_progress = min(depart,self.anim_progress+dt)
            if self.anim_progress >= depart:
                drive = True
                if traffic.player is None:
                    traffic.enter_route(self.final_path_anim,self.anim_progress)
        world.update(dt,drive)
        car = traffic.player
        if drive and car:
            self.anim_progress = car.progress
            if car.step == len(self.final_path_anim)-1 and car.s >= self.final_path_anim[-1]['s1']-.0001:
                self.anim_progress = self.total_anim_steps
                self.is_playing = False
                self.auto_cam = 'free'
                traffic.remove_player()
        if self.auto_cam == 'route' and car:
            (x,y),axis = car.pose
            z = min(.76,self.cam.sw/1430)
            self.cam.focus(x+axis[0]*85,y+axis[1]*38-62,z,instant=self.cam.zoom!=z)
        elif self.auto_cam == 'whale':
            whale = world.coast.whale
            z = min(self.cam.MAX,self.cam.sw/568,(self.cam.sh-120)/308)
            lift = max(0,whale['z']-20)*.62
            self.cam.focus(whale['x'],whale['y']-63-lift,z,instant=self.cam.zoom!=z)
        self.ribbon.slider.val = self.anim_progress
        self.daylight.advance(dt)
        self.weather.advance(dt)
        self.cam.advance(dt,follow=self.auto_cam=='whale' or (self.auto_cam=='route' and car is not None))

    def _place(self,key):
        self.auto_cam = 'free'
        if key == 'port':
            x,y = self.city['harbor']
            self.cam.focus(x+401,y+79,min(self.cam.sw/2120,self.cam.sh/1270),instant=True)
        elif key == 'station':
            x,y,_ = self.city['rail_stops'][1]
            self.cam.focus(x,y-60,min(self.cam.sw/1000,self.cam.sh/595),instant=True)
        elif key == 'whale':
            self.auto_cam = 'whale'
        elif key == 'island':
            self.island_index = self.island_index%len(self.city['bridges'])+1
            xs,ys = zip(*self.city['islands'][self.island_index].sand)
            z = min((self.cam.sw-48)/(max(xs)-min(xs)),(self.cam.sh-154)/(max(ys)-min(ys)))
            self.cam.focus((max(xs)+min(xs))/2,(max(ys)+min(ys))/2,z,instant=True)
        else:
            target, height, shift = LANDMARKS[key]
            b = next(b for b in self.city['buildings'] if b['type']==target)
            width = b['width']
            z = min(self.cam.sw*.68,(self.cam.sh-150)/height)/width
            if key=='skyline':
                z = self.cam.sw/2170
            self.cam.focus(b['x'],b['y']-width*shift,z,instant=True)

    def _zoom(self,factor,pivot=None):
        self.auto_cam = 'free'
        self.cam.magnify(factor,pivot)

    def _handle_action(self,action):
        if action in ('start','end'):
            self.mode = action
            self.is_playing = False
            self.auto_cam = 'free'
        elif action == 'play':
            self._toggle_play()
        elif action == 'reset':
            self._reset_path()
        elif action == 'acak':
            self._reset_path()
            nodes = [n for n in self.city['nodes'] if not n.is_roundabout]
            self.start_node,self.end_node = random.sample(nodes,2)
            self.center_camera_on_island()
        elif action in ('in','out'):
            self._zoom(1.36 if action=='in' else 1/1.36)
        elif action == 'center':
            self.center_camera_on_island()
        elif action in LANDMARKS or action in ('port','station','whale','island'):
            self._place(action)
        elif action in ('gen','regen'):
            self._do_generate()
        elif action == 'graph':
            self.static_ren.show_graph = not self.static_ren.show_graph
        elif action == 'map':
            self.ribbon.map_visible = not self.ribbon.map_visible
        elif action == 'hide':
            self.ribbon.visible = not self.ribbon.visible
            self.ribbon.popup = None
        elif action == 'living':
            self.living_world.enabled = not self.living_world.enabled
        elif action == 'theme':
            self.ribbon.visible = True
            self.ribbon.popup = 'theme'
        elif action.startswith('theme:'):
            self.ribbon.appearance = action.split(':')[1]
        elif action.startswith('atmo:'):
            self.daylight.select(action.split(':')[1])
        elif action.startswith('weather:'):
            self.weather.select(action.split(':')[1])
        elif action in ('prev','next'):
            self._step_anim(1 if action=='next' else -1)
        elif action == 'seek':
            self.ribbon.slider.dragging = True
            self._seek(self.ribbon.slider.seek(self.mouse_pos[0]))
        elif action == 'home':
            self.title_screen.open()
            self.auto_cam = 'free'
            self.is_playing = False
            self.mode = None
            self._title_view()
        elif action == 'quit':
            self.running = False

    def _on_map(self,pos):
        self.auto_cam = 'free'
        self.cam.focus(*self.minimap.world(pos),self.cam.zoom,instant=True)

    def _keydown(self,key):
        ts = self.title_screen
        if key == pygame.K_F11:
            pygame.display.toggle_fullscreen()
            self._sync_viewport(*self.screen.get_size())
        elif ts.active:
            if key == pygame.K_ESCAPE:
                if ts.show_guide or ts.more:
                    ts.show_guide = ts.more = False
                else:
                    ts.more = True
            elif key in (pygame.K_RETURN,pygame.K_SPACE):
                if ts.show_guide:
                    ts.show_guide = False
                else:
                    ts.start_exit()
        elif key == pygame.K_ESCAPE:
            if self.ribbon.popup or self.mode:
                self.ribbon.popup = self.mode = None
            else:
                self._handle_action('home')
        elif key in SHORTCUTS:
            self.ribbon.popup = None
            self._handle_action(SHORTCUTS[key])

    def _mouse_down(self,event):
        if self.title_screen.active:
            if event.button == 1:
                act = self.title_screen.handle_click(*event.pos)
                if act in ('regen','quit'):
                    self._handle_action(act)
            return
        if event.button == 3:
            self.mode = self.ribbon.popup = None
            return
        if event.button == 1:
            act = self.ribbon.click(event.pos)
            if self.ribbon.visible:
                if self.cam.sw >= 660 and not act:
                    act = self.zoom_controls.click(event.pos)
                if not act and self.ribbon.map_visible and self.minimap.rect.collidepoint(event.pos):
                    self.minimap_drag = True
                    self._on_map(event.pos)
                    return
            if act:
                self._handle_action(act)
                return
        if event.button in (1,2):
            self.drag_origin = event.pos
            self.dragging = False

    def handle_event(self,event):
        if hasattr(event,'pos'):
            self.mouse_pos = event.pos
            self.hover_time = 0.0
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.KEYDOWN:
            self._keydown(event.key)
        elif event.type == pygame.MOUSEWHEEL and not self.title_screen.active:
            self._zoom(1.22**event.y,self.mouse_pos)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            self._mouse_down(event)
        elif event.type == pygame.MOUSEMOTION:
            if self.ribbon.slider.dragging:
                self._seek(self.ribbon.slider.seek(event.pos[0]))
            elif self.minimap_drag:
                self._on_map(event.pos)
            elif self.drag_origin is not None:
                dx,dy = event.pos[0]-self.drag_origin[0],event.pos[1]-self.drag_origin[1]
                if self.dragging or abs(dx)+abs(dy)>=4:
                    self.dragging = True
                    self.auto_cam = 'free'
                    self.cam.pan(dx,dy)
                    self.drag_origin = event.pos
        elif event.type == pygame.MOUSEBUTTONUP and event.button in (1,2):
            if self.drag_origin is not None and not self.dragging and self.mode and event.button==1:
                self._select_point(event.pos)
            self.drag_origin = None
            self.ribbon.slider.dragging = self.minimap_drag = self.dragging = False

    def _draw_scene(self,moving):
        self.static_ren.draw_map(self.city,moving=moving,season=self.weather.ground)
        self.living_world.coast.draw_ocean(self.screen,self.cam,self.daylight.atmo)
        if not self.title_screen.active and self.search_edges_anim:
            self.dynamic_ren.draw_anim_layer_ground(self.search_edges_anim,self.final_path_anim,self.anim_progress)
        self.living_world.draw(self.screen,self.cam,self.building_ren,self.daylight,self.weather)

    def _draw_zoom(self):
        # A wheel gesture only needs the widest view. Reproject that one frame
        # while the camera eases instead of decoding every intermediate mip.
        # The controls and weather stay live; release it at native resolution.
        cam = self.cam
        x,y,z = cam.cam_x,cam.cam_y,cam.zoom
        w,h = self.screen.get_size()
        def crop(cx,cy,k):
            return pygame.Rect(round(w*.5+(x-cx-w/(2*z))*k),round(h*.5+(y-cy-h/(2*z))*k),
                               round(w*k/z),round(h*k/z))
        if self._zoom_plate is not None:
            pic,cx,cy,k = self._zoom_plate
            rect = crop(cx,cy,k)
            if (z<1.55*k or k==cam.target[2]) and pic.get_rect().contains(rect):
                pygame.transform.smoothscale(pic.subsurface(rect),(w,h),self.screen)
                return
        target = cam.target
        cx,cy,k = target if target[2]<z else (x,y,z)
        self._zoom_plate = None
        cam.cam_x,cam.cam_y,cam.zoom = cx,cy,k
        self._draw_scene(True)
        pic = self.screen.copy()
        self._zoom_plate = pic,cx,cy,k
        cam.cam_x,cam.cam_y,cam.zoom = x,y,z
        if k<z:
            rect = crop(cx,cy,k).clip(pic.get_rect())
            pygame.transform.smoothscale(pic.subsurface(rect),(w,h),self.screen)

    def render_frame(self,dt_ms=16.0):
        W,H = self.screen.get_size()
        if W < 420 or H < 340:
            W,H = max(420,W),max(340,H)
            self.screen = pygame.display.set_mode((W,H),pygame.RESIZABLE)
        if (W,H) != (self.cam.sw,self.cam.sh):
            self._sync_viewport(W,H)
        title = self.title_screen
        if title.active:
            result = title.update(dt_ms,*self.mouse_pos)
            if result:
                self.center_camera_on_island()
                if result == 'demo':
                    self._handle_action('acak')
                    self._toggle_play()
        self._update_world(dt_ms*.001)
        moving = self.cam.target is not None or self.dragging
        if self.cam.target and self.cam.target[2]!=self.cam.zoom:
            self._draw_zoom()
        else:
            self._zoom_plate = None
            self._draw_scene(moving)
        self.weather.draw(self.screen,self.daylight.intensity)
        rb = self.ribbon
        palette = rb.palette(self.daylight)
        if title.active:
            title.draw(self.screen,palette)
            return
        self.hover_time = 0.0 if moving else self.hover_time+dt_ms
        if self.static_ren.show_graph:
            self.static_ren.draw_graph(self.city['nodes'],self.city['edges'],self.city['edge_curves'])
        for n,col,text in ((self.start_node,GREEN,'A'),(self.end_node,RED,'B')):
            if n is not None:
                self.else_ren.draw_pin(n,col,text)
        if rb.visible:
            if rb.map_visible:
                self.minimap.draw(self.screen,self.city,self.cam,self.final_path_anim,self.anim_progress,palette)
            if W >= 660:
                self.zoom_controls.draw(self.screen,palette)
            if self.mode:
                msg = 'Pilih jalan asal' if self.mode=='start' else 'Pilih jalan tujuan'
                draw_badge(self.screen,msg,W,rb.dock.y-(68 if rb.slider.max_val else 29))
            elif (self.hover_time>380 and not self.is_playing and not rb.hit(self.mouse_pos)
                  and not (rb.map_visible and self.minimap.rect.collidepoint(self.mouse_pos))
                  and not (W>=660 and self.zoom_controls.rect.collidepoint(self.mouse_pos))):
                hover = self.building_ren.pick(self.mouse_pos)
                if hover:
                    draw_tooltip(self.screen,hover,*self.mouse_pos,palette,self.weather)
        rb.draw(self.screen,self,palette)

    def run(self):
        clock = pygame.time.Clock()
        minimized = False
        while self.running:
            dt = clock.tick(30 if self.title_screen.active else FPS)
            events = [pygame.event.wait()] if minimized else pygame.event.get()
            for event in events:
                if event.type == pygame.WINDOWMINIMIZED:
                    minimized = True
                elif event.type in (pygame.WINDOWRESTORED,pygame.WINDOWSHOWN):
                    minimized = False
                self.handle_event(event)
            if not minimized and self.running:
                self.render_frame(min(dt,100))
                pygame.display.flip()
        self.building_ren.atlas.file.close()
        pygame.quit()
