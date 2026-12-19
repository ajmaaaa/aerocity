"""Lane queues, signal phases and junction reservations. Distances are on the ground."""
import math
import random
from dataclasses import dataclass

from src.core.lanes import CRUISE, Lane, Track, lane_graph, turn


def signal(node, axis, seconds):
    if node.signal is None:
        return 'green'
    # One axis gets a protected green followed by amber and an all-red interval.
    phase = (seconds + node.signal + (6 if axis[0]*axis[1] < 0 else 0)) % 12
    return 'green' if phase < 4.6 else 'amber' if phase < 5.4 else 'red'


@dataclass(eq=False, slots=True)
class Vehicle:
    lane: Lane
    s: float
    model: str
    color: tuple
    cruise: float
    speed: float = 0.0
    bend: Track | None = None
    target: Lane | None = None
    plan: list | None = None
    step: int = 0
    held: object = None
    waiting: bool = False

    @property
    def length(self):
        return 76 if self.model=='bus' else 52 if self.model=='van' else 44

    @property
    def track(self):
        return self.bend if self.bend is not None else self.lane

    @property
    def pose(self):
        return self.track.sample(self.s)

    @property
    def progress(self):
        assert self.plan is not None
        leg = self.plan[self.step]
        return min(leg['end'], leg['start']+(self.s-leg['s0'])/CRUISE)

    def gap(self, other):
        return (self.length+other.length)*.5 + 13


PAINT = ((235, 229, 206), (209, 78, 56), (50, 91, 102), (75, 154, 144),
         (206, 216, 221), (239, 236, 222), (245, 170, 45), (77, 88, 108))


class Traffic:
    def __init__(self, city):
        self.rng = r = random.Random(city['seed'] ^ 2731)
        self.time = 0.0
        self.lanes = lane_graph(city['nodes'], city['edge_curves'])
        self.exits = {n: [self.lanes[n, v] for _, v in n.connections()] for n in city['nodes']}
        self.queues = {lane: [] for lane in self.lanes.values()}
        self.reservations = {}
        self.vehicles = []
        self.player = None
        pool = [lane for lane in self.lanes.values() if lane.length > 220]
        for i, lane in enumerate(r.sample(pool, min(len(pool), 38))):
            model = 'bus' if i % 13 == 0 else 'van' if i % 7 == 0 else 'taxi' if i % 5 == 0 else 'car'
            paint = (255, 187, 48) if model == 'taxi' else r.choice(PAINT)
            speed = r.uniform(104, 158) if model == 'bus' else r.uniform(126, 193)
            car = Vehicle(lane, r.uniform(70, lane.length-55), model, paint, speed, speed)
            self.vehicles.append(car)
            self.queues[lane].append(car)

    def _next(self, car):
        if car.plan:
            leg = car.plan[car.step+1]
            return leg['lane'] if leg['track'] is leg['lane'] else car.plan[car.step+2]['lane']
        choices = self.exits[car.lane.dst]
        if len(choices) == 1:
            return choices[0]
        return self.rng.choice([l for l in choices if l.dst is not car.lane.src])

    def _clear(self, car, lane, at=0):
        return all(abs(o.s-at) >= car.gap(o) for o in self.queues[lane])

    def _release(self, car):
        if car.held is not None:
            del self.reservations[car.held]
            car.held = None

    def remove_player(self):
        if self.player is not None:
            car = self.player
            self._release(car)
            if car.bend is None:
                self.queues[car.lane].remove(car)
            self.vehicles.remove(car)
            self.player = None

    def enter_route(self, plan, progress):
        """Starting or seeking a route must not insert a car on top of another."""
        idx = next((i for i, leg in enumerate(plan) if leg['end'] > progress), len(plan)-1)
        leg = plan[idx]
        lane = leg['lane']
        at = min(leg['s1'], leg['s0'] + max(0, (progress-leg['start'])*CRUISE))
        car = Vehicle(lane, at, 'route', (240, 91, 46), CRUISE, plan=plan, step=idx)
        if leg['track'] is lane:
            if not self._clear(car, lane, at):
                return False
            if at < car.length and lane.src in self.reservations:
                return False
            self.queues[lane].append(car)
        else:
            car.target = plan[idx+1]['lane']
            if lane.dst in self.reservations or not self._clear(car, car.target):
                return False
            car.bend = leg['track']
            self.reservations[lane.dst] = car
            car.held = lane.dst
        self.player = car
        self.vehicles.append(car)
        return True

    def _can_cross(self, car):
        lane, target = car.lane, car.target
        node = lane.dst
        return (node not in self.reservations and self._clear(car, target) and
                signal(node, lane.axes[-1], self.time) == 'green')

    def _enter_lane(self, car):
        car.lane = car.target
        car.bend = car.target = None
        car.s = 0.0
        if car.plan:
            car.step += 1
        self.queues[car.lane].append(car)

    def _cross(self, car):
        lane = car.lane
        self.queues[lane].remove(car)
        self.reservations[lane.dst] = car
        car.held = lane.dst
        if car.plan:
            leg = car.plan[car.step+1]
            if leg['track'] is leg['lane']:
                self._enter_lane(car)
                return
            car.step += 1
            car.bend = leg['track']
        else:
            car.bend = turn(lane, car.target)
        car.s = 0.0
        if not car.bend.length:
            self._enter_lane(car)

    def _advance(self, car, dt):
        final = car.plan and car.step == len(car.plan)-1
        end = car.plan[car.step]['s1'] if final else car.track.length
        remaining = end-car.s
        # Keep a junction reserved until the rear bumper clears the exit.
        if car.bend is None and car.held is not None and car.s >= min(car.length*.65, end*.45):
            self._release(car)
        limit = math.inf
        target_speed = car.cruise
        if car.bend is None:
            if final:
                limit = remaining
            elif remaining < 155:
                if car.target is None:
                    car.target = self._next(car)
                if not self._can_cross(car):
                    limit = remaining
                elif car.lane.dst.is_roundabout or len(car.lane.dst.edges) >= 3:
                    target_speed = min(target_speed, 93+remaining*.57)
            for ahead in self.queues[car.lane]:
                if ahead.s > car.s:
                    limit = min(limit, ahead.s-car.s-car.gap(ahead))
        else:
            target_speed = min(target_speed, 102)
        # Braking distance v² / 2a; the final clamp is also safe for a long frame.
        target_speed = min(target_speed, math.sqrt(340*max(0, limit)))
        car.speed += min(90*dt, max(-210*dt, target_speed-car.speed))
        car.s += max(0, min(remaining, limit, car.speed*dt))
        car.waiting = limit < .05 and not final
        if limit < .05:
            car.speed = 0.0
        if end-car.s > .0001 or final:
            return
        if car.bend is not None:
            self._enter_lane(car)
        elif self._can_cross(car):
            self._release(car)
            self._cross(car)

    def update(self, dt, drive=False):
        while dt > 1e-8:
            step = min(dt, 1/30)
            self.time += step
            for car in self.vehicles:
                if car is not self.player or drive:
                    self._advance(car, step)
            dt -= step
