import random
import math
from collections import deque, defaultdict
import models

# ====== KOOORDINATE (3-4-5-4-3, cube) ======
cube_coords = [
    # Gornji red (3)
    (0, -2, 2), (1, -2, 1), (2, -2, 0),
    # Drugi red (4)
    (-1, -1, 2), (0, -1, 1), (1, -1, 0), (2, -1, -1),
    # Srednji red (5)
    (-2, 0, 2), (-1, 0, 1), (0, 0, 0), (1, 0, -1), (2, 0, -2),
    # Četvrti red (4)
    (-2, 1, 1), (-1, 1, 0), (0, 1, -1), (1, 1, -2),
    # Donji red (3)
    (-2, 2, 0), (-1, 2, -1), (0, 2, -2),
]
CENTER_HEX_COORD = (0, 0, 0)

# susjedi u cube koordinatama
CUBE_DIRS = [(1,0,-1),(0,1,-1),(-1,1,0),(-1,0,1),(0,-1,1),(1,-1,0)]

def neighbors_of(coord):
    q, r, s = coord
    out = []
    for dq, dr, ds in CUBE_DIRS:
        c = (q+dq, r+dr, s+ds)
        if c in cube_coords:
            out.append(c)
    return out

def neighbor_in_dir(hex_coord, direction):
    """
    Vraća koordinate susjednog heksagona u određenom smjeru.
    """
    q, r, s = hex_coord
    dq, dr, ds = CUBE_DIRS[direction]
    return (q + dq, r + dr, s + ds)

# precompute susjedstvo po indeksu radi brzine
index_of = {coord: i for i, coord in enumerate(cube_coords)}
NEIGHBORS_IDX = {i: [index_of[nc] for nc in neighbors_of(c)]
                 for i, c in enumerate(cube_coords)}

# ====== POMOĆ: piksel koordinate (FLAT-TOP) ======
def cube_to_flat_top_pixel(q, r):
    """Axial/cube -> pixel, FLAT-TOP hex (ravni vrh). Pretpostavljamo s = -q-r."""
    x = math.sqrt(3) * q + (math.sqrt(3)/2.0) * r
    y = 1.5 * r
    return x, y

# def get_vertex_coords_for_key(vertex_key):
#     ref_coord = next(iter(vertex_key))
#     x, y = cube_to_flat_top_pixel(ref_coord[0], ref_coord[1])
#     return (round(x, 3), round(y, 3))

# ====== RESURSI: raspored s ograničenjem klastera (max 3) ======
RESOURCES_BAG = (
    ['Wood'] * 4 +
    ['Brick'] * 3 +
    ['Sheep'] * 4 +
    ['Wheat'] * 4 +
    ['Stone'] * 3 +
    ['Desert'] * 1
)

def _max_component_size_of_resource(assign_list, resource_name):
    """Vrati veličinu najveće povezane komponente zadanog resursa u mreži."""
    seen = set()
    max_size = 0
    for i, res in enumerate(assign_list):
        if res != resource_name or i in seen:
            continue
        # BFS/DFS iz i
        q = deque([i])
        seen.add(i)
        size = 0
        while q:
            u = q.popleft()
            size += 1
            for v in NEIGHBORS_IDX[u]:
                if v not in seen and assign_list[v] == resource_name:
                    seen.add(v)
                    q.append(v)
        max_size = max(max_size, size)
    return max_size

def _valid_resource_layout(assign_list, max_cluster=3):
    """True ako nijedan resurs nema povezanu komponentu > max_cluster."""
    # preskoči None (još nedodijeljeno)
    for res in ['Wood','Brick','Sheep','Wheat','Stone']:  # pustinja ne ograničavamo
        if _max_component_size_of_resource(assign_list, res) > max_cluster:
            return False
    return True

def create_hexagons_with_resources():
    """
    Nasumično rasporedi resurse uz ograničenje:
      - najveća povezana komponenta istog resursa ≤ 3 (nema klastera od 4).
    Koristi jednostavan backtracking/reshuffle pristup.
    """
    bag = RESOURCES_BAG[:]
    attempts = 0
    while True:
        attempts += 1
        random.shuffle(bag)
        # brza provjera klastera (ponekad prođe iz 1.)
        if _valid_resource_layout(bag, max_cluster=3):
            break
        if attempts > 5000:
            # fallback: lakše popuštanje – pokušaćemo konstruktivno popunjavanje
            bag = _constructive_fill_with_cluster_limit()
            break

    map_hexagons = []
    for i, coords in enumerate(cube_coords):
        map_hexagons.append(models.Hexagon(bag[i], None, coords))
    return map_hexagons

