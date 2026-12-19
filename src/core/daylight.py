"""A continuous local clock, shared by the color grade, windows and streetlights."""


class Daylight:
    PERIOD = 240.0
    PRESETS = {'day': 11.0, 'sunset': 18.0, 'night': 22.0}
    # Hour, daylight RGB multipliers, intensity of artificial illumination.
    STOPS = ((0, (83, 105, 143), 1.), (4.6, (83, 105, 143), 1.),
             (5.8, (156, 129, 151), .74), (7.2, (255, 222, 184), .06),
             (8.4, (255, 255, 255), 0.), (15.8, (255, 255, 255), 0.),
             (17.5, (255, 210, 155), .14), (18.4, (234, 153, 130), .57),
             (19.6, (99, 98, 141), .92), (20.6, (83, 105, 143), 1.),
             (24, (83, 105, 143), 1.))

    def __init__(self):
        self.hour = 10.0
        self.mode = 'auto'
        self._sample()

    def select(self, mode):
        self.mode = mode
        if mode != 'auto':
            self.hour = self.PRESETS[mode]
        self._sample()

    def advance(self, dt):
        if self.mode == 'auto':
            self.hour = (self.hour+dt*24/self.PERIOD) % 24
            self._sample()

    def _sample(self):
        for i, (h, col, light) in enumerate(self.STOPS):
            if h > self.hour:
                prev, base, low = self.STOPS[i-1]
                t = (self.hour-prev)/(h-prev)
                t = t*t*(3-2*t)
                self.tint = tuple(round(a+(b-a)*t) for a,b in zip(base,col))
                self.intensity = low+(light-low)*t
                break
        self.atmo = {'lights_intensity': self.intensity, 'ocean_mid': (65,163,174),
                     'ocean_shallow': (106,194,189), 'ocean_foam': (226,246,229)}

    @property
    def label(self):
        return f'{int(self.hour):02d}:{int(self.hour*60)%60:02d}'
