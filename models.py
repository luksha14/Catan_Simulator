class Hexagon:
    def __init__(self, resource, number, coords):
        self.resource = resource
        self.number = number
        self.coords = coords
    
    def __repr__(self):
        return f"Hexagon(resource='{self.resource}', number={self.number}, coords={self.coords})"


class Vertex:
    def __init__(self, neighbors_hexagons=None):
        if neighbors_hexagons is None:
            self.neighbors_hexagons = set() 
        else:
            self.neighbors_hexagons = set(neighbors_hexagons)
        self.is_occupied = False
        

class Harbor:
    def __init__(self, type_, pos, angle_deg, anchor, endpoints):
        self.type = type_
        self.pos = pos
        self.angle_deg = angle_deg
        self.anchor = anchor
        self.endpoints = endpoints

    # def __repr__(self):
    #     return f"Harbor(type={self.type}, pos={self.pos}, angle={self.angle_deg}, anchor={self.anchor})"
