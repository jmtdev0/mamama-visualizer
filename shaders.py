"""GLSL programs: balls that change shape and skin, meshes, lighting and final picture."""

import numpy as np

# Skins of a ball. The numbers are used by the fragment shader.
SKINS = ("PLAIN", "BAND", "EYE", "NUMBER", "BASKET", "FOOTBALL", "TENNIS", "MELON", "BEACH", "POOL",
         "BAUBLE", "SMILE", "POPCORN", "YARN", "VOXEL", "MIRROR", "PLANET", "PIZZA", "PEARL", "LED",
         "WIRE", "MINT", "BOWLING", "COUNTDOWN", "BUBBLE", "PORTAL", "CHROME", "SMOKE")
SKIN = {name: i for i, name in enumerate(SKINS)}


def _directions():
    """Constant arrays: patches of a football, pepperoni, and windings of a ball of yarn."""
    g = (1 + 5 ** 0.5) / 2
    ico = [(0, a, b * g) for a in (1, -1) for b in (1, -1)]
    ico = np.array(ico + [(a, b * g, 0) for a in (1, -1) for b in (1, -1)]
                   + [(b * g, 0, a) for a in (1, -1) for b in (1, -1)], float)
    ico /= np.linalg.norm(ico, axis=1, keepdims=True)
    faces = []
    for i in range(12):
        for j in range(i):
            for k in range(j):
                if min(ico[i] @ ico[j], ico[j] @ ico[k], ico[i] @ ico[k]) > 0.4:
                    c = ico[i] + ico[j] + ico[k]
                    faces.append(c / np.linalg.norm(c))
    n = 26
    k = np.arange(n)
    y = 1 - 2 * (k + 0.5) / n
    a = k * 2.39996
    spread = np.stack([np.sqrt(1 - y * y) * np.cos(a), y, np.sqrt(1 - y * y) * np.sin(a)], axis=1)
    rng = np.random.default_rng(4)
    yarn = rng.normal(size=(14, 3))
    yarn /= np.linalg.norm(yarn, axis=1, keepdims=True)

    def array(name, v):
        items = ", ".join("vec3(%.5f, %.5f, %.5f)" % tuple(p) for p in v)
        return f"const vec3 {name}[{len(v)}] = vec3[]({items});\n"

    return array("ICO", ico) + array("PATCH", np.concatenate([ico, faces])) + array("SPREAD", spread) \
        + array("WIND", yarn)


COMMON = """
#version 430
const float PI = 3.14159265, TAU = 6.2831853;
uniform float time;
""" + "".join(f"const int {name} = {i};\n" for name, i in SKIN.items()) + _directions() + """
float hash(vec3 p) { p = fract(p * 0.1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
float noise(vec3 p) {
    vec3 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(mix(hash(i), hash(i + vec3(1, 0, 0)), f.x),
                   mix(hash(i + vec3(0, 1, 0)), hash(i + vec3(1, 1, 0)), f.x), f.y),
               mix(mix(hash(i + vec3(0, 0, 1)), hash(i + vec3(1, 0, 1)), f.x),
                   mix(hash(i + vec3(0, 1, 1)), hash(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}
float fbm(vec3 p) {
    float s = 0.0, a = 0.5;
    for (int i = 0; i < 4; i++) { s += a * noise(p); p = p * 2.03 + 7.1; a *= 0.5; }
    return s;
}
vec3 spin(vec4 q, vec3 v) { return v + 2.0 * cross(q.yzw, cross(q.yzw, v) + q.x * v); }
vec3 unspin(vec4 q, vec3 v) { return spin(vec4(q.x, -q.yzw), v); }
vec3 spectrum(float x) { return 0.5 + 0.5 * cos(TAU * (x + vec3(0.0, 0.33, 0.67))); }
float pnorm(vec3 a, float p) { return pow(dot(pow(a, vec3(p)), vec3(1.0)), 1.0 / p); }

// Distance from the centre to the surface of each shape along the unit direction d
float shapeRadius(int id, vec3 d, float seed) {
    vec3 a = abs(d) + 1e-5;
    if (id == 0) {                                          // star
        float axis = max(a.x, max(a.y, a.z)), diagonal = dot(a, vec3(0.57735));
        return 0.72 + 0.95 * pow(axis, 14.0) + 0.75 * pow(diagonal, 26.0);
    }
    if (id == 1) return 0.86 / pnorm(a, 9.0);               // cube
    if (id == 2) return 1.28 / pnorm(a, 1.12);              // octahedron
    if (id == 3) return 1.0 + 0.20 * sin(5.0 * d.x + time * 9.0 + seed)      // blob
                 + 0.20 * sin(5.0 * d.y - time * 11.0 + seed * 2.0) + 0.16 * sin(6.0 * d.z + time * 8.0);
    if (id == 4) {                                          // popcorn: a bunch of lumps
        float r = 0.55;
        for (int i = 0; i < 14; i++) {
            float w = 0.62 + 0.38 * fract(seed * 1.7 + float(i) * 0.618);
            r = max(r, 0.52 + 0.78 * w * sqrt(max(0.0, 1.0 - 4.2 * (1.0 - dot(d, WIND[i])))));
        }
        return r + 0.06 * noise(d * 9.0 + seed);
    }
    if (id == 5) {                                          // urchin
        float m = 0.0;
        for (int i = 0; i < 12; i++) m = max(m, dot(d, ICO[i]));
        return 0.70 + 1.15 * pow(m, 46.0);
    }
    if (id == 6) {                                          // gear
        float teeth = 0.13 * smoothstep(-0.35, 0.35, cos(9.0 * atan(d.y, d.x)));
        float rho = length(d.xy) / (0.92 + teeth), h = a.z / 0.42;
        return 1.0 / pow(pow(rho, 12.0) + pow(h, 12.0) + 1e-9, 1.0 / 12.0);
    }
    if (id == 7) {                                          // tetrahedron
        vec4 f = max(vec4(d.x + d.y + d.z, d.x - d.y - d.z, -d.x + d.y - d.z, -d.x - d.y + d.z) * 0.57735, 0.0);
        return 0.66 / pow(dot(pow(f + 1e-5, vec4(8.0)), vec4(1.0)), 0.125);
    }
    if (id == 8) {                                          // heart, facing z
        vec3 p = vec3(d.x, d.z, d.y);
        float A = p.x * p.x + 2.25 * p.y * p.y + p.z * p.z;
        float B = (p.x * p.x + 0.1125 * p.y * p.y) * p.z * p.z * p.z;
        float r = 1.45;
        for (int i = 0; i < 7; i++) {
            float g = A * r * r - 1.0, f = g * g * g - B * r * r * r * r * r;
            float slope = 6.0 * A * r * g * g - 5.0 * B * r * r * r * r;
            r = clamp(r - f / (slope + (slope < 0.0 ? -1e-4 : 1e-4)), 0.35, 1.5);
        }
        return 1.02 * r;
    }
    if (id == 9) return 1.0 + 0.24 * cos(6.0 * atan(d.y, d.x)) * (1.0 - d.z * d.z);    // flower
    return 1.0 / sqrt(d.x * d.x + d.y * d.y + d.z * d.z / 0.07);                        // disc
}
float radiusOf(vec3 d, vec4 shape, float seed) {
    float r = 1.0;
    if (shape.y > 0.004) r += clamp(shape.y * 1.25, 0.0, 1.15) * (shapeRadius(int(shape.x + 0.5), d, seed) - 1.0);
    if (shape.w > 0.004) r += clamp(shape.w, 0.0, 1.2) * (shapeRadius(int(shape.z + 0.5), d, seed) - 1.0);
    return max(r, 0.15);
}
"""

