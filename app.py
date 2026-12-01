from flask import Flask, render_template, jsonify, request
from mesa import Agent, Model
from heapq import heappush, heappop
from math import sqrt
from threading import RLock
import random

app = Flask(__name__)
LOCK = RLock()
W, H = 30, 22
COST = {0: 1.0, 1: 1.5, 2: 2.8, 3: 3.2, 4: 7.5, 5: float('inf')}


def terrain(seed=17):
    rng = random.Random(seed)
    grid = [[0 for _ in range(W)] for _ in range(H)]
    for y in range(H):
        for x in range(W):
            v = rng.random()
            if y < 5 and v < .28: grid[y][x] = 3
            elif v < .12: grid[y][x] = 1
            elif v < .19: grid[y][x] = 2
    # Main access corridors and cross-links.
    for x in range(2, 28):
        grid[17][x] = 0
        if 6 <= x <= 24: grid[10][x] = 0
    for y in range(8, 19):
        grid[y][7] = 0
        grid[y][22] = 0
    for cx, cy, rad in [(13, 7, 2), (20, 13, 2), (5, 12, 1), (25, 5, 1)]:
        for y in range(max(0, cy-rad), min(H, cy+rad+1)):
            for x in range(max(0, cx-rad), min(W, cx+rad+1)):
                if (x-cx)**2 + (y-cy)**2 <= rad*rad:
                    grid[y][x] = 4 if rng.random() < .36 else 2
    for x, y in [(14,8),(14,9),(15,8),(16,8),(19,12),(19,13),(4,11),(24,5)]:
        grid[y][x] = 5
    return grid


def astar(grid, start, goal):
    def heuristic(x, y):
        dx, dy = abs(goal[0]-x), abs(goal[1]-y)
        return max(dx, dy) + (sqrt(2)-1)*min(dx, dy)
    queue = [(heuristic(*start), 0.0, start)]
    came, costs, explored = {}, {start: 0.0}, []
    while queue:
        _, cost, point = heappop(queue)
        if cost != costs.get(point):
            continue
        explored.append(point)
        if point == goal:
            path = [point]
            while point in came:
                point = came[point]
                path.append(point)
            return {'path': path[::-1], 'explored': explored, 'cost': round(cost, 2)}
        x, y = point
        for dx, dy in [(-1,0),(1,0),(0,-1),(0,1),(-1,-1),(1,-1),(-1,1),(1,1)]:
            nx, ny = x+dx, y+dy
            if not (0 <= nx < W and 0 <= ny < H) or grid[ny][nx] == 5:
                continue
            if dx and dy and (grid[y][nx] == 5 or grid[ny][x] == 5):
                continue
            new_cost = cost + (sqrt(2) if dx and dy else 1) * COST[grid[ny][nx]]
            if new_cost < costs.get((nx,ny), float('inf')):
                costs[(nx,ny)] = new_cost
                came[(nx,ny)] = point
                heappush(queue, (new_cost + heuristic(nx,ny), new_cost, (nx,ny)))
    return {'path': [], 'explored': explored, 'cost': None}


class Squad(Agent):
    def __init__(self, model, name, start, colour):
        super().__init__(model)
        self.name, self.pos, self.colour = name, start, colour
        self.base_pos = start  # Each squad returns to its own perimeter entry point.
        self.status, self.zone, self.path = 'Standby', None, []
        self.i, self.explored, self.rescued, self.search = 0, [], 0, 0
        self.extraction_wait = 0

    def set_route(self, route, status):
        self.path = route['path']
        self.i = 0
        self.explored = route['explored']
        self.status = status
        if status == 'En route':
            self.extraction_wait = 0

    def step(self):
        if self.status in ('En route', 'Returning'):
            if self.i < len(self.path) - 1:
                self.i += 1
                self.pos = tuple(self.path[self.i])
            elif self.status == 'En route':
                self.status = 'Searching'
                self.search = 0
                z = self.model.zone_by_id[self.zone]
                z['status'] = 'Team searching'
                self.model.log('ARRIVAL', f'{self.name} reached {z["name"]}; survivor assessment started.')
            else:
                self.status, self.zone, self.path, self.i = 'Standby', None, [], 0
                self.extraction_wait = 0
                self.model.log('AVAILABLE', f'{self.name} returned to base and is ready for another assignment.')
        elif self.status == 'Searching':
            self.search += 1
            if self.search >= 5 and self.zone:
                z = self.model.zone_by_id[self.zone]
                remaining = max(0, z['survivors'] - z['found'])
                z['found'] += remaining
                self.rescued += remaining
                z['status'] = 'Awaiting extraction'
                self.status = 'Awaiting extraction'
                self.extraction_wait = 0
                self.model.log('SURVIVORS', f'{self.name} located {remaining} survivor(s) at {z["name"]}; medical extraction requested.')
        elif self.status == 'Awaiting extraction':
            # Keep the simulation moving even if an ambulance is delayed or unavailable.
            # After a short simulated hand-off window, the squad independently follows
            # an A* route back to its own staging point and becomes available on arrival.
            self.extraction_wait += 1
            if self.extraction_wait >= 8:
                route = astar(self.model.grid, self.pos, self.base_pos)
                if route['path']:
                    self.set_route(route, 'Returning')
                    self.model.log('RETURN', f'{self.name} completed the field hand-off and is returning to base via A*.')
                else:
                    self.model.log('WARNING', f'{self.name} is waiting: no safe A* return route to base is currently available.')


