from collections import defaultdict, Counter, deque
import map_generate
import models
import random

def create_game_graph(map_hexagons):
    graph_vertices = defaultdict(list)
    
    cube_directions = [
        (1, 0, -1), (0, 1, -1), (-1, 1, 0),
        (-1, 0, 1), (0, -1, 1), (1, -1, 0)
    ]
    
    for h in map_hexagons:
        q, r, s = h.coords
        
        for i in range(6):
            vertex_key = frozenset(
                sorted([
                    h.coords,
                    (q + cube_directions[i][0], r + cube_directions[i][1], s + cube_directions[i][2]),
                    (q + cube_directions[(i + 1) % 6][0], r + cube_directions[(i + 1) % 6][1], s + cube_directions[(i + 1) % 6][2])
                ])
            )
            
            graph_vertices[vertex_key].append(h)
    
    game_graph = {}
    for vertex_key, hexagons in graph_vertices.items():
        unique_hexagons = list(set(hexagons))
        if vertex_key in game_graph:
            print(f"Warning: Key {vertex_key} is allready in graph. Potential duplicate key found.")
        game_graph[vertex_key] = models.Vertex(neighbors_hexagons=unique_hexagons)
        
    return game_graph

def roll_dice():
    return random.randint(1, 6) + random.randint(1, 6)

def find_optimal_spot(game_graph, num_rolls=50):
    best_spot_key = None
    max_resources = -1

    for key, vertex in game_graph.items():
        if len(vertex.neighbors_hexagons) == 0:
            continue
            
        print(f"Coordinates of vertices: {map_generate.get_vertex_coords_for_key(key)}, Number of neighbour hexes: {len(vertex.neighbors_hexagons)}")
        for h in vertex.neighbors_hexagons:
            print(f"  - Resource: {h.resource}, Number: {h.number}")
        print("-" * 20)
        
        if len(vertex.neighbors_hexagons) != 3:
            continue
        
        has_desert = any(h.resource == 'Desert' for h in vertex.neighbors_hexagons)
        if has_desert:
            continue
            
        total_resources = 0
        
        for _ in range(num_rolls):
            roll_result = roll_dice()
            
            for hex_neighbor in vertex.neighbors_hexagons:
                if hex_neighbor.number == roll_result:
                    total_resources += 1
        
        if total_resources > max_resources:
            max_resources = total_resources
            best_spot_key = key
    
    return best_spot_key, max_resources

def simulate_game_yield(game_graph, num_rolls):
    """
    Simulira bacanja za cijelu ploču odjednom i vraća rezultate
    za svaki vrh.
    """
    # Rječnik za spremanje ukupnog broja resursa za svaki vrh
    vertex_yield = defaultdict(int)
    # Rječnik za spremanje broja resursa po heksagonu za svaki vrh
    per_hex_yield = defaultdict(lambda: defaultdict(int))
    
    # Prvo generiraj sve rezultate bacanja odjednom
    dice_rolls = [roll_dice() for _ in range(num_rolls)]

    # Prođi kroz svaki vrh i provjeri koliko je resursa dobio
    for key, vertex in game_graph.items():
        if len(vertex.neighbors_hexagons) != 3 or any(h.resource == 'Desert' for h in vertex.neighbors_hexagons):
            continue

        for roll_result in dice_rolls:
            for hex_neighbor in vertex.neighbors_hexagons:
                if hex_neighbor.number == roll_result:
                    vertex_yield[key] += 1
                    per_hex_yield[key][hex_neighbor] += 1
    
    return vertex_yield, per_hex_yield

def _simulate_vertex_yield(vertex, num_rolls):
    """Vrati (total, per_hex_counts) za dani vertex kroz num_rolls bacanja."""
    per_hex_counts = {h: 0 for h in vertex.neighbors_hexagons}
    total = 0
    for _ in range(num_rolls):
        roll_result = roll_dice()
        for h in vertex.neighbors_hexagons:
            if h.resource != 'pustinja' and h.number == roll_result:
                per_hex_counts[h] += 1
                total += 1
    return total, per_hex_counts


def find_best_spots(game_graph, num_rolls=50):
    """
    Pronalazi i vraća sve najbolje pozicije na temelju jedne simulacije.
    """
    # Pozovi novu funkciju za simulaciju
    vertex_yield, per_hex_yield = simulate_game_yield(game_graph, num_rolls)

    if not vertex_yield:
        return []

    # Pronađi maksimalni prinos
    max_total = max(vertex_yield.values())

    # Pronađi sve vrhove s maksimalnim prinosom
    best_spots = []
    for key, total in vertex_yield.items():
        if total == max_total:
            best_spots.append((key, total, per_hex_yield[key]))

    return best_spots

def simulate_and_rank_all_vertices(game_graph, num_rolls):
    """
    Simulira prinos za svaki vrh zasebno i vraća rangiranu listu.
    """
    all_yields = []
    
    for key, vertex in game_graph.items():
        # Preskačemo nevažeće vrhove
        if len(vertex.neighbors_hexagons) != 3 or any(h.resource == 'Desert' for h in vertex.neighbors_hexagons):
            continue

        # Simuliraj prinos za ovaj specifični vrh
        total_yield, per_hex_counts = _simulate_vertex_yield(vertex, num_rolls)
        
        all_yields.append({
            'key': key,
            'total_yield': total_yield,
            'per_hex_counts': per_hex_counts
        })

    # Sortiraj rezultate silazno
    sorted_yields = sorted(all_yields, key=lambda x: x['total_yield'], reverse=True)
    
    return sorted_yields

def find_coastal_vertices(game_graph):
    """
    Pronalazi i vraća listu ključeva vrhova koji su na obali,
    tj. susjedni su 1 ili 2 heksagona.
    """
    coastal_vertices = []
    for vertex_key, vertex_data in game_graph.items():
        num_neighbors = len(vertex_data.neighbors_hexagons)
        if num_neighbors == 1 or num_neighbors == 2:
            coastal_vertices.append(vertex_key)
    return coastal_vertices

def simulate_trials(game_graph, trials=100, rolls_per_trial=50, rng_seed=None):
    """
    Generira 50 bacanja (2d6) po trialu, ista bacanja vrijede za SVE vrhove,
    to ponovi 100x (po defaultu), zbraja resurse po vrhu.
    Vraća:
      {
        "top5": [(vertex_key, total_resources_all_trials), ...],
        "dice_hist": {sum: count},      # koliko je puta pao svaka suma 2..12
        "vertex_totals": {vertex_key: total_resources_all_trials}
      }
    Napomena: broj 7 'ne radi ništa' jer nijedan heks nema number=7.
    """
    if rng_seed is not None:
        random.seed(rng_seed)

    # Uzmemo samo valjane vrhove: točno 3 susjedna heksa i bez pustinje
    valid_vertices = [
        (key, v) for key, v in game_graph.items()
        if len(v.neighbors_hexagons) == 3 and all(h.resource != 'Desert' for h in v.neighbors_hexagons)
    ]

    vertex_totals = {key: 0 for key, _ in valid_vertices}
    dice_hist = Counter()

    for _ in range(trials):
        # 50 bacanja koja vrijede za sve vrhove u ovom trialu
        seq = [roll_dice() for __ in range(rolls_per_trial)]
        dice_hist.update(seq)
        seq_count = Counter(seq)

        # Za svaki vrh: zbroj koliko puta su pali njegovi brojevi
        for key, vertex in valid_vertices:
            subtotal = 0
            for h in vertex.neighbors_hexagons:
                num = getattr(h, 'number', None)
                if num is not None:
                    subtotal += seq_count.get(num, 0)
            vertex_totals[key] += subtotal

    # Top-5 po totalu
    top5 = sorted(vertex_totals.items(), key=lambda kv: kv[1], reverse=True)[:5]

    return {
        "top5": top5,
        "dice_hist": dict(sorted(dice_hist.items())),
        "vertex_totals": vertex_totals,
        "total_rolls": trials * rolls_per_trial,
    }
    
