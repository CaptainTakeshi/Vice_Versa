"""Shared locked-area footprint checks for the Tampa Bay build."""
import math

# World transform used by build_data.py (metres).
WX0, WY0 = 2401.38, -2670.80
INV = 0.7071067811865476


def rect_hits_aabb(cx, cy, w, d, yaw_deg, box):
    """True when a rotated rectangle overlaps an axis-aligned box."""
    hw, hd = abs(w) * 0.5, abs(d) * 0.5
    a = math.radians(yaw_deg)
    ux, uy = math.cos(a), math.sin(a)
    vx, vy = -math.sin(a), math.cos(a)
    bcx, bcy = (box[0] + box[2]) * 0.5, (box[1] + box[3]) * 0.5
    bhx, bhy = (box[2] - box[0]) * 0.5, (box[3] - box[1]) * 0.5
    for ax, ay in ((ux, uy), (vx, vy), (1.0, 0.0), (0.0, 1.0)):
        r = hw * abs(ux * ax + uy * ay) + hd * abs(vx * ax + vy * ay)
        b = bhx * abs(ax) + bhy * abs(ay)
        dist = abs((cx - bcx) * ax + (cy - bcy) * ay)
        if dist > r + b:
            return False
    return True


def inst_hits_locks(inst, ap, leg):
    """Check one [world_cm_x, world_cm_y, z, yaw, sx, sy, sz] instance."""
    wx, wy, _, yaw, sx, sy, _ = inst
    cx, cy = wx * 0.01, wy * 0.01
    s = (cx - WX0) / INV
    t = (cy - WY0) / INV
    lx, ly = (s + t) * 0.5, (s - t) * 0.5
    # w2() reflects the rotation by 45 deg (local x maps to world +45 deg),
    # so a world yaw becomes (45 - yaw) in AP-local coordinates.
    if rect_hits_aabb(lx, ly, sx, sy, 45.0 - yaw, ap):
        return True
    return rect_hits_aabb(cx, cy, sx, sy, yaw, leg)


def filter_layers(layers, ap, leg):
    """Remove every instance whose footprint touches either locked box."""
    removed = 0
    by_group = {}
    for key in list(layers):
        arr = layers[key]
        keep = [v for v in arr if not inst_hits_locks(v, ap, leg)]
        n = len(arr) - len(keep)
        if n:
            group = key[0] if isinstance(key, tuple) else str(key).split('_')[1]
            by_group[group] = by_group.get(group, 0) + n
            removed += n
            layers[key] = keep
    return removed, by_group