class Ambulance(Agent):
    def __init__(self, model, name, start):
        super().__init__(model)
        self.name, self.pos = name, start
        self.status, self.path, self.i, self.target_zone = 'At base', [], 0, None

    def step(self):
        if self.status in ('Responding', 'Transporting'):
            if self.i < len(self.path) - 1:
                self.i += 1
                self.pos = tuple(self.path[self.i])
            elif self.status == 'Responding':
                z = self.model.zone_by_id.get(self.target_zone)
                if not z:
                    self.status, self.path, self.target_zone = 'At base', [], None
                    return
                self.status = 'Transporting'
                route = astar(self.model.grid, self.pos, self.model.base)
                self.path, self.i = route['path'], 0
                self.model.log('PICKUP', f'{self.name} reached {z["name"]}; survivor transfer to medical base started.')
            else:
                z = self.model.zone_by_id.get(self.target_zone)
                if z:
                    z['rescued'] = z['found']
                    z['status'] = 'Extracted'
                    self.model.log('EXTRACTION', f'{self.name} completed survivor transfer from {z["name"]}.')
                    for team in self.model.teams:
                        if team.zone == z['id'] and team.status == 'Awaiting extraction':
                            route = astar(self.model.grid, team.pos, self.model.base)
                            if route['path']:
                                team.set_route(route, 'Returning')
                self.status, self.path, self.i, self.target_zone = 'At base', [], 0, None