RES_LUMBER = 'Wood'
RES_BRICK  = 'Brick'
RES_WOOL   = 'Sheep'
RES_GRAIN  = 'Wheat'
RES_ORE    = 'Stone'

COST_DEV = {RES_GRAIN:1, RES_WOOL:1, RES_ORE:1}
DEV_KNIGHT = "knight"
DEV_YOP    = "year_of_plenty"
DEV_RB     = "road_building"
DEV_VP     = "victory_point"

COST_ROAD       = {RES_BRICK:1, RES_LUMBER:1}
COST_SETTLEMENT = {RES_BRICK:1, RES_LUMBER:1, RES_GRAIN:1, RES_WOOL:1}
COST_CITY       = {RES_GRAIN:2, RES_ORE:3}

DICE_PROB = {2:1,3:2,4:3,5:4,6:5,8:5,9:4,10:3,11:2,12:1}

def _vertex_expected_score(vertex):
    """Skor vrha po sumiranju 'pipova' (5 za 6/8, ...), ignorira pustinju."""
    score = 0
    for h in vertex.neighbors_hexagons:
        if getattr(h, 'resource', None) == 'Desert': 
            continue
        num = getattr(h, 'number', None)
        score += DICE_PROB.get(num, 0)
    return score

def _vertices_sorted_by_score(game_graph):
    items = []
    for key, v in game_graph.items():
        if len(v.neighbors_hexagons) != 3: 
            continue
        items.append((key, _vertex_expected_score(v)))
    return [k for k,_ in sorted(items, key=lambda kv: kv[1], reverse=True)]

def _vertices_adjacent(v1, v2):
    """Dva vrha su susjedna ako dijele točno 2 od 3 heks koordinate."""
    return len(set(v1) & set(v2)) == 2

def _legal_settlement_sites(game_graph, taken_vertices):
    out = []
    for key, v in game_graph.items():
        if len(v.neighbors_hexagons) != 3: 
            continue
        # bez pustinje kao hard-uvjet? (može i s pustinjom, ali ovdje nema produkcije)
        # udaljenost pravilo: zabranjeno do susjeda postojećih sela/gradova
        if any(_vertices_adjacent(key, t) for t in taken_vertices) or key in taken_vertices:
            continue
        out.append(key)
    return out

def _collect_production_for_roll(roll, settlements, cities, game_graph, hand, robbed_hexes=None):
    if robbed_hexes is None:
        robbed_hexes = set()
    # settlement = 1, city = 2
    for vkey in settlements:
        v = game_graph[vkey]
        for h in v.neighbors_hexagons:
            if getattr(h, 'resource', None) == 'Desert':
                continue
            if h in robbed_hexes:
                continue
            if getattr(h, 'number', None) == roll:
                hand[h.resource] += 1
    for vkey in cities:
        v = game_graph[vkey]
        for h in v.neighbors_hexagons:
            if getattr(h, 'resource', None) == 'Desert':
                continue
            if h in robbed_hexes:
                continue
            if getattr(h, 'number', None) == roll:
                hand[h.resource] += 2


def _discard_half(hand, stolen_counter: Counter = None):
    """
    Ako ruka ima >=8 karata, odbaci floor(n/2) - prvo s najzastupljenijih resursa.
    Ako je dan stolen_counter, upiši koliko je od svakog resursa odbačeno.
    Vraća ukupan broj odbačenih karata.
    """
    total = sum(int(v) for v in hand.values())
    if total < 8:
        return 0

    to_discard = total // 2
    discarded = 0

    # heuristika: skida najzastupljenije resurse prve
    for res, cnt in sorted(hand.items(), key=lambda kv: int(kv[1]), reverse=True):
        have = int(hand[res])
        if have <= 0 or to_discard <= 0:
            continue
        take = min(have, to_discard)

        hand[res] = have - take
        if stolen_counter is not None:
            stolen_counter[res] += take

        to_discard -= take
        discarded  += take
        if to_discard == 0:
            break

    return discarded

def _trade_to_afford(cost, hand, harbors_set):
    """
    Dovuci ruku do >= cost trgovinom:
      - 4:1 bank
      - 3:1 ako imaš '3:1' luku
      - 2:1 ako imaš resurs-specifičnu luku (npr. 'drvo')
    Svaka pojedinačna razmjena se prijavi preko _log_trade_event.
    """
    def ratio_for(res):
        rr = 4
        if '3:1' in harbors_set:
            rr = 3
        if res in harbors_set:
            rr = 2
        return rr

    # koliko fali od svake tražene karte
    need = {r: max(0, cost.get(r, 0) - hand.get(r, 0)) for r in cost.keys()}
    if sum(need.values()) == 0:
        return True

    while True:
        # izaberi resurs s najvećim deficitom
        r_need = max((r for r in need if need[r] > 0), key=lambda r: need[r], default=None)
        if r_need is None:
            break  # sve pokriveno

        # nađi najbolji donor (najpovoljniji omjer, i da ga ima dovoljno)
        candidate, best_rr = None, None
        for r_have, qty in hand.items():
            if r_have == r_need or qty <= 0:
                continue
            rr = ratio_for(r_have)
            if qty >= rr and (best_rr is None or rr < best_rr or (rr == best_rr and qty > hand.get(candidate, 0))):
                candidate, best_rr = r_have, rr

        if candidate is None:
            break  # nema više smislenih tradeova

        # obavi jednu razmjenu candidate -> r_need po best_rr
        hand[candidate] -= best_rr
        hand[r_need] = hand.get(r_need, 0) + 1
        need[r_need] -= 1

        # logiraj izvor
        if best_rr == 2:
            _log_trade_event('harbor_2to1', {candidate: best_rr}, {r_need: 1}, harbor_resource=candidate)
        elif best_rr == 3:
            _log_trade_event('harbor_3to1', {candidate: best_rr}, {r_need: 1}, harbor_resource=None)
        else:
            _log_trade_event('bank', {candidate: best_rr}, {r_need: 1}, harbor_resource=None)


    # provjeri pokrivenost
    return all(hand.get(r, 0) >= cost.get(r, 0) for r in cost.keys())



def _spend(cost, hand):
    for r, c in cost.items():
        hand[r] -= c

def _harbors_owned(harbors_list, settlements, cities):
    owned = set()
    # harbors_list element ima .type ('3:1' ili resurs) i .endpoints -> ((keyA,(x,y)), (keyB,(x,y)))
    for hb in harbors_list or []:
        typ = getattr(hb, 'type', None)
        if not typ: 
            continue
        (keyA,_), (keyB,_) = hb.endpoints
        if keyA in settlements or keyB in settlements or keyA in cities or keyB in cities:
            # mapiraj specifične luke na nazive resursa koje koristimo
            if typ == '3:1':
                owned.add('3:1')
            else:
                # očekujemo 'drvo','cigla','ovca','psenica','kamen'
                owned.add(typ)
    return owned

def _choose_start_vertices(game_graph):
    """Odaberi 2 najbolja vrha po skoru, koji nisu susjedi."""
    best = _vertices_sorted_by_score(game_graph)
    if not best: 
        return []
    first = best[0]
    second = None
    for k in best[1:]:
        if not _vertices_adjacent(first, k):
            second = k
            break
    return [first] + ([second] if second else [])