def _constructive_fill_with_cluster_limit():
    """Konstruktivno punjenje: prolazi polje po polje i bira resurs koji ne kvari limit klastera."""
    bag = RESOURCES_BAG[:]
    random.shuffle(bag)
    # broj komada po resursu
    counts = defaultdict(int)
    for r in bag:
        counts[r] += 1

    assignment = [None]*len(cube_coords)
    order = list(range(len(cube_coords)))
    random.shuffle(order)

    def can_place(idx, res):
        assignment[idx] = res
        ok = _valid_resource_layout(assignment, max_cluster=3)
        assignment[idx] = None
        return ok

    for idx in order:
        # probaj sve resurse koji su ostali
        choices = [r for r, c in counts.items() if c > 0]
        random.shuffle(choices)
        placed = False
        for r in choices:
            if can_place(idx, r):
                assignment[idx] = r
                counts[r] -= 1
                placed = True
                break
        if not placed:
            # ako zapnemo, restart
            return _constructive_fill_with_cluster_limit()
    return assignment

# ====== BROJEVI: raspored s dodatnim pravilima ======
TOKENS = [2, 3,3, 4,4, 5,5, 6,6, 8,8, 9,9, 10,10, 11,11, 12]

def assign_numbers_to_map_improved(map_hexagons):
    """
    Dodjela brojeva uz pravila:
      - 6 i 8 nisu susjedi (klasično Catan pravilo)
      - 2 i 12 nisu susjedi
      - Ako oba 8 završe na istom resursu → nijedan 6 ne smije biti na tom resursu
      - Ako oba 6 završe na istom resursu → nijedan 8 ne smije biti na tom resursu
    """
    # indeksi heksova koji nisu pustinja
    non_desert_idx = [i for i, h in enumerate(map_hexagons) if h.resource != 'Desert']
    attempts = 0
    while True:
        attempts += 1
        # nasumični redoslijed tokena
        tokens = TOKENS[:]
        random.shuffle(tokens)

        # dodjeli
        for h in map_hexagons:
            h.number = None
        for k, i in enumerate(non_desert_idx):
            map_hexagons[i].number = tokens[k]

        if _numbers_constraints_ok(map_hexagons):
            return map_hexagons

        if attempts > 8000:
            attempts = 0  # reset pokušaja

def _numbers_constraints_ok(map_hexagons):
    # 1) 6 i 8 nisu susjedi; 2 i 12 nisu susjedi
    for i, h in enumerate(map_hexagons):
        if h.resource == 'Desert' or h.number is None:
            continue
        for j in NEIGHBORS_IDX[i]:
            hj = map_hexagons[j]
            if hj.resource == 'Desert' or hj.number is None:
                continue
            a, b = h.number, hj.number
            # zabrani susjede 6-8
            if (a in (6,8)) and (b in (6,8)):
                return False
            # zabrani susjede 2-12
            if {a,b} == {2,12}:
                return False

    # 2) “oba 8 na istom resursu” ⇒ “niti jedan 6 na tom resursu”
    #    “oba 6 na istom resursu” ⇒ “niti jedan 8 na tom resursu”
    count8 = defaultdict(int)
    count6 = defaultdict(int)
    for h in map_hexagons:
        if h.resource == 'Desert' or h.number is None:
            continue
        if h.number == 8:
            count8[h.resource] += 1
        if h.number == 6:
            count6[h.resource] += 1

    # ako neka resource ima oba 8
    bad_resources_8 = {r for r,c in count8.items() if c >= 2}
    if bad_resources_8:
        for h in map_hexagons:
            if h.resource in bad_resources_8 and h.number == 6:
                return False

    # ako neka resource ima oba 6
    bad_resources_6 = {r for r,c in count6.items() if c >= 2}
    if bad_resources_6:
        for h in map_hexagons:
            if h.resource in bad_resources_6 and h.number == 8:
                return False
            
    for h in map_hexagons:
        if h.coords == CENTER_HEX_COORD and h.number in (6, 8):
            return False

    return True

def get_vertex_pixel_from_key(vertex_key):
    xs, ys = [], []
    for (q, r, s) in vertex_key:
        x, y = cube_to_flat_top_pixel(q, r)
        xs.append(x); ys.append(y)
    return float(sum(xs)/len(xs)), float(sum(ys)/len(ys))

def get_vertex_coords_for_key(vertex_key):
    return list(vertex_key)