INSTANCE = """
in vec4 i_p0, i_p1, i_q0, i_q1;     // place at the start of the frame + radius, at its end + glow
in vec4 i_color, i_shape, i_skin, i_emit;    // rgb + seed; two shapes; skin, a, b, shade; rgb + pearl
uniform float part;                 // moment inside the frame
uniform mat4 view_proj;
"""

BALL_VS = COMMON + INSTANCE + """
in vec3 in_dir;
out vec3 v_dir, v_world;
flat out vec4 f_center, f_rot, f_color, f_shape, f_skin, f_emit;
void main() {
    vec3 center = mix(i_p0.xyz, i_p1.xyz, part);
    vec4 q = normalize(mix(i_q0, i_q1, part));
    v_dir = in_dir;
    v_world = center + spin(q, in_dir * i_p0.w * radiusOf(in_dir, i_shape, i_color.w));
    f_center = vec4(center, i_p1.w); f_rot = q; f_color = i_color; f_shape = i_shape; f_skin = i_skin; f_emit = i_emit;
    gl_Position = view_proj * vec4(v_world, 1.0);
}
"""

OUTPUTS = """
layout(location = 0) out vec4 o_albedo;      // rgb, how exposed it is
layout(location = 1) out vec4 o_normal;      // xyz, material: 0-1 gloss, 2 metal, 3 portal
layout(location = 2) out vec4 o_world;       // xyz, 1
layout(location = 3) out vec4 o_emit;        // rgb, pearl
uniform vec3 eye, cam_up, gaze;
uniform float grain;                         // changes with every sub-frame
void thin(float alpha) {                     // sub-frames average this into transparency
    if (hash(vec3(gl_FragCoord.xy, grain * 61.7)) > alpha) discard;
}
"""