def simulate_bot_to_vp(
    catan_map,
    game_graph,
    harbors_list,
    target_vp=10,
    rng_seed=None,
    on_user_robber_choice=None,  # optional: callback(allowed_hexes, state)->hex
):
    # --- brojači statistike ---
    resource_gained = Counter()
    resource_spent  = Counter()
    dice_hist = Counter()
    trades_give = Counter()      
    trades_get  = Counter()
    resource_stolen = Counter()
    trade_counts = Counter()
    spent_breakdown = {
        "road": Counter(),
        "settlement": Counter(),
        "city": Counter(),
        "dev": Counter(),
    }

    if rng_seed is not None:
        random.seed(rng_seed)

    neighbors, _ = build_vertex_neighbors(game_graph)

    # --- lopov start: pustinja
    desert_hexes = [h for h in catan_map if getattr(h, 'resource', None) == 'Desert']
    robber_at = desert_hexes[0] if desert_hexes else None

    # --- start sela: 50×100 (drugi nije susjed prvome)
    start_vs = _choose_start_vertices_via_sim(game_graph, trials=100, rolls_per_trial=50)
    settlements = set([v for v in start_vs if v is not None])
    cities = set()
    dev_vp = 0
    knights_played = 0
    army_awarded = False
    army_vp = 0
    rb_played = 0
    yop_played = 0
    stalled_under7 = 0 
    vp = len(settlements)*1 + len(cities)*2 + dev_vp + army_vp

    # --- početne ceste: po 1 iz svakog start sela prema “najboljem budućem” cilju (+fallback)
    my_roads = set()

    def _best_future_target(taken_vertices):
        legal = _legal_settlement_sites_distance_rule(game_graph, taken_vertices)
        if not legal:
            return None
        return max(legal, key=lambda vk: _vertex_gain(vk, game_graph))

    def _add_initial_road_from(start_vk):
        target = _best_future_target(settlements | cities)
        if target is None:
            return False
        path = _shortest_path_vertex(neighbors, {start_vk}, target)
        if path and len(path) >= 2:
            e = _edge(path[0], path[1])
            my_roads.add(e)
            return True
        return False

    for sv in list(settlements):
        _add_initial_road_from(sv)

    if len(my_roads) < len(settlements):
        for sv in list(settlements):
            if len(my_roads) >= len(settlements):
                break
            for nb in neighbors[sv]:
                e = _edge(sv, nb)
                if e not in my_roads:
                    my_roads.add(e)
                    break

    start_settlements = set(settlements)
    start_roads = set(my_roads)
    
    # --- stanje ruke i brojanje izgradnje
    hand = defaultdict(int)
    built_counts = {"road": len(my_roads), "settlement": len(settlements), "city": 0}
    rolls = 0
    seven_count = 0
    
    # --- pomoćne: početni resursi po jednom početnom selu (1 po heksu, bez pustinje)
    def _grant_initial_from_settlement(vkey):
        v = game_graph[vkey]
        for h in v.neighbors_hexagons:
            if getattr(h, 'resource', None) != 'Desert':
                hand[h.resource] += 1
                resource_gained[h.resource] += 1  # da se vidi u statistici

    def _pick_initial_settlement(start_vs, mode="second"):
        """
        mode:
        - "second": standard Catan (drugo postavljeno selo)
        - "best": izaberi bolje od dva (pokriti drvo+cigla, raznolikost, pipovi)
        """
        if not start_vs:
            return None
        if mode == "second":
            return start_vs[-1]  # zadnje postavljeno
        if mode == "best":
            def score(vk):
                v = game_graph[vk]
                neigh = [h for h in v.neighbors_hexagons if getattr(h, 'resource', None) != 'Desert']
                res_list = [h.resource for h in neigh]
                unique = len(set(res_list))
                pips = sum(DICE_PROB.get(getattr(h, 'number', None), 0) for h in neigh)
                has_brick  = int('Brick' in res_list)
                has_lumber = int('Wood'  in res_list)
                # prvo voli drvo+cigla (brži start), pa raznolikost, pa pipove
                return (has_brick + has_lumber, unique, pips)
            return max(start_vs, key=score)
        return start_vs[0]

    # --- POČETNI RESURSI:
    chosen_init = _pick_initial_settlement(start_vs, mode="second")  # ili "best"
    if chosen_init is not None:
        _grant_initial_from_settlement(chosen_init)


    # --- dev deck / ruka
    rng = random
    dev_deck = _make_dev_deck(rng)
    dev_hand = Counter()

    MAX_SETT = 5
    MAX_CITY = 4

    # mali wrapper da logiramo potrošnju
    def _spend_and_log(cost, kind=None):
        _spend(cost, hand)
        for res, amt in cost.items():
            resource_spent[res] += amt
            if kind:
                spent_breakdown[kind][res] += amt

            
    def total_cards():
        return sum(int(v) for v in hand.values())  # NEW

    def _log_trade(give: dict, get: dict):         # NEW
        for r, a in (give or {}).items():
            trades_give[r] += int(a)
        for r, a in (get  or {}).items():
            trades_get[r]  += int(a)

    def _local_trade_logger(source, give, get, harbor_resource=None):
        # zbroji sve dane/primljene resurse
        for r, a in (give or {}).items():
            trades_give[r] += int(a)
        for r, a in (get or {}).items():
            trades_get[r]  += int(a)
        # zbroji broj trade-ova po tipu
        trade_counts[source] += 1

    # uključi hook za cijelu partiju
    set_trade_logger(_local_trade_logger)

    def _one_unit_swap_logged(cost, hand):
        before = hand.copy()
        ok, missing = _one_unit_swap_towards(cost, hand)
        after = hand.copy()

        if ok:
            # delta -> give/get
            keys  = set(before) | set(after)
            delta = {k: int(after.get(k, 0) - before.get(k, 0)) for k in keys}
            give  = {k: -v for k, v in delta.items() if v < 0}
            get   = {k:  v for k, v in delta.items() if v > 0}

            # JEDINO OVO! (nema lokalnog _log_trade)
            _log_trade_event('swap', give, get, None)

        return ok, missing





    while vp < target_vp:
        # pokušaj izbjeći discard ako si ≥8 kartica
        harb = _harbors_owned(harbors_list, settlements, cities)
        try:
            plan_action, plan_target = _plan_next_action(
                game_graph, settlements, cities, my_roads, hand, harbors_list
            )
        except Exception:
            plan_action, plan_target = None, None

        allow_dev_now = (total_cards() >= 8) or (stalled_under7 >= 4)   # NEW
        dev_deck_for_airbag = dev_deck if allow_dev_now else None       # NEW

        mit = _pre_roll_risk_mitigation(
            hand=hand,
            harbors_set=harb,
            neighbors=neighbors, my_roads=my_roads, settlements=settlements, cities=cities, game_graph=game_graph,
            dev_deck=dev_deck_for_airbag,   # None => ne kupuje dev, lista => smije kupiti dev
            dev_hand=dev_hand,
            spend_func=_spend_and_log,      # LOGIRA troškove
            target_keep=7,
            plan_action=plan_action, plan_target=plan_target,
        )
        if mit.get("vp_from_dev", 0):
            dev_vp += mit["vp_from_dev"]
            vp = len(settlements)*1 + len(cities)*2 + dev_vp + army_vp

        rolls += 1
        played_knights_this_turn = False
        r = roll_dice()
        dice_hist[r] += 1

        # --- 7: discard + pomak lopova (svaka 4. sedmica -> korisnički izbor)
        if r == 7:
            seven_count += 1
            _discard_half(hand, resource_stolen)

            candidates = [h for h in catan_map if h is not robber_at] or list(catan_map)

            if seven_count % 4 == 0 and on_user_robber_choice is not None:
                taken_v = settlements | cities
                allowed = [h for h in candidates if not any(h in vkey for vkey in taken_v)] or candidates
                try:
                    chosen = on_user_robber_choice(allowed, {"roll_index": rolls, "seven_index": seven_count})
                    robber_at = chosen if chosen in allowed else random.choice(allowed)
                except Exception:
                    robber_at = random.choice(allowed)
            else:
                # default: pusti da “život” (ostali igrači) pomakne random
                robber_at = random.choice(candidates)

        else:
            # produkcija (blokada na heksu s lopovom)
            robbed = {robber_at} if robber_at is not None else set()
            before = hand.copy()
            _collect_production_for_roll(r, settlements, cities, game_graph, hand, robbed_hexes=robbed)
            # evidentiraj dobitke
            for res, newv in hand.items():
                delta = newv - before.get(res, 0)
                if delta > 0:
                    resource_gained[res] += delta

        # --- svako 3. bacanje: točno 1 swap 1:1 (CITY > SETTLEMENT > ROAD)
        if rolls % 3 == 0:
            taken_v = settlements | cities
            if len(cities) < MAX_CITY and settlements:
                _one_unit_swap_logged(COST_CITY, hand)
            else:
                legal_conn = _legal_settlement_sites_connected(game_graph, taken_v, my_roads)
                if len(settlements) < MAX_SETT and legal_conn:
                    ok, _ = _one_unit_swap_logged(COST_SETTLEMENT, hand)
                    if not ok:
                        _one_unit_swap_logged(COST_ROAD, hand)
                else:
                    _one_unit_swap_logged(COST_ROAD, hand)

        # --- planer odluči što je “najbrže” ostvarivo
        plan_action, plan_target = _plan_next_action(game_graph, settlements, cities, my_roads, hand, harbors_list)

        # --- iskoristi jednu dev kartu (ako je ima)
        if dev_hand.get(DEV_YOP, 0) > 0:
            before = hand.copy()
            _play_yop(hand, game_graph, settlements, cities, plan_action, plan_target)
            for res, newv in hand.items():
                delta = newv - before.get(res, 0)
                if delta > 0:
                    resource_gained[res] += delta
            dev_hand[DEV_YOP] -= 1
            yop_played += 1

        elif dev_hand.get(DEV_RB, 0) > 0:
            built = _play_road_building(neighbors, my_roads, settlements, cities, harbors_list, game_graph)
            if built > 0:
                built_counts["road"] += built
                dev_hand[DEV_RB] -= 1
                rb_played += 1

        elif dev_hand.get(DEV_KNIGHT, 0) > 0 and not played_knights_this_turn:
            robber_at = _play_knight(catan_map, settlements, cities, robber_at)
            dev_hand[DEV_KNIGHT] -= 1
            played_knights_this_turn = True
            knights_played += 1
            if not army_awarded and knights_played >= 3:
                army_awarded = True
                army_vp = 2
            vp = len(settlements)*1 + len(cities)*2 + dev_vp + army_vp

        # --- greedy gradnja (ponavljaj dok se nešto promijeni)
        changed = True
        built_or_bought = True 
        roads_built_this_turn = 0
        while changed and vp < target_vp:
            changed = False  
            built_or_bought = False 
            harb = _harbors_owned(harbors_list, settlements, cities)

            # (0) kupi DEV ako plan kaže “dev”
            allow_dev_now = (total_cards() >= 8) or (stalled_under7 >= 4)
            if plan_action == "dev" and allow_dev_now and dev_deck and _trade_to_afford(COST_DEV, hand, harb):  
                _spend_and_log(COST_DEV, kind="dev")
                card = dev_deck.pop(0)
                dev_hand[card] += 1
                if card == DEV_VP:
                    dev_vp += 1
                    vp = len(settlements)*1 + len(cities)*2 + dev_vp + army_vp
                built_or_bought = True   # NEW
                changed = True
                continue

            # (1) CITY (≤4) — podigni selo s najvećim delta-gainom
            if len(cities) < MAX_CITY and settlements:
                if _trade_to_afford(COST_CITY, hand, harb):
                    _spend_and_log(COST_CITY, kind="city")
                    s_best = max(settlements, key=lambda vk: _vertex_gain(vk, game_graph))
                    settlements.remove(s_best)
                    cities.add(s_best)
                    built_counts["city"] += 1
                    vp = len(settlements)*1 + len(cities)*2 + dev_vp + army_vp
                    built_or_bought = True
                    changed = True
                    continue

            # (2) SETTLEMENT (≤5) — distance rule + uz moju cestu
            if len(settlements) < MAX_SETT:
                taken_v = settlements | cities
                legal_conn = _legal_settlement_sites_connected(game_graph, taken_v, my_roads)
                if legal_conn and _trade_to_afford(COST_SETTLEMENT, hand, harb):
                    _spend_and_log(COST_SETTLEMENT, kind="settlement")
                    place = max(legal_conn, key=lambda vk: _vertex_gain(vk, game_graph))
                    settlements.add(place)
                    built_counts["settlement"] += 1
                    vp = len(settlements)*1 + len(cities)*2 + dev_vp + army_vp
                    built_or_bought = True
                    changed = True
                    continue

            # (3) ROAD — prema najboljem budućem cilju (gain/dist × harbor bonus)
            taken_v = settlements | cities
            legal_by_distance = _legal_settlement_sites_distance_rule(game_graph, taken_v)
            if legal_by_distance and roads_built_this_turn < 3:
                sources = set()
                for e in my_roads:
                    a, b = list(e); sources.add(a); sources.add(b)
                sources |= taken_v

                best_score = None
                target = None
                for vk in legal_by_distance:
                    path = _shortest_path_vertex(neighbors, sources or (settlements or []), vk)
                    if not path:
                        continue
                    dist_edges = max(1, len(path) - 1)
                    score = _vertex_gain(vk, game_graph) / dist_edges
                    score *= (1.0 + _harbor_priority_bonus(vk, harbors_list, settlements, cities, game_graph))
                    if best_score is None or score > best_score:
                        best_score, target = score, vk

                next_edge = _pick_next_road_towards(neighbors, my_roads, taken_v, target)
                if next_edge:
                    buildable = _buildable_roads(neighbors, my_roads, taken_v)
                    if next_edge in buildable and _trade_to_afford(COST_ROAD, hand, harb):
                        _spend_and_log(COST_ROAD, kind="road")
                        my_roads.add(next_edge)
                        built_counts["road"] += 1
                        roads_built_this_turn += 1
                        built_or_bought = True
                        changed = True
                        continue
        if total_cards() < 7 and not built_or_bought:
            stalled_under7 += 1
        else:
            stalled_under7 = 0
            
    set_trade_logger(None)

    return {
        "rolls_used": rolls,
        "vp": vp,
        "settlements": settlements,
        "cities": cities,
        "built_counts": built_counts,
        "roads": my_roads,
        "robber_hex": robber_at,
        # start markeri za UI
        "start_settlements": start_settlements,
        "start_roads": start_roads,
        # dev info
        "dev_hand": dict(dev_hand),
        "dev_vp": dev_vp,
        "dev_deck_remaining": len(dev_deck),
        # statistika
        "resource_gained": dict(resource_gained),
        "resource_spent": dict(resource_spent),
        "dice_hist": dict(dice_hist),
        "army_vp": army_vp,
        "knights_played": knights_played,
        "rb_played": rb_played,
        "yop_played": yop_played,
        "trades_give": dict(trades_give),   # NEW
        "trades_get":  dict(trades_get),
        "resource_stolen": dict(resource_stolen),
        "trade_counts": dict(trade_counts),
        "spent_breakdown": {k: dict(v) for k, v in spent_breakdown.items()},
    }