class RescueModel(Model):
    def __init__(self):
        super().__init__(seed=17)
        self.grid, self.tick, self.base, self.event_id = terrain(), 0, (3,17), 0
        self.zones = [
          {'id':'Z-01','name':'North Ridge','pos':(8,5),'survivors':3,'found':0,'rescued':0,'urgency':'HIGH','status':'Awaiting team','building':'Ridge residences'},
          {'id':'Z-02','name':'Collapsed Block','pos':(16,6),'survivors':4,'found':0,'rescued':0,'urgency':'CRITICAL','status':'Awaiting team','building':'Cedar apartment block'},
          {'id':'Z-03','name':'East Slope','pos':(25,9),'survivors':2,'found':0,'rescued':0,'urgency':'HIGH','status':'Awaiting team','building':'Slope-side homes'},
          {'id':'Z-04','name':'Market Street','pos':(11,13),'survivors':5,'found':0,'rescued':0,'urgency':'CRITICAL','status':'Awaiting team','building':'Market complex'},
          {'id':'Z-05','name':'Riverside Homes','pos':(23,16),'survivors':2,'found':0,'rescued':0,'urgency':'MEDIUM','status':'Awaiting team','building':'Riverside apartments'},
          {'id':'Z-06','name':'South Access','pos':(17,18),'survivors':1,'found':0,'rescued':0,'urgency':'MEDIUM','status':'Awaiting team','building':'South access point'}]
        self.zone_by_id = {z['id']: z for z in self.zones}
        self.teams, self.ambulances = [], []
        self.events = [{'id':0,'time':'00:00','type':'SYSTEM','message':'Command network online. Terrain scan complete.'}]
        starts = [('ALPHA',(3,17),'#49dfff'),('BRAVO',(2,3),'#8b9dff'),('CHARLIE',(27,3),'#c18cff'),('DELTA',(27,18),'#5be0b0'),('ECHO',(4,18),'#ffc66d'),('FOXTROT',(2,17),'#ff829b')]
        for sx, sy in [(3,17),(2,3),(27,3),(27,18),(4,18),(2,17)]:
            self.grid[sy][sx] = 0
        for name, pos, colour in starts:
            agent = Squad(self, name, pos, colour)
            self.agents.add(agent)
            self.teams.append(agent)
        for name, pos in [('MED-01',(2,18)),('MED-02',(7,18)),('MED-03',(8,17))]:
            agent = Ambulance(self, name, pos)
            self.agents.add(agent)
            self.ambulances.append(agent)
        self.hazards = []

    def clock(self):
        return f'{self.tick//60:02d}:{self.tick%60:02d}'

    def log(self, kind, message):
        self.event_id += 1
        self.events.insert(0, {'id':self.event_id,'time':self.clock(),'type':kind,'message':message})
        self.events = self.events[:200]

    def priority_components(self, zone):
        # Transparent triage policy for this educational simulation.
        if zone['status'] == 'Extracted':
            return {'urgency':0,'survivors':0,'hazard':0,'waiting':0,'opportunity':0}
        urgency = {'CRITICAL':100,'HIGH':70,'MEDIUM':40,'LOW':15}[zone['urgency']]
        survivors = min(100, zone['survivors'] * 20)
        hazard = 90 if zone.get('hazard') else (45 if zone['urgency']=='CRITICAL' else 15)
        waiting = min(100, self.tick * 1.2)
        # Opportunity is a modest tie-breaker, never enough to erase critical urgency.
        opportunity = 70 if zone['status'] in ('Awaiting team','Hazard active') else 25
        return {'urgency':urgency,'survivors':survivors,'hazard':hazard,'waiting':waiting,'opportunity':opportunity}

    def priority_score(self, zone):
        c = self.priority_components(zone)
        return round(.35*c['urgency'] + .25*c['survivors'] + .20*c['hazard'] + .10*c['waiting'] + .10*c['opportunity'], 1)

    def priority(self, zone):
        if zone['status'] == 'Extracted': return 'LOW'
        score = self.priority_score(zone)
        # Preserve the declared clinical urgency as a minimum priority floor.
        if zone['urgency'] == 'CRITICAL': return 'CRITICAL'
        if zone['urgency'] == 'HIGH': return 'HIGH' if score >= 45 else 'MEDIUM'
        return 'HIGH' if score >= 65 else 'MEDIUM' if score >= 35 else 'LOW'

    def pair_utility(self, team, zone):
        route = astar(self.grid, team.pos, zone['pos'])
        if not route['path'] or route['cost'] is None: return None
        # Keep clinical urgency dominant; route effort influences which squad is chosen.
        priority = self.priority_score(zone)
        travel = min(100, route['cost'] * 2.2)
        capability = 100 if team.status == 'Standby' else 0
        utility = priority * .82 + (100-travel) * .18 + capability * .02
        return utility, route

    def dispatch(self, team, zone):
        if team.status != 'Standby' or zone['status'] not in ('Awaiting team','Hazard active'):
            return False, 'That squad or rescue zone is already assigned.'
        if any(t.zone == zone['id'] and t.status != 'Standby' for t in self.teams):
            return False, 'A squad is already assigned to this zone.'
        route = astar(self.grid, team.pos, zone['pos'])
        if not route['path']:
            return False, 'No safe A* route is currently available to this zone.'
        team.zone = zone['id']
        team.search = 0
        team.set_route(route, 'En route')
        zone['status'] = 'Team assigned'
        zone['assigned_team'] = team.name
        self.log('DISPATCH', f'{team.name} dispatched to {zone["name"]} via A* ({len(route["path"])} waypoints).')
        return True, f'{team.name} dispatched to {zone["name"]}.'

    def auto_dispatch(self):
        available = [t for t in self.teams if t.status == 'Standby']
        candidates = [z for z in self.zones if z['status'] in ('Awaiting team','Hazard active')]
        if not available or not candidates: return []
        # Exact small-instance assignment (at most six squads/zones): dynamic
        # programming maximises total utility while enforcing one squad per zone.
        # A criticality multiplier is a safeguard against easy-but-low-value jobs.
        options = {}
        for ti, team in enumerate(available):
            options[ti] = []
            for zi, zone in enumerate(candidates):
                result = self.pair_utility(team, zone)
                if result:
                    utility, route = result
                    critical_boost = 1.22 if self.priority(zone) == 'CRITICAL' else 1.0
                    options[ti].append((zi, utility * critical_boost, route))
        from functools import lru_cache
        @lru_cache(None)
        def solve(ti, used_mask):
            if ti >= len(available): return (0.0, ())
            best_score, best_plan = solve(ti + 1, used_mask)  # a squad may remain in reserve
            for zi, utility, route in options[ti]:
                bit = 1 << zi
                if used_mask & bit: continue
                tail_score, tail_plan = solve(ti + 1, used_mask | bit)
                total = utility + tail_score
                if total > best_score:
                    best_score, best_plan = total, ((ti, zi, route),) + tail_plan
            return best_score, best_plan
        _, plan = solve(0, 0)
        assigned = []
        for ti, zi, route in plan:
            team, zone = available[ti], candidates[zi]
            team.zone = zone['id']; team.search = 0
            team.set_route(route, 'En route')
            zone['status'] = 'Team assigned'; zone['assigned_team'] = team.name
            score = self.priority_score(zone)
            self.log('DISPATCH', f'{team.name} assigned to {zone["name"]}: priority {score:.1f}; A* route cost {route["cost"]:.1f}.')
            assigned.append(f'{team.name} → {zone["id"]}')
        return assigned

    def step(self):
        self.tick += 1
        self.agents.do('step')
        # Dispatch available medical units to waiting teams, each to a distinct pickup.
        for team in self.teams:
            if team.status != 'Awaiting extraction' or not team.zone:
                continue
            z = self.zone_by_id[team.zone]
            if any(a.target_zone == z['id'] for a in self.ambulances):
                continue
            ambulance = next((a for a in self.ambulances if a.status == 'At base'), None)
            if not ambulance:
                continue
            route = astar(self.grid, ambulance.pos, team.pos)
            if route['path']:
                ambulance.path, ambulance.i = route['path'], 0
                ambulance.status, ambulance.target_zone = 'Responding', z['id']
                z['status'] = 'Extraction in progress'
                self.log('MEDICAL', f'{ambulance.name} dispatched to {team.name} at {z["name"]}.')
        # Newly returned squads remain AVAILABLE until the operator dispatches them.
        for z in self.zones:
            z['priority'] = self.priority(z)
            z['priority_score'] = self.priority_score(z)

    def trigger_event(self, event_type, zone_id, severity='major'):
        zone = self.zone_by_id.get(zone_id)
        if not zone:
            return False, 'Unknown rescue zone.'
        if zone['status'] == 'Extracted':
            return False, 'This zone has already been cleared. Reset the simulation to replay it.'
        x, y = zone['pos']
        radius = 2 if severity == 'major' else 1
        blocked = []
        for dy in range(-radius, radius+1):
            for dx in range(-radius, radius+1):
                nx, ny = x+dx, y+dy
                if 0 <= nx < W and 0 <= ny < H and (nx,ny) != (x,y) and dx*dx+dy*dy <= radius*radius:
                    # Preserve at least one approach tile; A* will route around the rest.
                    if self.grid[ny][nx] != 5 and (abs(dx)+abs(dy) > 1):
                        self.grid[ny][nx] = 5
                        blocked.append([nx,ny])
        self.hazards.append({'type':event_type,'zone_id':zone_id,'cells':blocked,'severity':severity})
        zone['urgency'] = 'CRITICAL' if event_type == 'BUILDING_COLLAPSE' else 'HIGH'
        zone['hazard'] = event_type
        assigned = next((t for t in self.teams if t.zone == zone_id and t.status not in ('Standby','Returning')), None)
        if assigned and assigned.status == 'En route':
            reroute = astar(self.grid, assigned.pos, zone['pos'])
            if reroute['path']:
                assigned.set_route(reroute, 'En route')
                self.log('REROUTE', f'{assigned.name} received a new A* route around the {event_type.lower().replace("_", " ")} debris.')
            else:
                assigned.status, assigned.zone, assigned.path, assigned.i = 'Standby', None, [], 0
                zone['status'] = 'Hazard active'
                zone.pop('assigned_team', None)
                self.log('WARNING', f'{assigned.name} could not reach {zone["name"]}; squad released so another team can attempt access.')
        elif not assigned:
            zone['status'] = 'Hazard active'
        message = {
            'BUILDING_COLLAPSE': f'Structural collapse at {zone["name"]}. Debris field added; access routes recalculating.',
            'LANDSLIDE': f'Landslide at {zone["name"]}. Slope and road access compromised; A* routes recalculated.',
            'ROCKFALL': f'Rockfall near {zone["name"]}. New obstructions added to the terrain.'
        }.get(event_type, f'Hazard reported at {zone["name"]}.')
        self.log(event_type, message)
        return True, message


