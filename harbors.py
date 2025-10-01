import math, random
from typing import List, Tuple, Optional
import models
import map_generate
import catan_engine

HEX_RADIUS = 1.0
RESOURCE_TYPES_HR = ["Wood", "Brick", "Sheep", "Wheat", "Stone"]  # 5 resursnih luka (2:1)
LAST_ANCHOR_VERTEX_KEY: Optional[Tuple] = None

def _get_coastal_vertices_in_order(game_graph) -> List[Tuple]:
    """
    Vrati listu KLJUČEVA obalnih vrhova u kružnom redoslijedu (sortirano po kutu od (0,0)).
    """
    vertices = catan_engine.find_coastal_vertices(game_graph)  # lista ključeva
    vertices.sort(
        key=lambda v_key: math.atan2(
            map_generate.get_vertex_pixel_from_key(v_key)[1],
            map_generate.get_vertex_pixel_from_key(v_key)[0]
        )
    )
    return vertices

def _edge_midpoint_from_vertices(vA_key, vB_key):
    ax, ay = map_generate.get_vertex_pixel_from_key(vA_key)
    bx, by = map_generate.get_vertex_pixel_from_key(vB_key)
    mx, my = (ax + bx) / 2.0, (ay + by) / 2.0
    return mx, my

def _build_types_and_gaps(P: int, H: int = 9) -> Tuple[List[str], List[int], List[Optional[str]]]:
    """
    Konstrukcija tipova i razmaka koja RIGOROZNO poštuje pravila.
    Vraća:
      types: ["R" ili "G"] * H
      gaps:  [int] * H   gdje gaps[k] je razmak između luke k i k+1 (mod H),
                         a gaps[-1] je wrap-gap (između zadnje i prve).
      res_assign: za "R" konkretan resurs, za "G" None
    Pravila:
      - točno 5xR (resurs 2:1) i 4xG (3:1)
      - svaki gap ∈ {1,2}
      - ako je R→R, tada gap == 2 (točka 4)
      - bez 3 iste vrste zaredom (točka 3)
      - suma svih gapova = P - 2*H (zatvaranje kruga)
    """
    if P < 2 * H + 1:
        raise ValueError("Not enough places for 9 harbors.")

    need_R, need_G = 5, 4
    total_gap = P - 2 * H  # suma svih razmaka

    best = None

    def fits_gap(prevT: str, currT: str, gap: int) -> bool:
        if gap not in (1, 2):
            return False
        # dvije uzastopne 2:1 → razmak mora biti 2
        if prevT == "R" and currT == "R":
            return gap == 2
        return True

    def no_three_in_row(last_two: List[str], nxt: str) -> bool:
        if len(last_two) < 2:
            return True
        return not (last_two[-1] == nxt and last_two[-2] == nxt)

    # 1) Izgradi tipove
    def build_types(types: List[str], r_left: int, g_left: int):
        nonlocal best
        if best is not None:
            return
        i = len(types)
        if i == H:
            # Prijeđi na gapove (H-1), wrap-gap na kraju
            build_gaps(types, [], total_gap)
            return
        opts = []
        if r_left > 0: opts.append("R")
        if g_left > 0: opts.append("G")
        for t in opts:
            if not no_three_in_row(types[-2:], t):
                continue
            types.append(t)
            build_types(types, r_left - (t == "R"), g_left - (t == "G"))
            types.pop()
            if best is not None:
                return

    # 2) Za zadane tipove biramo H-1 gapova (0→1, 1→2, ..., 7→8)
    def build_gaps(types: List[str], gaps: List[int], gap_left: int):
        nonlocal best
        if best is not None:
            return
        i = len(gaps)
        if i == H - 1:
            # wrap-gap (8→0)
            wrap_gap = gap_left
            if wrap_gap in (1, 2) and fits_gap(types[-1], types[0], wrap_gap):
                best = (types[:], gaps + [wrap_gap])
            return

        prevT = types[i]       # tip luke i
        currT = types[i + 1]   # tip luke i+1
        poss = [1, 2] if not (prevT == "R" and currT == "R") else [2]
        for g in poss:
            if g > gap_left:
                continue
            gaps.append(g)
            build_gaps(types, gaps, gap_left - g)
            gaps.pop()
            if best is not None:
                return

    build_types([], need_R, need_G)
    if best is None:
        raise RuntimeError("No valid harbor configuration found. Check constraints/preconditions.")

    types, gaps = best  # gaps[-1] je wrap-gap

    # Dodjela konkretnih resursa na 5×R
    res_order = RESOURCE_TYPES_HR[:]
    random.shuffle(res_order)
    res_assign: List[Optional[str]] = []
    ri = 0
    for t in types:
        res_assign.append(res_order[ri] if t == "R" else None)
        if t == "R":
            ri += 1

    return types, gaps, res_assign