def _edge(u, v):
    """Undirected edge kao frozenset dvaju vertex_key-eva."""
    return frozenset([u, v])

def _vertices_adjacent(v1, v2):
    """Dva vrha su susjedna ako dijele točno 2 od 3 heks koordinate."""
    return len(set(v1) & set(v2)) == 2

def build_vertex_neighbors(game_graph):
    """
    Vrati (neighbors, edges):
      neighbors: dict[vertex_key] -> set[susjedni_vertex_key]
      edges: set[frozenset({v1,v2})]
    """
    keys = list(game_graph.keys())
    neighbors = {k: set() for k in keys}
    edges = set()
    for i, a in enumerate(keys):
        for b in keys[i+1:]:
            if _vertices_adjacent(a, b):
                neighbors[a].add(b)
                neighbors[b].add(a)
                edges.add(_edge(a, b))
    return neighbors, edges

def _legal_settlement_sites_distance_rule(game_graph, taken_vertices):
    """Svi vrhovi koji poštuju pravilo udaljenosti (min 2 vrha)."""
    out = []
    for key, v in game_graph.items():
        if len(v.neighbors_hexagons) != 3:
            continue
        if any(_vertices_adjacent(key, t) for t in taken_vertices) or key in taken_vertices:
            continue
        out.append(key)
    return out