BALL_FS = COMMON + OUTPUTS + """
in vec3 v_dir, v_world;
flat in vec4 f_center, f_rot, f_color, f_shape, f_skin, f_emit;
uniform sampler2D digits;
uniform float mouth;

vec2 football(vec3 d) {
    float best = -1.0, next = -1.0, who = 0.0;
    for (int i = 0; i < 32; i++) {
        float v = dot(d, PATCH[i]);
        if (v > best) { next = best; best = v; who = float(i); } else if (v > next) next = v;
    }
    return vec2(who, best - next);
}
float basketLine(vec3 d) { return min(min(abs(d.x), abs(d.y)), abs(abs(d.x) - 0.68)); }
float tennisLine(vec3 d) { return abs(d.x * d.x - d.y * d.y - 0.86 * d.z); }
vec2 yarn(vec3 d) {                                        // height of the strand, which winding
    float top = -9.0, who = 0.0, along = 0.0;
    for (int i = 0; i < 7; i++) {
        float a = dot(d, WIND[i]);
        float t = sin(3.4 * dot(d, WIND[13 - i]) + float(i) * 2.1 + f_color.w) - 0.8 * a * a;
        if (t > top) { top = t; who = float(i); along = a; }
    }
    float x = fract(along * 7.5 + 0.5) - 0.5;
    return vec2(sqrt(max(0.0, 1.0 - 3.9 * x * x)), who);
}
vec2 pepperoni(vec3 d) {
    float best = -1.0, who = 0.0;
    for (int i = 0; i < 26; i++) {
        float v = dot(d, SPREAD[i]);
        if (v > best) { best = v; who = float(i); }
    }
    return vec2(acos(clamp(best, -1.0, 1.0)), who);
}
vec2 crater(vec3 p) {                                      // distance to the nearest centre, its random number
    vec3 cell = floor(p); float best = 9.0, who = 0.0;
    for (int x = -1; x <= 1; x++) for (int y = -1; y <= 1; y++) for (int z = -1; z <= 1; z++) {
        vec3 c = cell + vec3(x, y, z);
        vec3 o = c + vec3(hash(c), hash(c + 17.0), hash(c + 43.0));
        float l = length(o - p);
        if (l < best) { best = l; who = hash(c + 71.0); }
    }
    return vec2(best, who);
}
bool embossed(int k) {
    return k == BASKET || k == FOOTBALL || k == YARN || k == PIZZA || k == PLANET;
}
float relief(vec3 d, int k) {
    if (k == BASKET) return -0.022 * (1.0 - smoothstep(0.012, 0.034, basketLine(d)));
    if (k == FOOTBALL) return -0.026 * (1.0 - smoothstep(0.0, 0.040, football(d).y));
    if (k == YARN) return 0.060 * yarn(d).x;
    if (k == PIZZA) { vec2 p = pepperoni(d);
        return 0.020 * (1.0 - smoothstep(0.205, 0.235, p.x)) + 0.018 * noise(d * 8.0); }
    if (k == PLANET && int(f_skin.y + 0.5) == 1) { vec2 c = crater(d * 2.6 + f_color.w * 9.0);
        return 0.055 * (smoothstep(0.10, 0.36, c.x) - 0.7 * smoothstep(0.34, 0.50, c.x)); }
    if (k == PLANET && int(f_skin.y + 0.5) == 3) return 0.05 * fbm(d * 4.0 + f_color.w);
    return 0.0;
}
vec3 surface(vec3 d, int k) { d = normalize(d); return d * (radiusOf(d, f_shape, f_color.w) + relief(d, k)); }

// Axes of a drawing on the ball: towards its target, up and right. own: 1 turns it to the target
void facing(float own, vec3 target, out vec3 g, out vec3 u, out vec3 r) {
    g = normalize(target - f_center.xyz);
    u = normalize(cam_up - g * dot(cam_up, g));
    if (own < 0.999) {
        g = normalize(mix(spin(f_rot, vec3(0, 0, 1)), g, own) + 1e-4);
        u = mix(spin(f_rot, vec3(0, 1, 0)), u, own);
        u = normalize(u - g * dot(u, g) + 1e-5);
    }
    r = cross(u, g);
}
float digit(vec2 p, float number) {                        // p in -1..1; from 100 on they are degrees
    if (max(abs(p.x), abs(p.y)) > 1.0) return 0.0;
    float n = clamp(floor(number + 0.5), 0.0, 209.0);
    vec2 cell = vec2(mod(n, 10.0), 20.0 - floor(n / 10.0));
    return texture(digits, (cell + p * 0.5 + 0.5) / vec2(10.0, 21.0)).r;
}

void main() {
    vec3 d = normalize(v_dir);
    int k = int(f_skin.x + 0.5);
    float seed = f_color.w;
    vec3 n = d;
    if (f_shape.y > 0.004 || f_shape.w > 0.004 || embossed(k)) {
        vec3 t = normalize(cross(d, abs(d.y) < 0.9 ? vec3(0, 1, 0) : vec3(1, 0, 0))), b = cross(d, t);
        const float e = 0.011;
        n = normalize(cross(surface(d + t * e, k) - surface(d - t * e, k), surface(d + b * e, k) - surface(d - b * e, k)));
        if (dot(n, d) < 0.0) n = -n;
    }
    vec3 dw = spin(f_rot, d), view = normalize(eye - v_world), c = f_color.rgb, e = vec3(0.0), g, u, r;
    float m = 0.9, pearl = f_emit.a;

    if (k == BAND) c = mix(vec3(0.85), c, smoothstep(0.17, 0.19, abs(d.y)));
    else if (k == EYE) {
        facing(1.0, gaze, g, u, r);
        float a = dot(dw, g), x = dot(dw, r), y = dot(dw, u);
        float lid = f_skin.y * 0.78 * sqrt(max(0.0, 1.0 - pow(x / 0.92, 2.0)));
        if (a > 0.0 && abs(y) < lid) {
            float w = acos(clamp(a, -1.0, 1.0)), iris = 0.52, pupil = iris * f_skin.z;
            c = mix(vec3(0.90, 0.89, 0.86), vec3(0.80, 0.33, 0.30), 0.55 * smoothstep(0.65, 1.2, w));
            if (w < iris) {
                float th = atan(y, x);
                float rays = noise(vec3(cos(th) * 11.0, sin(th) * 11.0, w * 5.0 + seed));
                c = spectrum(fract(seed * 0.37) * 0.8 + 0.05) * vec3(0.5, 0.6, 0.8) * (0.25 + 0.9 * rays);
                c = mix(c, vec3(0.01), smoothstep(iris - 0.09, iris, w));
                c = mix(vec3(0.002), c, smoothstep(pupil - 0.02, pupil + 0.02, w));
            }
            c *= mix(0.45, 1.0, smoothstep(0.0, 0.20, lid - y));
            c = mix(c, vec3(1.6), smoothstep(0.10, 0.07, length(vec2(x + 0.17, y - 0.20))));
            m = 1.0;
        } else if (a > 0.0) c *= mix(0.30, 1.0, smoothstep(0.0, 0.055, abs(y) - lid));
    }
    else if (k == NUMBER || k == POOL) {
        facing(f_skin.z, eye, g, u, r);
        float a = dot(dw, g), x = dot(dw, r), y = dot(dw, u);
        if (a < 0.0 && f_skin.z < 0.5) { x = -x; a = -a; }
        if (k == NUMBER && f_skin.z < 0.5) {               // bingo ball: the number on all six sides
            vec3 s = abs(d), g0, u0;
            if (s.z >= s.x && s.z >= s.y) { g0 = vec3(0, 0, sign(d.z)); u0 = vec3(0, 1, 0); }
            else if (s.x >= s.y) { g0 = vec3(sign(d.x), 0, 0); u0 = vec3(0, 0, 1); }
            else { g0 = vec3(0, sign(d.y), 0); u0 = vec3(1, 0, 0); }
            a = dot(d, g0); x = dot(d, cross(u0, g0)); y = dot(d, u0);
        }
        vec3 ink = vec3(0.012);
        if (k == POOL) {
            if (f_skin.y > 8.5) c = mix(vec3(0.86, 0.84, 0.76), c, smoothstep(0.58, 0.56, abs(y)));
            if (a > 0.88) c = vec3(0.90);
            c = mix(c, ink, digit(vec2(x, y) / 0.42, f_skin.y));
        } else {
            float ring = smoothstep(0.795, 0.805, a) - smoothstep(0.835, 0.845, a);
            vec3 hue = fract(seed * 3.1) < 0.33 ? vec3(0.70, 0.02, 0.03) : fract(seed * 3.1) < 0.66
                ? vec3(0.01, 0.10, 0.50) : vec3(0.01, 0.28, 0.07);
            c = mix(c, vec3(0.93), smoothstep(0.835, 0.845, a));
            c = mix(c, hue, ring);
            c = mix(c, ink, digit(vec2(x, y) / 0.50, f_skin.y));
        }
        m = 1.0;
    }
    else if (k == COUNTDOWN) {                             // red digits on a black ball
        facing(f_skin.z, eye, g, u, r);
        float a = dot(dw, g);
        c = vec3(0.012, 0.004, 0.005);
        if (a > 0.0) e += f_color.rgb * digit(vec2(dot(dw, r), dot(dw, u)) / 0.74, f_skin.y) * 2.6;
    }
    else if (k == BASKET) {
        c = vec3(0.78, 0.22, 0.035) * (0.80 + 0.35 * noise(d * 46.0));
        c = mix(vec3(0.012), c, smoothstep(0.014, 0.024, basketLine(d)));
        m = 0.35;
    }
    else if (k == FOOTBALL) {
        vec2 f = football(d);
        c = f.x < 11.5 ? vec3(0.015) : vec3(0.88);
        c *= mix(0.35, 1.0, smoothstep(0.004, 0.022, f.y));
        m = 0.7;
    }
    else if (k == TENNIS) {
        c = vec3(0.56, 0.80, 0.03) * (0.75 + 0.45 * noise(d * 38.0));
        c = mix(vec3(0.88), c, smoothstep(0.050, 0.075, tennisLine(d)));
        m = 0.08;
    }
    else if (k == MELON) {
        float s = sin(9.0 * atan(d.z, d.x) + 2.4 * fbm(d * 5.0 + seed) - 1.2);
        c = mix(vec3(0.010, 0.085, 0.015), vec3(0.16, 0.46, 0.07), smoothstep(-0.1, 0.45, s + 0.5 * noise(d * 16.0) - 0.25));
        m = 0.75;
    }
    else if (k == BEACH) {
        float s = floor(fract(atan(d.z, d.x) / TAU + 0.5) * 6.0);
        c = s == 1.0 ? vec3(0.90, 0.03, 0.04) : s == 3.0 ? vec3(0.02, 0.16, 0.85) : s == 5.0 ? vec3(1.0, 0.62, 0.0) : vec3(0.90);
        if (abs(d.y) > 0.955) c = vec3(0.90);
    }
    else if (k == BOWLING) {
        c *= 0.45 + 1.3 * smoothstep(0.35, 0.65, fbm(d * 3.0 + seed + 2.0 * fbm(d * 2.0)));
        facing(0.0, eye, g, u, r);
        vec2 p = vec2(dot(dw, r), dot(dw, u));
        if (dot(dw, g) > 0.0 && min(min(length(p - vec2(0.15, 0.18)), length(p - vec2(-0.15, 0.18))), length(p + vec2(0, 0.14))) < 0.095) {
            c = vec3(0.002); m = 0.0;
        }
    }
    else if (k == BAUBLE) {
        float y = d.y, band = smoothstep(0.30, 0.28, abs(y));
        float zig = abs(y - 0.16 * (abs(fract(atan(d.z, d.x) * 10.0 / TAU) - 0.5) * 4.0 - 1.0));
        c = mix(c, vec3(0.95, 0.93, 0.88), band * smoothstep(0.065, 0.045, zig));
        e += vec3(1.2, 1.0, 0.6) * band * step(0.975, hash(floor(d * 34.0) + floor(time * 10.0)));
        m = 2.0;
        if (y > 0.93) c = vec3(0.95, 0.62, 0.14);
    }
    else if (k == SMILE) {
        facing(1.0, eye, g, u, r);
        float a = dot(dw, g);
        vec2 p = vec2(dot(dw, r), dot(dw, u));
        if (a > 0.0) {
            float eyes = min(length((p - vec2(0.25, 0.24)) / vec2(0.085, 0.17)), length((p - vec2(-0.25, 0.24)) / vec2(0.085, 0.17)));
            float l = length(p - vec2(0.0, 0.06)), line = abs(l - 0.56);
            bool low = p.y < -0.10;
            float ink = step(eyes, 1.0);
            if (low && line < 0.042) ink = 1.0;
            float open = f_skin.y;
            if (low && l < 0.56 && l > 0.56 - 0.62 * open && p.y < -0.16) ink = 1.0;
            c = mix(c, vec3(0.006), ink);
            if (ink > 0.5 && low && open > 0.3 && length(p - vec2(0.0, -0.52)) < 0.17) c = vec3(0.75, 0.03, 0.06);
        }
    }
    else if (k == POPCORN) {
        float h = length(v_world - f_center.xyz);
        float f = noise(d * 5.0 + seed * 3.0);
        c = mix(vec3(0.95, 0.60, 0.13), vec3(0.97, 0.90, 0.70), smoothstep(0.30, 0.62, f));
        c = mix(vec3(0.24, 0.07, 0.01), c, smoothstep(0.16, 0.24, noise(d * 3.0 + seed * 7.0)));
        m = 0.12;
    }
    else if (k == YARN) {
        vec2 y = yarn(d);
        float fibre = 0.82 + 0.30 * noise(d * 60.0 + y.y * 9.0);
        c *= (0.28 + 0.80 * y.x) * fibre;
        e += f_color.rgb * 0.10 * pow(1.0 - max(dot(spin(f_rot, n), view), 0.0), 2.0);      // fuzz
        m = 0.0;
    }
    else if (k == VOXEL) {
        vec3 a = abs(d) / max(abs(d.x), max(abs(d.y), abs(d.z)));
        float second = a.x + a.y + a.z - 1.0 - min(a.x, min(a.y, a.z));
        float rim = smoothstep(0.80, 0.86, second);
        e += f_emit.rgb * rim * 1.5;
        c *= mix(1.0, 1.6, rim);
        m = 0.25;
    }
    else if (k == MIRROR) {
        const float rows = 13.0;
        float lat = asin(clamp(d.y, -1.0, 1.0)) / PI + 0.5, row = min(floor(lat * rows), rows - 1.0);
        float cl = ((row + 0.5) / rows - 0.5) * PI, cols = max(3.0, floor(cos(cl) * rows * 2.0));
        float lon = atan(d.z, d.x) / TAU + 0.5, col = floor(lon * cols), co = ((col + 0.5) / cols - 0.5) * TAU;
        vec3 tile = vec3(cos(cl) * cos(co), sin(cl), cos(cl) * sin(co));
        vec2 f = abs(vec2(fract(lon * cols), fract(lat * rows)) - 0.5);
        vec3 o = vec3(hash(vec3(row, col, seed)), hash(vec3(col, seed, row)), hash(vec3(seed, row, col))) - 0.5;
        n = normalize(tile + o * 0.12);
        c = mix(vec3(0.95), f_color.rgb, 0.45);
        m = 2.0;
        if (max(f.x, f.y) > 0.455) { c = vec3(0.02); m = 0.2; }
    }
    else if (k == PLANET) {
        int type = int(f_skin.y + 0.5);
        m = 0.15;
        if (type == 0) {                                   // gas giant
            float w = fbm(d * vec3(2.0, 7.0, 2.0) + seed);
            float lat = d.y + 0.10 * w;
            c *= 0.45 + 0.75 * (0.5 + 0.5 * sin(lat * 21.0 + seed)) + 0.3 * w;
            c = mix(c, vec3(0.95, 0.88, 0.75), 0.45 * smoothstep(0.2, 0.9, sin(lat * 9.0 + 2.0 * seed)));
            float spot = length((d - normalize(vec3(cos(seed), -0.35, sin(seed)))) * vec3(1.0, 1.9, 1.0));
            c = mix(vec3(0.75, 0.16, 0.05), c, smoothstep(0.20, 0.27, spot));
        } else if (type == 1) {                            // rock with craters
            c = mix(vec3(0.30, 0.27, 0.25), c, 0.35) * (0.5 + fbm(d * 7.0 + seed));
        } else if (type == 2) {                            // sea, land, ice and clouds
            float land = fbm(d * 2.6 + seed * 5.0);
            c = mix(vec3(0.005, 0.05, 0.28), vec3(0.01, 0.16, 0.42), smoothstep(0.35, 0.5, land));
            m = 0.8;
            if (land > 0.50) { c = mix(vec3(0.05, 0.26, 0.03), vec3(0.36, 0.24, 0.10), smoothstep(0.53, 0.66, land)); m = 0.1; }
            c = mix(c, vec3(0.92), smoothstep(0.76, 0.84, abs(d.y) + 0.15 * land));
            c = mix(c, vec3(0.95), smoothstep(0.50, 0.66, fbm(d * vec3(4.0, 6.0, 4.0) + seed + time * 0.06)));
        } else if (type == 3) {                            // lava
            float crack = abs(fbm(d * 2.0 + seed) - 0.47);
            c = vec3(0.035, 0.018, 0.016);
            e += vec3(3.4, 0.55, 0.03) * smoothstep(0.045, 0.0, crack) * (0.8 + 0.5 * f_center.w);
            m = 0.3;
        } else {                                           // ice
            float crack = abs(fbm(d * 3.4 + seed) - 0.48);
            c = mix(vec3(0.05, 0.28, 0.55), vec3(0.72, 0.90, 0.97), smoothstep(0.0, 0.05, crack));
            m = 0.9;
        }
        float rim = pow(1.0 - max(dot(dw, view), 0.0), 3.0);
        e += (type == 3 ? vec3(0.9, 0.2, 0.02) : mix(vec3(0.15, 0.45, 1.0), f_color.rgb, 0.4)) * rim * 0.45;
    }
    else if (k == PIZZA) {
        vec2 p = pepperoni(d);
        float spots = fbm(d * 5.5 + 3.0);
        c = mix(vec3(0.98, 0.58, 0.10), vec3(0.98, 0.78, 0.36), smoothstep(0.35, 0.6, spots));
        c = mix(c, vec3(0.72, 0.10, 0.02), smoothstep(0.56, 0.66, fbm(d * 4.0 + 11.0)));        // tomato
        c = mix(c, vec3(0.50, 0.20, 0.03), 0.8 * smoothstep(0.66, 0.74, noise(d * 13.0)));      // toasted
        m = 0.75;
        if (p.x < 0.22) {
            c = vec3(0.60, 0.045, 0.02) * (0.65 + 0.6 * noise(d * 26.0));
            c = mix(c, vec3(0.28, 0.015, 0.01), smoothstep(0.17, 0.215, p.x));
        } else {
            vec3 q = d * 3.7; vec2 leaf = crater(q + 5.0);
            if (leaf.y > 0.80 && leaf.x < 0.24) c = vec3(0.03, 0.26, 0.03) * (0.7 + 2.0 * leaf.x);
            else if (leaf.y < 0.13 && leaf.x < 0.20) c = leaf.x < 0.09 ? c * 0.8 : vec3(0.02, 0.015, 0.02);
        }
    }
    else if (k == PEARL) { m = 1.0; pearl = max(pearl, 0.8); }
    else if (k == LED) {
        c = vec3(0.010);
        e += f_color.rgb * pow(max(dot(dw, normalize(eye - f_center.xyz)), 0.0), 0.7);
        m = 0.9;
    }
    else if (k == WIRE) {
        vec2 q = vec2(atan(d.z, d.x) / TAU * 10.0, (asin(clamp(d.y, -1.0, 1.0)) / PI + 0.5) * 7.0);
        vec2 w = fwidth(q);
        if (w.x > 2.0) w.x = 0.05;
        vec2 f = abs(fract(q - 0.5) - 0.5);
        float line = max(smoothstep(0.05 + w.x, 0.05, f.x), smoothstep(0.05 + w.y, 0.05, f.y));
        c = vec3(0.008, 0.008, 0.02);
        e += f_color.rgb * line * (1.1 + 2.2 * f_center.w);
    }
    else if (k == MINT) {
        facing(f_skin.z, eye, g, u, r);
        vec2 p = vec2(dot(dw, r), dot(dw, u));
        float s = sin(5.0 * atan(p.y, p.x) + 5.2 * acos(clamp(abs(dot(dw, g)), 0.0, 1.0)) - time * 5.0);
        c = mix(vec3(0.92), c, smoothstep(-0.08, 0.08, s));
        m = 1.0;
    }
    else if (k == BUBBLE) {
        float rim = 1.0 - max(dot(spin(f_rot, n), view), 0.0);
        vec3 film = spectrum(1.1 * rim + 0.5 * noise(d * 2.2 + time * 0.5) + seed * 0.2);
        c = film * 0.35;
        e += film * (0.05 + 0.85 * pow(rim, 2.5)) + vec3(1.5) * smoothstep(0.965, 0.985, dot(dw, normalize(view + cam_up * 0.9)));
        m = 1.0;
#ifdef NEAR
        thin(0.16 + 0.80 * pow(rim, 1.8) + f_center.w);
#endif
    }
    else if (k == SMOKE) {
        c *= 0.78 + 0.22 * noise(d * 3.0 + seed);
        e += f_color.rgb * 0.16;
        m = 0.0;
#ifdef NEAR
        thin(f_skin.y * pow(max(dot(spin(f_rot, n), view), 0.0), 1.2));
#endif
    }
    else if (k == PORTAL) { m = 3.0; }
    else if (k == CHROME) { m = 2.0; }

#ifdef NEAR
    thin(smoothstep(0.35, 1.25, length(v_world - eye)));    // nothing may blind the camera
#endif
    vec3 N = spin(f_rot, n);
    e += c * f_center.w * (0.5 + 2.3 * pow(max(dot(N, view), 0.0), 1.3));
    if (k == NUMBER)                                        // coals: they glow from inside, and the ink stays dark
        e += f_emit.rgb * (0.02 + 1.9 * pow(max(dot(N, view), 0.0), 2.6)) * (c.r + c.g + c.b > 0.1 ? 1.0 : 0.03);
    else if (k != VOXEL) e += f_emit.rgb * (0.4 + 0.6 * max(dot(N, view), 0.0));
    if (pearl < 0.0) { c *= 1.0 + pearl; pearl = 0.0; }     // soot
    o_albedo = vec4(c, f_skin.w);
    o_normal = vec4(N, m);
    o_world = vec4(v_world, 1.0);
    o_emit = vec4(e, pearl);
}
"""

