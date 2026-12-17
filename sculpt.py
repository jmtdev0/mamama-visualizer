"""Tools to sculpt meshes with signed distance fields, and rotation matrices."""

import numpy as np

PLASTIC, MATTE, METAL = 0.9, 0.15, 2.0


def ellipsoid(p, centre, radii, tilt=0.0):
    """Distance to an ellipsoid, optionally tilted around the x axis (radians)."""
    q = p - np.asarray(centre)
    if tilt:
        c, s = np.cos(tilt), np.sin(tilt)
        q = np.stack([q[..., 0], c * q[..., 1] + s * q[..., 2], -s * q[..., 1] + c * q[..., 2]], axis=-1)
    r = np.asarray(radii)
    k0 = np.linalg.norm(q / r, axis=-1)
    k1 = np.linalg.norm(q / r ** 2, axis=-1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-9)


def capsule(p, a, b, ra, rb):
    a, b = np.asarray(a, float), np.asarray(b, float)
    h = np.clip(((p - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)
    return np.linalg.norm(p - a - h[..., None] * (b - a), axis=-1) - (ra + (rb - ra) * h)


def blend(a, b, k):
    """Smooth union."""
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def carve(a, b, k):
    """Smooth intersection."""
    return -blend(-a, -b, k)


def march(parts, low, high, step):
    """Triangles of the union of parts: [(distance function, colour, material, tint)]."""
    from skimage import measure

    axes = [np.arange(a, b + step, step) for a, b in zip(low, high)]
    grid = np.stack(np.meshgrid(*axes, indexing="ij"), axis=-1)
    functions = [p[0] for p in parts]
    field = np.min([f(grid) for f in functions], axis=0)
    vertices, faces, _, _ = measure.marching_cubes(field, 0.0, spacing=(step,) * 3)
    vertices = vertices + np.asarray(low)

    def distance(p):
        return np.min([f(p) for f in functions], axis=0)

    e = step * 0.5
    normal = np.stack([distance(vertices + o) - distance(vertices - o) for o in np.eye(3) * e], axis=1)
    normal /= np.linalg.norm(normal, axis=1, keepdims=True) + 1e-9
    owner = np.argmin([f(vertices) for f in functions], axis=0)
    colour = np.empty((len(vertices), 3))
    for k, part in enumerate(parts):                      # a colour, or a function that paints the surface
        mine = owner == k
        colour[mine] = part[1](vertices[mine]) if callable(part[1]) else part[1]
    material = np.array([p[2] for p in parts])[owner]
    tint = np.array([p[3] for p in parts])[owner]
    # Triangles must face outwards
    a, b, c = (vertices[faces[:, i]] for i in range(3))
    flip = (np.cross(b - a, c - a) * normal[faces[:, 0]]).sum(1) < 0
    faces[flip] = faces[flip][:, ::-1]
    data = np.column_stack([vertices, normal, colour, material, tint]).astype("f4")
    return data, faces.astype("i4")


def frame(forward, up):
    """Rotation matrix whose columns are the x, y and z axes of a mesh."""
    z = np.asarray(forward, float) / np.linalg.norm(forward)
    y = np.asarray(up, float) - z * (np.asarray(up, float) @ z)
    y /= np.linalg.norm(y) + 1e-9
    return np.stack([np.cross(y, z), y, z], axis=1)


def turn(axis, angle):
    """Rotation matrix around a coordinate axis (0, 1 or 2)."""
    c, s = np.cos(angle), np.sin(angle)
    m = np.eye(3)
    i, j = (axis + 1) % 3, (axis + 2) % 3
    m[i, i] = m[j, j] = c
    m[i, j], m[j, i] = -s, s
    return m