def _legal_settlement_sites_connected(game_graph, taken_vertices, my_roads):
    """Distance rule + mora biti uz moju cestu."""
    legal = _legal_settlement_sites_distance_rule(game_graph, taken_vertices)
    if not my_roads:
        return []  # bez ceste uz vrh (osim početnog postavljanja) nema gradnje
    touched = set()
    for e in my_roads:
        v1, v2 = list(e)
        touched.add(v1); touched.add(v2)
    return [vk for vk in legal if vk in touched]

def _buildable_roads(neighbors, my_roads, taken_vertices):
    """
    Cestu smiješ graditi ako je spojena na tvoju mrežu:
    - dijeli vrh s postojećom mojom cestom, ili
    - graniči s mojim selom/gradom.
    """
    frontier = set()
    for e in my_roads:
        a, b = list(e)
        frontier.add(a); frontier.add(b)
    frontier |= set(taken_vertices)  # ceste se smiju "krenuti" iz postojećih naselja/gradova

    buildable = set()
    for a in frontier:
        for b in neighbors[a]:
            e = _edge(a, b)
            if e not in my_roads:
                buildable.add(e)
    return buildable

def _shortest_path_vertex(neighbors, sources, target):
    """BFS najkraći put (po vrhovima) od bilo kojeg source vrha do target-a; vrati listu vrhova."""
    q = deque()
    seen = set()
    parent = {}
    for s in sources:
        q.append(s)
        seen.add(s)
    while q:
        u = q.popleft()
        if u == target:
            # rekonstrukcija
            path = [u]
            while u in parent:
                u = parent[u]
                path.append(u)
            path.reverse()
            return path
        for v in neighbors[u]:
            if v not in seen:
                seen.add(v)
                parent[v] = u
                q.append(v)
    return None

def _pick_next_road_towards(neighbors, my_roads, taken_vertices, target):
    """
    Odaberi sljedeći edge koji treba izgraditi (ako postoji put) kako bismo došli do 'target' vrha.
    'Sources' su vrhovi koje već dodiruje moja mreža (ceste + naselja/gradovi).
    """
    sources = set()
    for e in my_roads:
        a, b = list(e)
        sources.add(a); sources.add(b)
    sources |= set(taken_vertices)

    if not sources:
        return None  # nemamo odakle krenuti

    path = _shortest_path_vertex(neighbors, sources, target)
    if not path or len(path) < 2:
        return None

    # Prvi edge na putu koji još nije izgrađen
    for i in range(len(path) - 1):
        e = _edge(path[i], path[i+1])
        if e not in my_roads:
            return e
    return None

def _best_robber_hex(catan_map, settlements, cities, current_hex):
    """
    Izaberi heks koji nas najmanje boli:
    - preferiraj pustinju (ako nije trenutna),
    - inače heks koji dodiruje najmanje naših vrhova (settlements u cities),
      a ako je izjednačeno, uzmi onaj s manjim DICE_PROB.
    """
    taken_vertices = settlements | cities
    # prvo probaj pustinju (drugačiju od trenutne)
    deserts = [h for h in catan_map if getattr(h, 'resource', None) == 'Desert' and h is not current_hex]
    if deserts:
        return deserts[0]

    def touches_my_vertices(hx):
        # hx dodiruje vrh ako se pojavljuje u njegovom vertex_key-u
        count = 0
        for vkey in taken_vertices:
            if hx in vkey:
                count += 1
        return count

    candidates = [h for h in catan_map if h is not current_hex]
    # rangiraj po: (broj dodirnutih mojih vrhova, DICE_PROB broja – manji bolji)
    def score(h):
        num = getattr(h, 'number', None)
        prob = DICE_PROB.get(num, 0)
        return (touches_my_vertices(h), prob)
    return sorted(candidates, key=score)[0] if candidates else current_hex



def _can_spend_with_free_exchange(cost, hand):
    """Provjera: pod 1:1 zamjene možemo li pokriti 'cost' iz ukupne količine u ruci?"""
    return sum(hand.values()) >= sum(cost.values())

def _choose_start_vertices_via_sim(game_graph, trials=100, rolls_per_trial=50):
    """
    Vraća do 2 vrha:
      - prvi = globalno najbolji po simulate_trials,
      - drugi = najbolji koji nije susjed prvome (distance rule).
    """
    sim = simulate_trials(game_graph, trials=trials, rolls_per_trial=rolls_per_trial)
    ranked = sorted(sim["vertex_totals"].items(), key=lambda kv: kv[1], reverse=True)
    if not ranked:
        return []

    first = ranked[0][0]
    second = None
    for vk, _ in ranked[1:]:
        if not _vertices_adjacent(first, vk):
            second = vk
            break
    return [first] + ([second] if second else [])

def _compute_need_for_cost(cost, hand):
    """Koliko nam još treba za zadani cost po resursu (negativno -> 0)."""
    return {r: max(0, cost.get(r, 0) - hand.get(r, 0)) for r in cost}

def _one_unit_swap_towards(cost, hand):
    """
    Napravi točno JEDNU zamjenu (1:1) iz najbrojnijeg resursa u onaj
    koji nam najviše nedostaje za 'cost'. Vraća (True,(from,to)) ili (False,None).
    """
    need = _compute_need_for_cost(cost, hand)
    needed = [r for r, m in need.items() if m > 0]
    if not needed:
        return False, None  # nema manjkova, nema potrebe za swapom

    # ciljaj resurs s najvećim manjkovi(ma)
    r_to = max(needed, key=lambda r: need[r])

    # uzmi 1 iz resursa kojeg imamo najviše (osim r_to)
    r_from = None
    best_qty = 0
    for rr, qty in hand.items():
        if rr != r_to and qty > best_qty:
            best_qty = qty
            r_from = rr
    if r_from is None or best_qty <= 0:
        return False, None

    hand[r_from] -= 1
    hand[r_to] = hand.get(r_to, 0) + 1
    return True, (r_from, r_to)