SHADOW_FS = "#version 430\nvoid main() {}\n"

MESH_VS = COMMON + INSTANCE + """
in vec3 in_pos, in_normal, in_color; in vec2 in_kind;       // kind: material, how much of the instance colour it takes
out vec3 v_world, v_normal, v_color; out float v_material, v_rho;
flat out vec4 f_center, f_skin;
void main() {
    vec4 q = normalize(mix(i_q0, i_q1, part));
    v_world = mix(i_p0.xyz, i_p1.xyz, part) + spin(q, in_pos * i_p0.w);
    v_normal = spin(q, in_normal);
    v_color = in_color * mix(vec3(1.0), i_color.rgb, in_kind.y);
    v_material = in_kind.x;
    v_rho = length(in_pos.xz);
    f_center = vec4(0.0, 0.0, 0.0, i_p1.w); f_skin = i_skin;
    gl_Position = view_proj * vec4(v_world, 1.0);
}
"""

MESH_FS = COMMON + OUTPUTS + """
in vec3 v_world, v_normal, v_color; in float v_material, v_rho;
flat in vec4 f_center, f_skin;
void main() {
    vec3 n = normalize(v_normal), c = v_color;
#ifdef RING
    float bands = noise(vec3(v_rho * 13.0, 0.0, 3.0)) * 0.7 + 0.3 * noise(vec3(v_rho * 41.0, 5.0, 0.0));
    thin((0.25 + 0.85 * bands) * smoothstep(1.45, 1.52, v_rho) * smoothstep(2.30, 2.20, v_rho));
    c *= 0.6 + 0.9 * bands;
    if (dot(n, eye - v_world) < 0.0) n = -n;
#else
    thin(smoothstep(0.25, 0.9, length(v_world - eye)));
#endif
    vec3 view = normalize(eye - v_world);
    o_albedo = vec4(c, f_skin.w);
    o_normal = vec4(n, v_material);
    o_world = vec4(v_world, 1.0);
    o_emit = vec4(c * f_center.w * (0.5 + 2.0 * max(dot(n, view), 0.0)), 0.0);
}
"""