def get_last_anchor_vertex_key():
    return LAST_ANCHOR_VERTEX_KEY

def _compute_start_indices_from_gaps(P: int, gaps: List[int]) -> List[int]:
    """
    starts[0] = 0; za k=0..H-2: starts[k+1] = (starts[k] + 2 + gaps[k]) % P
    (wrap-gap gaps[-1] ne koristimo za napredovanje - on samo validira zatvaranje kruga)
    """
    H = len(gaps)
    starts = [0]
    for k in range(H - 1):  # bez wrap-gapa
        starts.append((starts[-1] + 2 + gaps[k]) % P)
    return starts

def _rotate(seq, k):
    k %= len(seq)
    return seq[k:] + seq[:k]

def generate_harbors(map_hexagons, game_graph, anchor_vertex_key=None, random_rotate=True) -> List[models.Harbor]:
    """
    Vraća listu models.Harbor poštujući:
      (1) 9 luka: 5x 2:1 (resurs), 4x 3:1
      (2) max razmak 2 vrha
      (3) bez 3 iste vrste zaredom
      (4) R→R → razmak točno 2
      (5) 3:1 → razmak 1 ili 2
    Uz to:
      - ako je anchor_vertex_key zadan, taj vrh postaje “novi 1”
      - ako je random_rotate=True (zadano), start se slučajno pomiče svaki put
    """
    coast_vertices = _get_coastal_vertices_in_order(game_graph)
    P = len(coast_vertices)
    if P == 0:
        print("No coastal vertices found, harbors cannot be placed..")
        return []

    # Odredi pomak (offset) za rotaciju liste obalnih vrhova
    offset = 0
    if anchor_vertex_key is not None and anchor_vertex_key in coast_vertices:
        offset = coast_vertices.index(anchor_vertex_key)
    elif random_rotate:
        offset = random.randrange(P)

    if offset:
        coast_vertices = _rotate(coast_vertices, offset)
        
    global LAST_ANCHOR_VERTEX_KEY
    LAST_ANCHOR_VERTEX_KEY = coast_vertices[0]

    # Izgradi tipove i razmake, pa indekse startova luka
    types, gaps, res_assign = _build_types_and_gaps(P, H=9)
    starts = _compute_start_indices_from_gaps(P, gaps)

    # Pretvori u modele (sredina između dva uzastopna vrha + kut)
    harbors: List[models.Harbor] = []
    for k, s in enumerate(starts):
        vA_key = coast_vertices[s % P]
        vB_key = coast_vertices[(s + 1) % P]
        mx, my = _edge_midpoint_from_vertices(vA_key, vB_key)

        ang_deg = math.degrees(math.atan2(my, mx))
        if ang_deg < 0:
            ang_deg += 360.0

        h_type = res_assign[k] if types[k] == "R" else "3:1"

        harbors.append(
            models.Harbor(
                h_type,
                (mx, my),
                ang_deg,
                (vA_key, vB_key),
                endpoints=((vA_key, map_generate.get_vertex_pixel_from_key(vA_key)),
                           (vB_key, map_generate.get_vertex_pixel_from_key(vB_key)))
            )
        )
    return harbors