def _pre_roll_risk_mitigation(
    hand,
    harbors_set,
    neighbors=None, my_roads=None, settlements=None, cities=None, game_graph=None,
    dev_deck=None,            # ako je None → NE kupujemo dev (blokira kupnju dok npr. <7 karata)
    dev_hand=None,
    spend_func=None,          # npr. _spend_and_log(cost)
    trade_func=None,          # npr. _trade_to_afford_logged(cost, hand, harbors_set)
    target_keep=7,            # pokušaj držati broj kartica < target_keep prije bacanja
    plan_action=None, plan_target=None,
):
    """
    Pre-roll “airbag”: ako imamo previsoko kartica (>= target_keep), pokušaj kupiti
    DEV karte (po potrebi uz trade s bankom/lukama) dok ne padnemo ispod praga
    ili dok se više ništa ne može.

    * NE gradi ništa (nema cesta/sela/gradova ovdje) — time izbjegavamo duplo
      trošenje u odnosu na glavni 'greedy build' nakon bacanja.
    * Svi tradeovi idu kroz 'trade_func' (da se logira Give/Get).
    * Svo trošenje resursa ide kroz 'spend_func' (da se logira “Potrošeno”).
    * Vraća: {'vp_from_dev': k}  — broj VP kartica povučenih ovdje (ako ih ima).
    """
    if dev_hand is None:
        dev_hand = Counter()

    def total_cards():
        # broj kartica u ruci (negativne vrijednosti tretiramo kao 0, čisto zaštita)
        return sum(max(0, int(v)) for v in hand.values())

    def _spend_logged(cost: dict):
        if spend_func is not None:
            spend_func(cost)
        else:
            _spend(cost, hand)  # “golo” trošenje ako nema loggera

    def _trade_to_afford_logged_local(cost: dict) -> bool:
        # koristi hook ako je zadan (logira Give/Get); inače fallback na baznu funkciju
        if trade_func is not None:
            return trade_func(cost, hand, harbors_set)
        return _trade_to_afford(cost, hand, harbors_set)

    vp_from_dev = 0
    changed = True
    guard = 0

    # Pokušavaj dok imamo previše kartica i dok se nešto događa
    while total_cards() >= target_keep and changed and guard < 32:
        changed = False
        guard += 1

        # Jedina dopuštena pre-roll potrošnja: kupnja DEV karte
        if dev_deck and len(dev_deck) > 0 and _trade_to_afford_logged_local(COST_DEV):
            _spend_logged(COST_DEV)
            # uzmi vrh špila (pretpostavka: špil je već promiješan)
            card = dev_deck.pop(0)
            dev_hand[card] += 1
            if card == DEV_VP:
                vp_from_dev += 1
            changed = True
            # nastavi petlju dokle god imamo previše kartica i možemo trošiti
            continue

        # Ako ne možemo više smanjiti ruku, prekid
        break

    return {"vp_from_dev": vp_from_dev}

_TRADE_LOGGER = None

def set_trade_logger(fn):  # fn(source, give:dict, get:dict, harbor_resource:str|None)
    global _TRADE_LOGGER
    _TRADE_LOGGER = fn

def _log_trade_event(source, give, get, harbor_resource=None):
    """
    source: 'bank' | 'harbor31' | 'harbor21' | 'swap'
    give/get: npr. {'drvo':4} -> {'psenica':1}
    harbor_resource: kod 2:1 luka ime resursa ('drvo'...), inače None
    """
    if _TRADE_LOGGER is not None:
        try:
            _TRADE_LOGGER(source, give or {}, get or {}, harbor_resource)
        except Exception:
            pass

        
def _make_dev_deck(rng):
    deck = (
        [DEV_KNIGHT]*14 +
        [DEV_VP]*5 +
        [DEV_RB]*2 +
        [DEV_YOP]*2
    )
    rng.shuffle(deck)
    return deck

def _resource_production_profile(game_graph, settlements, cities):
    """
    Procjena izlaza po resursu (u 'pip' jedinicama).
    """
    prof = Counter()
    for vkey in settlements:
        v = game_graph[vkey]
        for h in v.neighbors_hexagons:
            if h.resource == 'Desert': continue
            prof[h.resource] += DICE_PROB.get(getattr(h, 'number', None), 0) * 1
    for vkey in cities:
        v = game_graph[vkey]
        for h in v.neighbors_hexagons:
            if h.resource == 'Desert': continue
            prof[h.resource] += DICE_PROB.get(getattr(h, 'number', None), 0) * 2
    return prof

def _harbor_vertices(harbors_list):
    """
    Vrati listu (tip, {vertex_key_A, vertex_key_B}).
    tip je '3:1' ili resurs ('drvo','cigla','ovca','psenica','kamen').
    """
    out = []
    for hb in harbors_list or []:
        (kA,_), (kB,_) = hb.endpoints
        out.append((hb.type, {kA, kB}))
    return out

def _harbor_priority_bonus(vkey, harbors_list, settlements, cities, game_graph):
    """
    Ako cilj vkey dodiruje luku koja nam je korisna, dodaj bonus:
    - 2:1 za naš 'višak' resurs → +80%
    - 3:1 → +50%
    Inače 0.
    """
    prof = _resource_production_profile(game_graph, settlements, cities)
    if not prof: 
        return 0.0
    # resurs s najvećim viškom (grubo: najveći iznos u prof)
    top_res = max(prof, key=lambda r: prof[r])

    bonus = 0.0
    for typ, vset in _harbor_vertices(harbors_list):
        if vkey in vset:
            if typ == '3:1':
                bonus = max(bonus, 0.5)
            elif typ == top_res:
                bonus = max(bonus, 0.8)
    return bonus

def _vertex_gain(vkey, game_graph):
    """
    Očekivani prirast proizvodnje ako ovdje postavimo SETTLEMENT (+1 po pogodku).
    (Za CITY će delta biti dodatnih +1 po pogodku, ali koristimo ovo za cilj sela.)
    """
    v = game_graph[vkey]
    gain = 0
    for h in v.neighbors_hexagons:
        if getattr(h, 'resource', None) == 'Desert':
            continue
        num = getattr(h, 'number', None)
        gain += DICE_PROB.get(num, 0)
    return gain

def _production_rate_by_resource(game_graph, settlements, cities):
    """
    'Stopa' po resursu ~ pip jedinice po rollu.
    """
    rate = Counter()
    for vkey in settlements:
        for h in game_graph[vkey].neighbors_hexagons:
            if h.resource=='Desert': continue
            rate[h.resource] += DICE_PROB.get(h.number, 0) * 1
    for vkey in cities:
        for h in game_graph[vkey].neighbors_hexagons:
            if h.resource=='Desert': continue
            rate[h.resource] += DICE_PROB.get(h.number, 0) * 2
    return rate

def _expected_rolls_to_afford(cost, hand, rate):
    """
    Gruba procjena: za svaki resurs izračunaj koliko 'pip-rola' treba da stigne manjak.
    Manjak/stopa → skalar koji je usporediv između akcija.
    Ako stopa 0 i fali resursa → vrati veliku kaznu.
    """
    total = 0.0
    BIG = 1e9
    for r, needed in cost.items():
        missing = max(0, needed - hand.get(r,0))
        if missing <= 0:
            continue
        if rate.get(r, 0) <= 0:
            return BIG
        total += missing / rate[r]
    return total if total>0 else 0.0