QUAD_VS = """
#version 430
in vec2 in_pos; out vec2 uv;
void main() { uv = in_pos * 0.5 + 0.5; gl_Position = vec4(in_pos, 0.0, 1.0); }
"""

LIGHT_FS = COMMON + """
in vec2 uv; out vec4 color;
uniform sampler2D g_albedo, g_normal, g_world, g_emit, inside;
uniform sampler2DShadow shadow_map;
uniform mat4 view_proj, light_proj;
uniform vec2 penumbra;                                    // softness of the shadows on their map
uniform vec3 eye, cam_f, cam_r, cam_u, key_pos, key_color, ambient, fog;
uniform vec2 tan_fov;
uniform float key_range, grain, weight, fog_start, fog_length, disco, shadows, cover, opened;
uniform vec3 disco_pos, rim_color;
uniform vec3 portal;                                      // centre of the ball with a world (uv), its size
uniform int n_lights, style;
uniform vec4 l_pos[24]; uniform vec3 l_col[24];
uniform vec3 a_pos[3], a_col[3];

float rnd(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec3 surroundings(vec3 P, vec3 R) {                        // what glossy things reflect
    float up = dot(R, cam_u), side = dot(R, cam_r);
    float box = smoothstep(0.60, 0.72, up) * smoothstep(0.62, 0.50, abs(side));
    float strip = smoothstep(0.80, 0.87, abs(side)) * smoothstep(0.45, 0.25, abs(up));
    vec3 c = fog * 1.5 + key_color * (1.15 * box + 0.35 * strip);
    for (int i = 0; i < 3; i++) c += a_col[i] * 0.5 * pow(max(dot(R, normalize(a_pos[i] - P)), 0.0), 10.0);
    return c;
}
vec3 disco_dots(vec3 P) {                                  // spots thrown by the mirror ball
    vec3 d = normalize(P - disco_pos);
    float a = time * 0.9;
    d.xz = mat2(cos(a), -sin(a), sin(a), cos(a)) * d.xz;
    float lat = asin(clamp(d.y, -1.0, 1.0)) / PI + 0.5, rows = 15.0, row = floor(lat * rows);
    float cols = max(4.0, floor(cos(((row + 0.5) / rows - 0.5) * PI) * rows * 2.0));
    float lon = atan(d.z, d.x) / TAU + 0.5, col = floor(lon * cols);
    vec2 f = vec2(fract(lon * cols), fract(lat * rows)) - 0.5;
    float spot = smoothstep(0.34, 0.20, length(f * vec2(1.0, 0.85)));
    return (0.25 + spectrum(hash(vec3(row, col, 3.0)))) * spot * step(0.35, hash(vec3(col, row, 9.0)));
}
float edge(vec2 p, float pen) {                            // ink lines of the paper world
    vec4 a = texture(g_world, p);
    vec3 n = texture(g_normal, p).xyz;
    float e = 0.0;
    for (int i = 0; i < 4; i++) {
        vec2 o = (i < 2 ? vec2(i * 2 - 1, 0) : vec2(0, i * 2 - 5)) * pen * 1.7 / vec2(textureSize(g_world, 0));
        vec4 b = texture(g_world, p + o);
        float gap = abs(length(b.xyz - eye) - length(a.xyz - eye));
        e = max(e, max(smoothstep(0.10, 0.28, gap), smoothstep(0.55, 0.9, length(texture(g_normal, p + o).xyz - n))));
        if (b.w < 0.5) e = 1.0;
    }
    return e;
}
void main() {
    vec4 W = texture(g_world, uv);
    if (W.w < 0.5) { color = vec4((style == 1 ? vec3(0.80, 0.77, 0.70) : fog * 0.6) * weight, 1.0); return; }
    vec4 A = texture(g_albedo, uv), G = texture(g_normal, uv), E = texture(g_emit, uv);
    vec3 N = normalize(G.xyz), P = W.xyz, V = normalize(eye - P);
    float dist = length(eye - P), nv = max(dot(N, V), 0.0);
    bool metal = G.w > 1.5 && G.w < 2.5;

    if (G.w > 2.5) {                                       // a ball with another world inside
        // From afar the whole next world fits in the ball; it opens up to life size as it fills the view
        float zoom = max(1.0, 0.47 / portal.z);
        vec2 centre = mix(portal.xy, vec2(0.5), cover);
        vec2 at = 0.5 + (uv - centre) * zoom + vec2(dot(N, cam_r), dot(N, cam_u)) * 0.03 * (1.0 - cover);
        vec3 c = opened > 0.5 ? texture(inside, clamp(at, 0.001, 0.999)).rgb : rim_color * 0.35;
        float rim = pow(1.0 - nv, 3.0) * (1.0 - cover);
        c += rim_color * rim * 2.2 + (1.0 - cover) * 0.9 * pow(max(dot(N, normalize(normalize(key_pos - P) + V)), 0.0), 160.0);
        color = vec4(min(c, vec3(12.0)) * weight, 1.0);
        return;
    }

    // Ambient occlusion from the picture; the sub-frames average its noise out
    float occ = 0.0;
    for (int i = 0; i < 7; i++) {
        vec2 h = vec2(rnd(gl_FragCoord.xy + grain * 17.0 + i * 31.7), rnd(gl_FragCoord.yx + grain * 29.0 + i * 11.3));
        float z = 2.0 * h.x - 1.0, a = TAU * h.y;
        vec3 q = P + normalize(N * 1.02 + vec3(sqrt(1.0 - z * z) * vec2(cos(a), sin(a)), z)) * (0.05 + 0.60 * fract(h.x * 7.0 + i * 0.143));
        vec4 c = view_proj * vec4(q, 1.0);
        vec2 suv = c.xy / c.w * 0.5 + 0.5;
        if (c.w > 0.0 && all(lessThan(abs(suv - 0.5), vec2(0.5)))) {
            vec4 w = texture(g_world, suv);
            float gap = length(q - eye) - length(w.xyz - eye);
            if (w.w > 0.5 && gap > 0.02 && gap < 1.3) occ += 1.0;
        }
    }
    float ao = (1.0 - 0.85 * occ / 7.0) * mix(0.22, 1.0, A.a);

    vec3 to_key = key_pos - P;
    float dk = length(to_key);
    vec3 L = to_key / dk;
    float lit = 1.0;
    if (shadows > 0.5) {
        vec4 s4 = light_proj * vec4(P + N * 0.045, 1.0);
        vec3 s = s4.xyz / s4.w * 0.5 + 0.5;
        if (s4.w > 0.0 && all(lessThan(abs(s.xy - 0.5), vec2(0.498)))) {
            lit = 0.0;
            for (int i = 0; i < 4; i++) {
                float a = TAU * rnd(gl_FragCoord.xy + grain * 7.0 + i * 5.1);
                float rr = sqrt(rnd(gl_FragCoord.yx + grain * 3.0 + i * 9.7));
                lit += texture(shadow_map, vec3(s.xy + rr * penumbra * vec2(cos(a), sin(a)), s.z - 0.0006)) / 4.0;
            }
            vec2 rim = abs(s.xy - 0.5);                       // no hard end if something is still outside the map
            lit = mix(lit, 1.0, smoothstep(0.46, 0.498, max(rim.x, rim.y)));
        }
    }
    float fall = 1.0 / (1.0 + dk * dk / (key_range * key_range));
    vec3 key = key_color * fall * lit;

    if (style == 1) {                                      // ink and watercolour on paper
        float pen = float(textureSize(g_world, 0).y) / 720.0;                 // as thick at any size of the picture
        float line = edge(uv, pen);
        float shade = max(dot(N, L), 0.0) * (0.4 + 0.6 * lit);
        vec3 paper = vec3(0.80, 0.77, 0.70);
        vec3 c = mix(paper, A.rgb * 1.05 + 0.06, 0.92);
        vec2 px = gl_FragCoord.xy / pen;
        float hatch = smoothstep(0.62, 0.80, abs(fract((px.x + px.y) / 13.0 + 0.15 * noise(vec3(px / 60.0, floor(time * 12.0)))) - 0.5) * 2.0);
        c *= 1.0 - 0.55 * hatch * smoothstep(0.40, 0.10, shade);
        c = mix(c, vec3(0.015, 0.015, 0.03), line);
        c = mix(c, paper, 0.45 * smoothstep(20.0, 38.0, dist));
        color = vec4((c + E.rgb * 0.5) * weight, 1.0);
        return;
    }

    float gloss = metal ? 1.0 : clamp(G.w, 0.0, 1.0);
    float fresnel = 0.04 + 0.96 * pow(1.0 - nv, 5.0);
    vec3 H = normalize(L + V), R = reflect(-V, N);
    vec3 c = vec3(0.0), mirror = surroundings(P, R);
    if (metal) {
        mirror += 0.35 * fog + 0.30 * spectrum(dot(R, vec3(0.7, 1.1, 0.5)) + time * 0.15) * (0.3 + length(a_col[0]) * 0.25);
        c = A.rgb * (mirror * 1.15 * mix(0.35, 1.0, ao) + key * 0.35 * max(dot(N, L), 0.0) + ambient * 0.4 * ao);
    } else {
        float wrap = mix(max(dot(N, L), 0.0), max(0.0, (dot(N, L) + 0.35) / 1.35), 1.0 - gloss);
        c = A.rgb * (key * wrap + ambient * ao * mix(vec3(0.72, 0.64, 0.82), vec3(1.0), dot(N, cam_u) * 0.5 + 0.5));
        c += fresnel * gloss * ao * mirror * 1.4 + 0.035 * gloss * ao * mirror;
    }
    c += key * gloss * 1.5 * pow(max(dot(N, H), 0.0), mix(24.0, 230.0, gloss));
    if (E.a > 0.0) c += E.a * spectrum(1.5 * (1.0 - nv) + 0.25 * dot(N, vec3(0.6, 0.8, 0.2)) + time * 0.1)
                        * (0.12 + 0.75 * pow(1.0 - nv, 1.6)) * (ambient + key * 0.5) * ao * 1.5;

    for (int i = 0; i < 3; i++) {                          // coloured lights ahead in the tunnel
        vec3 to = a_pos[i] - P;
        float d2 = dot(to, to);
        vec3 l = to / sqrt(d2 + 1e-4);
        c += a_col[i] / (1.0 + d2 / 7.0) * ao * (A.rgb * max(0.0, (dot(N, l) + 0.2) / 1.2)
             + 0.4 * gloss * pow(max(dot(N, normalize(l + V)), 0.0), 60.0));
    }
    for (int i = 0; i < n_lights; i++) {                   // balls lit by a note
        vec3 to = l_pos[i].xyz - P;
        float d2 = dot(to, to);
        if (max(E.r, max(E.g, E.b)) > 0.02 && d2 < 3.4 * l_pos[i].w * l_pos[i].w) continue;
        vec3 l = to / sqrt(d2 + 1e-5);
        c += l_col[i] / (0.15 + d2) * smoothstep(30.0, 0.0, d2) * ao
             * (A.rgb * max(0.0, (dot(N, l) + 0.25) / 1.25) + 0.5 * fresnel * gloss
                + 0.35 * gloss * pow(max(dot(N, normalize(l + V)), 0.0), 90.0));
    }
    if (disco > 0.0) c += disco * disco_dots(P) * max(0.15, dot(N, normalize(disco_pos - P))) * (0.25 + A.rgb) * mix(0.4, 1.0, ao);
    c += E.rgb;
    if (any(isnan(c)) || any(isinf(c))) c = vec3(0.0);
    float f = 1.0 - exp(-pow(max(dist - fog_start, 0.0) / fog_length, 2.0));
    color = vec4(mix(clamp(c, 0.0, 12.0), fog, f) * weight, 1.0);
}
"""