model = RescueModel()


def state_data():
    for z in model.zones:
        z['priority'] = model.priority(z)
        z['priority_score'] = model.priority_score(z)
    return {
      'grid':model.grid, 'base':model.base, 'tick':model.tick, 'clock':model.clock(), 'zones':[{**z,'priority_components':model.priority_components(z)} for z in model.zones], 'priority_zones':[{**z,'priority_components':model.priority_components(z)} for z in model.zones if z['status'] in ('Awaiting team','Hazard active') and z['rescued'] < z['survivors']],
      'teams':[{'id':t.unique_id,'name':t.name,'position':t.pos,'entry_point':t.base_pos,'zone':t.zone,'colour':t.colour,'status':t.status,'available':t.status == 'Standby','path':t.path,'path_index':t.i,'explored':t.explored,'rescued':t.rescued} for t in model.teams],
      'ambulances':[{'id':a.unique_id,'name':a.name,'position':a.pos,'status':a.status,'path':a.path,'path_index':a.i,'target_zone':a.target_zone} for a in model.ambulances],
      'rescued':sum(z['rescued'] for z in model.zones), 'found':sum(z['found'] for z in model.zones), 'total_survivors':sum(z['survivors'] for z in model.zones),
      'active_teams':sum(t.status not in ('Standby',) for t in model.teams),
      'critical_zones':sum(z['priority']=='CRITICAL' for z in model.zones), 'events':model.events, 'hazards':model.hazards
    }


