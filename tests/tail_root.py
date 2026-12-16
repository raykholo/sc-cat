"""Mask-derived tail/body contacts and their lean/grow destination coordinates."""


def contacts(mask, atlas_width, layout, n, atlas, root_only=True):
    width, height = layout['cell_px']
    ox = n % layout['columns'] * width
    oy = n // layout['columns'] * height

    def region(x, y):
        if not (0 <= x < width and 0 <= y < height):
            return None
        i = ((oy+y)*atlas_width+ox+x)*4
        return mask[i+1] & 3 if mask[i] else None

    joins = []
    for y in range(height):
        for x in range(width):
            if region(x, y) != 3:
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                # The painted regions meet across the ink of their shared outline.
                for distance in range(1, 9):
                    xx, yy = x+dx*distance, y+dy*distance
                    if not (0 <= xx < width and 0 <= yy < height):
                        break
                    i = ((oy+yy)*atlas_width+ox+xx)*4
                    if atlas[i+3] < 128:
                        break
                    owner = region(xx, yy)
                    if owner == 1:
                        joins.append((x, y, xx, yy))
                    if owner is not None:
                        break
    # The rear end of the contact is the root. Further forward the tail lies
    # across the belly and paws; those joins belong to the tail-sliver tests.
    if not root_only:
        return joins
    rear = min((min(x, xx) for x, y, xx, yy in joins), default=0)
    return [j for j in joins if max(j[0], j[2]) <= rear+12]



def destination(p, x, y, width, height, amount, bounds):
    # Invert the shared body/tail map rather than assuming the root stays put.
    lo, hi = 0., float(width-1)
    for _ in range(24):
        mid = (lo+hi)/2
        sx, _ = p.chonk_source(mid, y, width, height, None, amount, bounds=bounds)
        if sx < x:
            lo = mid
        else:
            hi = mid
    dx = (lo+hi)/2
    lo, hi = 0., float(height-1)
    for _ in range(24):
        mid = (lo+hi)/2
        _, sy = p.chonk_source(dx, mid, width, height, None, amount, bounds=bounds)
        if sy < y:
            lo = mid
        else:
            hi = mid
    return round(dx), round((lo+hi)/2)


def join_pixels(p, joins, width, height, amount, bounds):
    points = set()
    for x, y, xx, yy in joins:
        a, b = destination(p, x, y, width, height, amount, bounds), destination(p, xx, yy, width, height, amount, bounds)
        steps = max(abs(a[0]-b[0]), abs(a[1]-b[1]), 1)
        for t in range(steps+1):
            points.add((round(a[0]+(b[0]-a[0])*t/steps), round(a[1]+(b[1]-a[1])*t/steps)))
    return points