def _plan_next_action(game_graph, settlements, cities, my_roads, hand, harbors_list):
    """
    Vrati ('city'|'settlement'|'road'|'dev'|None, optional_target)
    – bira najbržu akciju prema očekivanim bacanjima.
    """
    rate = _production_rate_by_resource(game_graph, settlements, cities)
    taken = settlements | cities
    legal_conn = _legal_settlement_sites_connected(game_graph, taken, my_roads)
    buildable = _buildable_roads(build_vertex_neighbors(game_graph)[0], my_roads, taken)[0] if False else None  # not used

    # moguće akcije
    options = []

    # city (ako imamo selo)
    if settlements:
        options.append(("city", None, _expected_rolls_to_afford(COST_CITY, hand, rate)))

    # settlement (ako postoji legalno spojeno mjesto)
    if legal_conn:
        # biramo cilj koji minimizira rolls-to-afford + (dist * mali_penal)
        neighbors, _ = build_vertex_neighbors(game_graph)
        sources = set()
        for e in my_roads:
            a,b = list(e); sources.add(a); sources.add(b)
        sources |= taken
        best_cost = None
        best_v = None
        for vk in legal_conn:
            # nema dodatnih cesta – već je spojeno
            erolls = _expected_rolls_to_afford(COST_SETTLEMENT, hand, rate)
            # nagradi bolje vrhove: mali minus
            erolls -= 0.01 * _vertex_gain(vk, game_graph)
            if best_cost is None or erolls < best_cost:
                best_cost = erolls; best_v = vk
        if best_v:
            options.append(("settlement", best_v, best_cost))

    # road – prema najboljem budućem mjestu (distance rule)
    neighbors, _ = build_vertex_neighbors(game_graph)
    legal_by_distance = _legal_settlement_sites_distance_rule(game_graph, taken)
    if legal_by_distance:
        # cilj koji maximizira (gain/dist) s harbor bonusom
        sources = set()
        for e in my_roads:
            a,b = list(e); sources.add(a); sources.add(b)
        sources |= taken
        best_score = None
        best_v = None
        for vk in legal_by_distance:
            path = _shortest_path_vertex(neighbors, sources or (settlements or []), vk)
            if not path: 
                continue
            dist = max(1, len(path)-1)
            score = _vertex_gain(vk, game_graph)/dist
            score *= (1.0 + _harbor_priority_bonus(vk, harbors_list, settlements, cities, game_graph))
            if best_score is None or score > best_score:
                best_score = score; best_v = vk
        if best_v:
            erolls = _expected_rolls_to_afford(COST_ROAD, hand, rate)  # 1 cesta
            # mali bonus za put koji se isplati
            erolls -= 0.01 * best_score
            options.append(("road", best_v, erolls))

    # dev karta kao “sigurna” investicija (ako je deck još pun)
    options.append(("dev", None, _expected_rolls_to_afford(COST_DEV, hand, rate) + 0.2))

    if not options:
        return (None, None)

    # odaberi minimalni 'erolls'
    action, target, _ = min(options, key=lambda t: t[2])
    return action, target


# ---------- IDDFS najkraći put između vrhova ----------
def _shortest_path_vertex_iddfs(neighbors, sources, target, max_depth=10):
    """
    IDDFS: vraća najkraći path (lista vrhova) od bilo kojeg vrha u 'sources' do 'target'.
    Memory ~DFS, ali garantira najkraći put (kao BFS) u neusmjerenom, neuteženom grafu.
    """
    if target in sources:
        return [next(iter(sources))]

    # jedno pomoćno DLS (depth-limited search)
    def _dls(start):
        # (node, path, depth)
        stack = [(start, [start], 0)]
        seen_at_depth = {start: 0}
        while stack:
            v, path, d = stack.pop()
            if v == target:
                return path
            if d >= limit:
                continue
            for nb in neighbors[v]:
                nd = d + 1
                # gurni samo ako ga nismo vidjeli bliže ili jednako
                if nb not in seen_at_depth or nd < seen_at_depth[nb]:
                    seen_at_depth[nb] = nd
                    stack.append((nb, path + [nb], nd))
        return None

    for limit in range(1, max_depth + 1):
        for s in sources:
            p = _dls(s)
            if p:
                return p
    return None


# ---------- očekivani (ne-simulacijski) yield naselja ----------
def _expected_settlement_yield(vkey, game_graph, total_rolls):
    probs = {2:1/36, 3:2/36, 4:3/36, 5:4/36, 6:5/36, 7:6/36,
             8:5/36, 9:4/36, 10:3/36, 11:2/36, 12:1/36}
    cnt = Counter()
    for hx in _vertex_hexes(game_graph, vkey):   # ⬅️ OVDJE
        res = getattr(hx, "resource", None)
        num = getattr(hx, "number", None)
        if not res or res == "Desert" or num is None or num == 7:
            continue
        hits = total_rolls * probs.get(num, 0.0)
        if hits > 0:
            cnt[res] += int(round(hits))
    return cnt



# ---------- glavno: izbor start naselja za 4 igrača ----------
def pick_four_players_start(catan_map, game_graph, harbors_list=None,
                            trials=100, rolls_per_trial=50, use_iddfs=True):
    neighbors, _ = build_vertex_neighbors(game_graph)

    order = [0,1,2,3,3,2,1,0]
    placements = []
    taken = set()
    roads = []

    def _score(vk): return _vertex_gain(vk, game_graph)

    for pid in order:
        legal = _legal_settlement_sites_distance_rule(game_graph, taken)
        if not legal: break
        best = max(legal, key=_score)
        placements.append((pid, best))
        taken.add(best)

        future_legal = _legal_settlement_sites_distance_rule(game_graph, taken)
        if future_legal:
            target = max(future_legal, key=_score)
            if use_iddfs:
                path = _shortest_path_vertex_iddfs(neighbors, {best}, target, max_depth=12)
            else:
                path = _shortest_path_vertex(neighbors, {best}, target)
            if path and len(path) >= 2:
                roads.append(((best, path[1]), pid))

    total_rolls = trials * rolls_per_trial
    hex_index = _build_hex_index(catan_map)  # ⬅️ indeks iz mape
    yields = []
    for pid, vk in placements:
        y = _expected_settlement_yield(vk, game_graph, total_rolls, hex_index=hex_index)
        yields.append((pid, vk, y))

    return {"placements": placements, "roads": roads,
            "yields": yields, "total_rolls": total_rolls}


def collect_settlements_production(roll, settlements, game_graph):
    """
    Kolektira resurse za zadano bacanje, samo za sela.
    Vraća Counter objekt s dobivenim resursima.
    """
    gained = Counter()
    for vkey in settlements:
        v = game_graph[vkey]
        for h in v.neighbors_hexagons:
            # provjeri resurs i broj, preskoči pustinju
            if getattr(h, 'resource', None) == 'Desert':
                continue
            if getattr(h, 'number', None) == roll:
                gained[h.resource] += 1
    return gained


