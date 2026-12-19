import pygame
import math


class BasePlatform:
    def __init__(self, x, y, path_type='dirt', rad_c=360, rad_r=240):
        self.x = x
        self.render_y = y
        self.y = y - 300
        self.path_type = path_type
        self.rad_c = rad_c
        self.rad_r = rad_r

        self.selected = False
        self.active_handle = None

    def get_corners(self):
        cx, cy = self.x, self.render_y
        p_top = (cx - self.rad_c + self.rad_r, cy - (self.rad_c + self.rad_r) * 0.5)
        p_right = (cx + self.rad_c + self.rad_r, cy + (self.rad_c - self.rad_r) * 0.5)
        p_bot = (cx + self.rad_c - self.rad_r, cy + (self.rad_c + self.rad_r) * 0.5)
        p_left = (cx - self.rad_c - self.rad_r, cy + (-self.rad_c + self.rad_r) * 0.5)
        return p_top, p_right, p_bot, p_left

    def render(self, screen, atmo=None):
        cx, cy = self.x, self.render_y
        night_k = atmo['lights_intensity'] if atmo else 0.0
        dim = 1.0 - 0.52 * night_k

        def tint(col):
            return (
                max(0, min(255, int(col[0] * dim))),
                max(0, min(255, int(col[1] * dim))),
                max(0, min(255, int(col[2] * (dim + 0.08 * night_k)))),
            )

        if self.path_type == 'dirt':
            c_curb_top = tint((224, 222, 210))
            c_top = tint((126, 194, 108))
            c_inner = tint((110, 180, 96))
            c_left = tint((166, 162, 148))
            c_right = tint((134, 130, 118))
            c_grid = tint((98, 166, 86))
        elif self.path_type == 'cement':
            # Warm sunlit travertine/ivory architectural plaza block (Pinterest ref style!)
            c_curb_top = tint((238, 232, 222))
            c_top = tint((224, 220, 214))
            c_inner = tint((212, 214, 220))
            c_left = tint((182, 178, 174))
            c_right = tint((152, 152, 158))
            c_grid = tint((196, 198, 206))
        else:
            # Cozy residential block with paved courtyard + warm sidewalk rim!
            c_curb_top = tint((236, 228, 216))
            c_top = tint((192, 190, 188))
            c_inner = tint((148, 204, 122))
            c_left = tint((166, 162, 156))
            c_right = tint((136, 134, 132))
            c_grid = tint((168, 168, 170))

        tinggi = max(2, int(min(self.rad_c, self.rad_r) * 0.045))
        tinggi = min(tinggi, 8)

        p_top, p_right, p_bot, p_left = self.get_corners()

        # Soft ground AO drop-shadow under platform
        sh_off = max(2, tinggi + 2)
        pts_sh = [
            (p_left[0] + sh_off, p_left[1] + sh_off),
            (p_bot[0] + sh_off, p_bot[1] + sh_off),
            (p_right[0] + sh_off, p_right[1] + sh_off),
            (p_top[0] + sh_off, p_top[1] + sh_off),
        ]
        pygame.draw.polygon(screen, tint((76, 118, 66)), pts_sh)

        # Extruded raised curb walls
        pts_atas = [p_top, p_left, p_bot, p_right]
        pts_kiri = [p_left, p_bot, (p_bot[0], p_bot[1] + tinggi), (p_left[0], p_left[1] + tinggi)]
        pts_kanan = [p_bot, p_right, (p_right[0], p_right[1] + tinggi), (p_bot[0], p_bot[1] + tinggi)]

        pygame.draw.polygon(screen, c_left, pts_kiri)
        pygame.draw.polygon(screen, c_right, pts_kanan)
        pygame.draw.polygon(screen, c_curb_top, pts_atas)

        # Inset plaza / courtyard surface (creates clean sidewalk rim around every city block!)
        def inset_poly(ratio):
            return [
                (cx + (pt[0] - cx) * ratio, cy + (pt[1] - cy) * ratio)
                for pt in pts_atas
            ]

        if self.rad_c > 12 and self.rad_r > 12:
            pts_main = inset_poly(0.91)
            pygame.draw.polygon(screen, c_top, pts_main)

            if self.path_type == 'asphalt':
                # Cozy residential green garden inset with crisp stone trim
                pts_lawn = inset_poly(0.80)
                pygame.draw.polygon(screen, c_inner, pts_lawn)
                # Subtle walking paths forming a + cross inside residential yard
                m0 = ((pts_lawn[0][0] + pts_lawn[1][0]) * 0.5, (pts_lawn[0][1] + pts_lawn[1][1]) * 0.5)
                m1 = ((pts_lawn[1][0] + pts_lawn[2][0]) * 0.5, (pts_lawn[1][1] + pts_lawn[2][1]) * 0.5)
                m2 = ((pts_lawn[2][0] + pts_lawn[3][0]) * 0.5, (pts_lawn[2][1] + pts_lawn[3][1]) * 0.5)
                m3 = ((pts_lawn[3][0] + pts_lawn[0][0]) * 0.5, (pts_lawn[3][1] + pts_lawn[0][1]) * 0.5)
                pw = max(1, int(min(self.rad_c, self.rad_r) * 0.055))
                pygame.draw.line(screen, c_curb_top, m0, m2, pw)
                pygame.draw.line(screen, c_curb_top, m1, m3, pw)
            elif self.path_type == 'cement':
                # Subtle architectural plaza tile lines + green corner planter strips
                pts_plaza = inset_poly(0.84)
                pygame.draw.polygon(screen, c_inner, pts_plaza)
                # Subtle tile grid seams (3x3)
                if min(self.rad_c, self.rad_r) > 26:
                    for k in (1, 2):
                        t = k / 3.0
                        a1 = (pts_plaza[0][0] + (pts_plaza[1][0] - pts_plaza[0][0]) * t,
                              pts_plaza[0][1] + (pts_plaza[1][1] - pts_plaza[0][1]) * t)
                        a2 = (pts_plaza[3][0] + (pts_plaza[2][0] - pts_plaza[3][0]) * t,
                              pts_plaza[3][1] + (pts_plaza[2][1] - pts_plaza[3][1]) * t)
                        pygame.draw.line(screen, c_grid, a1, a2, 1)
                        b1 = (pts_plaza[0][0] + (pts_plaza[3][0] - pts_plaza[0][0]) * t,
                              pts_plaza[0][1] + (pts_plaza[3][1] - pts_plaza[0][1]) * t)
                        b2 = (pts_plaza[1][0] + (pts_plaza[2][0] - pts_plaza[1][0]) * t,
                              pts_plaza[1][1] + (pts_plaza[2][1] - pts_plaza[1][1]) * t)
                        pygame.draw.line(screen, c_grid, b1, b2, 1)
                    # Decorative emerald planter triangles at corners
                    planter_col = tint((92, 182, 96))
                    for ci in range(4):
                        pc = pts_main[ci]
                        pn = pts_main[(ci + 1) % 4]
                        pp = pts_main[(ci - 1) % 4]
                        q1 = (pc[0] + (pn[0] - pc[0]) * 0.14, pc[1] + (pn[1] - pc[1]) * 0.14)
                        q2 = (pc[0] + (pp[0] - pc[0]) * 0.14, pc[1] + (pp[1] - pc[1]) * 0.14)
                        pygame.draw.polygon(screen, planter_col, [pc, q1, q2])

        pygame.draw.aalines(screen, c_left, True, pts_kiri)
        pygame.draw.aalines(screen, c_right, True, pts_kanan)
        pygame.draw.aalines(screen, tint((148, 158, 170)), True, pts_atas)

    def check_handle_click(self, mouse_pos, camera_x, camera_y, zoom, offset_x, offset_y):
        cx, cy = self.x, self.render_y
        p_top, p_right, p_bot, p_left = self.get_corners()
        handles = {'top': p_top, 'right': p_right, 'bottom': p_bot, 'left': p_left}
        for name, pt in handles.items():
            scr_x = (pt[0] - camera_x) * zoom + offset_x
            scr_y = (pt[1] - camera_y) * zoom + offset_y
            if math.hypot(mouse_pos[0] - scr_x, mouse_pos[1] - scr_y) <= 15:
                return name
        return None

    def resize_with_mouse(self, mouse_pos):
        if not self.active_handle:
            return
        cx, cy = self.x, self.render_y
        dx = mouse_pos[0] - cx
        dy = mouse_pos[1] - cy
        c = dy + dx * 0.5
        r = dy - dx * 0.5
        if self.active_handle == 'right':
            self.rad_c = max(40, int(c))
            self.rad_r = max(40, int(-r))
        elif self.active_handle == 'bottom':
            self.rad_c = max(40, int(c))
            self.rad_r = max(40, int(r))
        elif self.active_handle == 'left':
            self.rad_c = max(40, int(-c))
            self.rad_r = max(40, int(r))
        elif self.active_handle == 'top':
            self.rad_c = max(40, int(-c))
            self.rad_r = max(40, int(-r))
        self.y = self.render_y - 300

    def is_point_inside(self, pt):
        p_top, p_right, p_bot, p_left = self.get_corners()
        poly = [p_top, p_left, p_bot, p_right]
        num = len(poly)
        inside = False
        p1x, p1y = poly[0]
        for i in range(num + 1):
            p2x, p2y = poly[i % num]
            if pt[1] > min(p1y, p2y):
                if pt[1] <= max(p1y, p2y):
                    if pt[0] <= max(p1x, p2x):
                        if p1y != p2y:
                            xinters = (pt[1] - p1y) * (p2x - p1x) / (p2y - p1y) + p1x
                        if p1x == p2x or pt[0] <= xinters:
                            inside = not inside
            p1x, p1y = p2x, p2y
        return inside