@app.get('/')
def index(): return render_template('landing.html')
@app.get('/command-centre')
def command_centre(): return render_template('command_center.html')
@app.get('/dashboard')
def dashboard(): return render_template('section.html', page='dashboard')
@app.get('/mission-setup')
def mission_setup(): return render_template('section.html', page='mission-setup')
@app.get('/mission-map')
def mission_map(): return render_template('command_center.html')
@app.get('/zones')
def zones_page(): return render_template('section.html', page='zones')
@app.get('/squads')
def squads_page(): return render_template('section.html', page='squads')
@app.get('/pathfinding')
def pathfinding_page(): return render_template('section.html', page='pathfinding')
@app.get('/mission-report')
def mission_report(): return render_template('section.html', page='mission-report')
@app.get('/api/state')
def api_state():
    with LOCK: return jsonify(state_data())

@app.post('/api/dispatch')
def api_dispatch():
    with LOCK:
        payload = request.get_json(silent=True) or {}
        team_id, zone_id = payload.get('team_id'), payload.get('zone_id')
        if team_id and zone_id:
            team = next((t for t in model.teams if str(t.unique_id)==str(team_id) or t.name==team_id), None)
            zone = model.zone_by_id.get(zone_id)
            ok, message = model.dispatch(team, zone) if team and zone else (False, 'Invalid squad or rescue zone.')
            if not model.teams or not any(z['status'] in ('Awaiting team','Hazard active') for z in model.zones):
                if not ok:
                    message = 'All rescue zones are complete. No pending dispatches remain.'
            # A manual dispatch assigns ONLY the selected squad to the selected zone.
            # Other available squads remain selectable for separate concurrent dispatches.
            return jsonify({'assigned':1 if ok else 0,'message':message,'state':state_data()}), (200 if ok else 409)
        return jsonify({'assigned':0,'message':'Choose an available squad and an unassigned zone, then press DISPATCH.','state':state_data()}), 400

@app.post('/api/tick')
def api_tick():
    with LOCK:
        model.step()
        return jsonify(state_data())

@app.post('/api/reset')
def api_reset():
    global model
    with LOCK:
        model = RescueModel()
        return jsonify(state_data())

@app.post('/api/event')
def api_event():
    with LOCK:
        payload = request.get_json(silent=True) or {}
        ok, message = model.trigger_event(payload.get('type','BUILDING_COLLAPSE'), payload.get('zone_id','Z-02'), payload.get('severity','major'))
        return jsonify({'ok':ok,'message':message,'state':state_data()}), (200 if ok else 400)

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=False, threaded=True)