COPY_FS = """
#version 430
in vec2 uv; out vec4 color;
uniform sampler2D tex; uniform vec2 texel; uniform int mode; uniform float gain;
void main() {
    vec3 c = vec3(0.0);
    for (int x = -1; x <= 1; x++) for (int y = -1; y <= 1; y++)
        c += texture(tex, uv + vec2(x, y) * texel * 1.3).rgb * (x == 0 ? 2.0 : 1.0) * (y == 0 ? 2.0 : 1.0) / 16.0;
    if (mode == 1) c *= smoothstep(0.8, 2.0, max(c.r, max(c.g, c.b)));
    color = vec4(c * gain, 1.0);
}
"""

FINAL_FS = """
#version 430
const float TAU = 6.2831853;
in vec2 uv; out vec4 color;
uniform sampler2D tex, glow, hud, zones;
uniform float hud_on;
uniform vec2 size;                                         // of the final picture, in pixels
uniform float fisheye, corner, split, rush, bloom, fade, hue, kaleido, kaleido_turn, block, levels, exposure, scan;
uniform float lines, pattern;                              // strokes that rush outwards, as in comics: strength, which ones
vec2 lens(vec2 q) {                                        // final picture to rendered picture
    float aspect = size.x / size.y;
    q *= (1.0 + fisheye * dot(q, q)) / (1.0 + fisheye * corner);
    return clamp(q / vec2(aspect, 1.0) * 0.5 + 0.5, 0.0005, 0.9995);
}
vec3 look(vec2 q, float lod) {
    vec3 c = textureLod(tex, lens(q), lod).rgb;
    if (rush > 0.001) {                                    // the picture streaks outwards on the kicks
        for (int i = 1; i < 7; i++) c += textureLod(tex, lens(q * (1.0 - rush * float(i) / 6.0)), lod).rgb;
        c /= 7.0;
    }
    return c + textureLod(glow, lens(q), 0.0).rgb * bloom;
}
vec3 tonemap(vec3 x) {                                     // keeps the hue of saturated colours
    float m = max(x.r, max(x.g, x.b)) + 1e-5;
    float k = m * (1.0 + m / 9.0) / (1.0 + m);
    return mix(x * (k / m) * 1.18, vec3(k), smoothstep(1.2, 9.0, m) * 0.55);
}
void main() {
    vec2 pixel = gl_FragCoord.xy;
    float lod = 0.0;
    if (block > 1.5) { pixel = (floor(pixel / block) + 0.5) * block; lod = log2(block * float(textureSize(tex, 0).y) / size.y); }
    vec2 q = (pixel / size * 2.0 - 1.0) * vec2(size.x / size.y, 1.0);
    vec2 whole = q;
    if (kaleido > 1.5) {
        float w = TAU / kaleido, a = atan(q.y, q.x) + kaleido_turn, r = length(q);
        a = abs(mod(a, w) - 0.5 * w);
        r *= min(1.0, 0.98 / (sqrt(corner) * sin(0.5 * w) + 1e-4));
        q = r * vec2(cos(a), sin(a));
    }
    float s = split * 0.010;
    vec3 c;
    if (s > 0.0002) c = vec3(look(q * (1.0 - s), lod).r, look(q, lod).g, look(q * (1.0 + s), lod).b);
    else c = look(q, lod);
    c *= (1.0 - 0.13 * dot(whole, whole)) * exposure * texture(zones, gl_FragCoord.xy / size).r;
    if (hue != 0.0) {
        float cs = cos(hue), sn = sin(hue);
        mat3 turn = mat3(0.299, 0.299, 0.299, 0.587, 0.587, 0.587, 0.114, 0.114, 0.114)
            + cs * mat3(0.701, -0.299, -0.300, -0.587, 0.413, -0.588, -0.114, -0.114, 0.886)
            + sn * mat3(0.168, -0.328, 1.250, 0.330, 0.035, -1.050, -0.497, 0.292, -0.203);
        c = max(turn * c, 0.0);
    }
    c = pow(clamp(tonemap(c), 0.0, 1.0), vec3(1.0 / 2.2));
    if (lines > 0.01) {
        float a = atan(whole.y, whole.x) / TAU * 150.0, far = length(whole * vec2(size.y / size.x, 1.0));
        vec3 h = fract(sin((mod(floor(a), 150.0) + 1.0) * vec3(12.9898, 78.233, 37.719) + pattern * 4.13) * 43758.5453);
        float start = mix(1.25, 0.62, lines) + 0.35 * h.y, wide = 0.46 * smoothstep(start, start + 0.9, far);
        float stroke = h.x < 0.5 ? smoothstep(wide, wide * 0.75, abs(fract(a) - 0.5)) * step(0.001, wide) : 0.0;
        c = mix(c, h.z < 0.5 ? vec3(0.08, 0.08, 0.11) : vec3(0.97, 0.95, 0.90), stroke);      // as much ink as paper
    }
    if (hud_on > 0.0) { vec4 h = texture(hud, pixel / size); c = mix(c, h.rgb, h.a * hud_on); }
    if (levels > 1.5) {                                    // few colours, with ordered dither
        ivec2 b = ivec2(mod(floor(gl_FragCoord.xy / max(block, 1.0)), 4.0));
        const float bayer[16] = float[](0., 8., 2., 10., 12., 4., 14., 6., 3., 11., 1., 9., 15., 7., 13., 5.);
        c = floor(c * levels + (bayer[b.x + 4 * b.y] + 0.5) / 16.0) / levels;
        vec2 f = fract(gl_FragCoord.xy / max(block, 1.0));
        c *= 1.0 - scan * smoothstep(0.75, 1.0, max(f.x, f.y));
    }
    float g = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5);
    color = vec4(clamp(c, 0.0, 1.0) * fade + (g - 0.5) / 255.0, 1.0);
}
"""