def simulate_settlement_yields(game_graph, placements, total_rolls, seed=None, sample_every=100):
    """
    Realizirana simulacija prinosa za zadane 'placements' ([(pid, vkey), ...], ukupno do 8).
    Vraća:
      - curves: po igraču kumulativne krivulje (1. i 2. selo) za plot
      - final_by_player: realizirani resursi po igraču i selu (Counteri)
      - total_first / total_second: zbrojevi resursa preko svih igrača
      - avg_first_per_roll / avg_second_per_roll: prosjek po bacanju (preko onih igrača koji imaju 1./2. selo)
      - dice_hist, total_rolls
    """
    if seed is not None:
        random.seed(seed)

    # Mapiraj sela po igraču redoslijedom postavljanja
    by_player = [[] for _ in range(4)]
    for pid, vk in placements:
        if 0 <= pid < 4:
            by_player[pid].append(vk)

    # Pre-mapiraj vkey -> lista (num, res) za brzu produkciju
    adj = {}
    for pid in range(4):
        for i, vk in enumerate(by_player[pid]):
            hexes = _vertex_hexes(game_graph, vk)
            lst = []
            for hx in hexes:
                res = getattr(hx, "resource", None)
                num = getattr(hx, "number", None)
                if not res or res == "Desert" or num is None or num == 7:
                    continue
                lst.append((num, res))
            adj[vk] = lst

    # Brojači i krivulje
    dice_hist = Counter()
    final_by_player = []
    for pid in range(4):
        slots = len(by_player[pid])
        final_by_player.append([Counter() for _ in range(slots)])

    curves = []
    for pid in range(4):
        curves.append({
            "player": pid,
            "xs": [],
            "y1": [],
            "y2": [],
        })
    cum_totals = [ [0, 0] for _ in range(4) ]

    # Simuliraj bacanja
    for t in range(1, total_rolls + 1):
        r = roll_dice()
        dice_hist[r] += 1
        if r == 7:
            # u ovoj analizi ne pomičemo lopova
            pass
        else:
            # dodijeli resurse po selima
            for pid in range(4):
                # sela 1. i 2.
                for idx, vk in enumerate(by_player[pid]):
                    gained_now = 0
                    
                    # Pronađi susjedne heksove za ovaj vrh (vkey)
                    # OVDJE je ključna promjena: koristiš Vrh objekt iz grafa
                    if vk in game_graph:
                        v = game_graph[vk]
                        for h in v.neighbors_hexagons:
                            if getattr(h, 'resource', None) != 'Desert' and getattr(h, 'number', None) == r:
                                final_by_player[pid][idx][h.resource] += 1
                                gained_now += 1
                    
                    # kumulativno za krivulju
                    if idx == 0:
                        cum_totals[pid][0] += gained_now
                    elif idx == 1:
                        cum_totals[pid][1] += gained_now

        # uzorkuj za graf
        if (t % max(1, sample_every) == 0) or (t == total_rolls):
            for pid in range(4):
                curves[pid]["xs"].append(t)
                y1 = cum_totals[pid][0] if len(by_player[pid]) >= 1 else 0
                y2 = cum_totals[pid][1] if len(by_player[pid]) >= 2 else 0
                curves[pid]["y1"].append(y1)
                curves[pid]["y2"].append(y2)

    # zbrojevi i prosjeci (preko igrača koji imaju 1./2. selo)
    total_first = 0
    total_second = 0
    cnt_first_players = 0
    cnt_second_players = 0
    for pid in range(4):
        if len(final_by_player[pid]) >= 1:
            total_first += sum(final_by_player[pid][0].values())
            cnt_first_players += 1
        if len(final_by_player[pid]) >= 2:
            total_second += sum(final_by_player[pid][1].values())
            cnt_second_players += 1

    avg_first_per_roll = (total_first / total_rolls / cnt_first_players) if cnt_first_players > 0 and total_rolls > 0 else 0.0
    avg_second_per_roll = (total_second / total_rolls / cnt_second_players) if cnt_second_players > 0 and total_rolls > 0 else 0.0

    return {
        "curves": curves,
        "final_by_player": final_by_player,
        "total_first": total_first,
        "total_second": total_second,
        "avg_first_per_roll": avg_first_per_roll,
        "avg_second_per_roll": avg_second_per_roll,
        "dice_hist": dict(dice_hist),
        "total_rolls": total_rolls,
    }


def _build_hex_index(catan_map):
    """NapravI indeks koordinata → Hex objekt."""
    idx3 = {}
    idx2 = {}
    for h in catan_map:
        if hasattr(h, "coords"):
            q, r, s = h.coords
        else:
            q = getattr(h, "q"); r = getattr(h, "r")
            s = getattr(h, "s", -q - r)
        idx3[(q, r, s)] = h
        idx2[(q, r)] = h
    return {"idx3": idx3, "idx2": idx2}

def _vertex_hexes_from_index(vkey, hex_index):
    """Vrati heksove koji dodiruju vrh vkey koristeći indeks iz mape."""
    out = []
    for triple in (list(vkey) if isinstance(vkey, (set, frozenset, list, tuple)) else []):
        if not isinstance(triple, (list, tuple)) or len(triple) < 2:
            continue
        q, r = triple[0], triple[1]
        s = triple[2] if len(triple) > 2 else (-q - r)
        h = (hex_index["idx3"].get((q, r, s)) or
             hex_index["idx2"].get((q, r)))
        if h:
            out.append(h)
    return out


def _vertex_hexes(game_graph, vkey):
    """
    Vraća listu heksova koji dodiruju vrh vkey, bez obzira kako je Vertex definiran.
    """
    node = game_graph[vkey]
    # najčešća polja
    if hasattr(node, "hexes") and node.hexes is not None:
        return node.hexes
    if hasattr(node, "adj_hexes") and node.adj_hexes is not None:
        return node.adj_hexes
    if hasattr(node, "touching_hexes") and node.touching_hexes is not None:
        return node.touching_hexes
    # ako je već kolekcija
    if isinstance(node, (list, tuple, set)):
        return list(node)
    # nema ničeg — vrati prazno
    return []



def _play_knight(catan_map, settlements, cities, current_robber):
    # pomakni razbojnika na “najmanje štetan” heks
    return _best_robber_hex(catan_map, settlements, cities, current_robber)

def _play_yop(hand, game_graph, settlements, cities, target_action=None, target_vertex=None):
    """
    Dodaj 2 resursa po izboru - heuristika: ono što najviše fali za planiranu akciju,
    ili prema profilu proizvodnje ako plana nema.
    """
    if target_action == "city":
        need = _compute_need_for_cost(COST_CITY, hand)
    elif target_action == "settlement":
        need = _compute_need_for_cost(COST_SETTLEMENT, hand)
    elif target_action == "road":
        need = _compute_need_for_cost(COST_ROAD, hand)
    else:
        need = {}

    picks = []
    for _ in range(2):
        cand = None
        if need:
            need_order = sorted(need.items(), key=lambda kv: kv[1], reverse=True)
            for r, miss in need_order:
                if miss > 0:
                    cand = r; break
        if cand is None:
            prof = _resource_production_profile(game_graph, settlements, cities)
            cand = max(prof, key=lambda r: prof[r]) if prof else RES_GRAIN
        hand[cand] += 1
        if cand in need and need[cand] > 0:
            need[cand] -= 1

def _play_road_building(neighbors, my_roads, settlements, cities, harbors_list, game_graph):
    """
    Postavi do 2 besplatne ceste. Za svaku cestu:
      1) odaberi najbolji cilj (gain/dist * harbor bonus),
      2) probaj ugraditi 'next edge' prema tom cilju,
      3) ako ne ide, uzmi bilo koji legalni edge (fallback).
    Vraća broj postavljenih cesta (0–2).
    """
    built = 0
    for _ in range(2):
        taken = settlements | cities

        # 1) legalni ciljevi po distance rule
        legal_by_distance = _legal_settlement_sites_distance_rule(game_graph, taken)
        if not legal_by_distance:
            break

        # izvori = krajevi mojih cesta + moja naselja/gradovi
        sources = set()
        for e in my_roads:
            a, b = list(e)
            sources.add(a); sources.add(b)
        sources |= taken

        # najbolji cilj (gain/dist * harbor bonus)
        best_v, best_score = None, None
        for vk in legal_by_distance:
            path = _shortest_path_vertex(neighbors, sources or (settlements or []), vk)
            if not path:
                continue
            dist_edges = max(1, len(path) - 1)
            score = _vertex_gain(vk, game_graph) / dist_edges
            score *= (1.0 + _harbor_priority_bonus(vk, harbors_list, settlements, cities, game_graph))
            if best_score is None or score > best_score:
                best_score, best_v = score, vk

        # buildable skup u ovom trenutku
        buildable = _buildable_roads(neighbors, my_roads, taken)
        if not buildable:
            break

        # 2) pokušaj 'next edge' prema najboljem cilju
        next_edge = None
        if best_v is not None:
            cand = _pick_next_road_towards(neighbors, my_roads, taken, best_v)
            if cand in buildable:
                next_edge = cand

        # 3) fallback: bilo koji legalni edge (da ne “propadne” 2. cesta)
        if next_edge is None:
            # heuristika: preferiraj edge čiji kraj je bliže najboljem cilju
            def _edge_score(e):
                a, b = list(e)
                # kratka metrika: minimalna udaljenost (u edge koracima) do best_v
                if best_v is None:
                    return 0
                pa = _shortest_path_vertex(neighbors, {a}, best_v)
                pb = _shortest_path_vertex(neighbors, {b}, best_v)
                da = (len(pa) - 1) if pa else 999
                db = (len(pb) - 1) if pb else 999
                return -min(da, db)  # bliže je bolje

            next_edge = max(buildable, key=_edge_score, default=None)

        if next_edge is None:
            break

        my_roads.add(next_edge)
        built += 1

    return built

