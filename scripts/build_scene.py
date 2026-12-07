"""
Newton's Cenotaph (Étienne-Louis Boullée, 1784) - to-scale Blender model.

Run:
  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
      -P scripts/build_scene.py

Units: metres. Origin: sphere axis at natural ground level (z = 0).
Front of the monument (main stair, entrance tunnel) faces -Y.
All dimensions come from the BnF drawings (plan, elevation, section),
scaled so the sphere is 150 m in diameter. See docs/README.md.
"""
import bpy, bmesh, math, random, json, os, mathutils
from mathutils import Vector, Matrix

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
random.seed(1784)

# ---------------------------------------------------------------- dimensions
D = dict(
    sphere_R=75.0,            # outer radius of the sphere (Ø150 m)
    shell_inner_R=67.0,       # inner radius (section drawing: shell ≈ 8 m)
    sphere_cz=73.5,           # centre height above natural ground
    platform_R=157.5, platform_top=5.5,
    drum_R=118.9, drum_wall_top=43.0, drum_frieze_R=119.3,
    drum_dentil_R=120.2, drum_corona_R=121.0, drum_top=46.5,
    tier_R=82.0, tier_wall_top=62.6, tier_cornice_R=83.2, tier_top=64.0,
    stair_half_w=21.0, stair_inner_y=-139.0, stair_rise=0.06, stair_steps=92,
    tunnel_half_w=7.0, tunnel_spring=6.5,      # the arch at the sphere's foot, now a sealed door
    passage_half_w=2.2, passage_h=3.9, passage_z=5.52,   # section: 3.9 high, level with the terrace
    floor_top=14.0, mound_top=18.6,             # the raised floor, and the stepped dais the sarcophagus stands on
    dais_base_half=15.0, dais_top_half=7.5, dais_steps=20,   # the interior sheet's trapezoid, read as a square stepped dais
    tomb_focus=19.0,                            # where every bore points: the light of the whole vault gathers here
    people_scale=3.0,                           # figures drawn this much smaller, so the site reads 450 m
    v_bottom_half=39.5, v_top_half=10.3,        # front stair block: half-widths, base and top
    stair_block_y=-87.0, stair_block_back=-70.0,  # its front face, and its back, buried in the shell
    cone_r_back=72.0, cone_r_front=80.0,        # drum front cut (cone on Y axis)
    core_R=104.0,                               # the plain cylinder the cut exposes: the sphere never shows below the bridge
    tree_spacing_note="about 3 m along each row, rows paired and staggered",
)
# Ten rows of cypress, measured from the plan (radius m, angular pitch rad,
# half-angle of the front gap in degrees, ground z, phase offset).
ROWS = []
def _band(r1, r2, pitch, gap, z):
    ROWS.append(dict(r=r1, pitch=pitch, gap=gap, z=z, phase=0.0))
    ROWS.append(dict(r=r2, pitch=pitch, gap=gap, z=z, phase=0.5))
_band(78.6, 80.9, 0.0405, None, D["tier_top"])           # upper tier
_band(101.2, 103.5, 0.0276, 23.0, D["drum_top"])         # drum, inner band
_band(108.7, 111.4, 0.0279, 23.0, D["drum_top"])         # drum, outer band
_band(139.2, 141.8, 0.0207, 24.0, D["platform_top"])     # ground terrace, inner
_band(147.0, 149.7, 0.0207, 24.0, D["platform_top"])     # ground terrace, outer

# ------------------------------------------------------------------- helpers
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def coll(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    return c

def link(obj, c):
    for uc in obj.users_collection:
        uc.objects.unlink(obj)
    c.objects.link(obj)
    return obj

def mesh_obj(name, bm, c, mat=None, smooth=False):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    if smooth:
        me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    c.objects.link(ob)
    if mat:
        me.materials.append(mat)
    return ob

def annulus(r_in, r_out, z0, z1, seg=360):
    """Closed ring solid. r_in = 0 gives a solid disc."""
    bm = bmesh.new()
    def circ(r, z):
        if r <= 0:
            return [bm.verts.new((0, 0, z))]
        return [bm.verts.new((r * math.cos(2 * math.pi * i / seg),
                              r * math.sin(2 * math.pi * i / seg), z)) for i in range(seg)]
    if r_in <= 0:
        ob, ot = circ(r_out, z0), circ(r_out, z1)
        bm.faces.new(list(reversed(ob))); bm.faces.new(ot)
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((ob[i], ob[j], ot[j], ot[i]))
    else:
        ob, ot, ib, it = circ(r_out, z0), circ(r_out, z1), circ(r_in, z0), circ(r_in, z1)
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((ob[i], ob[j], ot[j], ot[i]))      # outer wall
            bm.faces.new((ib[j], ib[i], it[i], it[j]))      # inner wall
            bm.faces.new((ot[i], ot[j], it[j], it[i]))      # top
            bm.faces.new((ob[j], ob[i], ib[i], ib[j]))      # bottom
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

def box(x0, x1, y0, y1, z0, z1, bm=None):
    bm = bm or bmesh.new()
    v = [bm.verts.new(p) for p in [(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),
                                   (x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]]
    for f in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
        bm.faces.new([v[i] for i in f])
    return bm

def prism_y(profile, y0, y1):
    """Closed solid: an (x, z) polygon extruded along Y."""
    bm = bmesh.new()
    f = [bm.verts.new((x, y1, z)) for x, z in profile]
    bk = [bm.verts.new((x, y0, z)) for x, z in profile]
    bm.faces.new(f); bm.faces.new(list(reversed(bk)))
    n = len(profile)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((f[i], bk[i], bk[j], f[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

def passage(points, step=3.5):
    """Closed arched passage through (x, y, floor z, half width, height) points, its sides square to
    the whole run. Rings every few metres give the baked light enough vertices to land on."""
    a, b = Vector(points[0][:2]), Vector(points[-1][:2])
    side = Vector((-(b - a).y, (b - a).x)).normalized()
    fine = []
    for p0, p1 in zip(points, points[1:]):
        n = max(1, int((Vector(p1[:3]) - Vector(p0[:3])).length / step))
        fine += [tuple(u + (v - u) * k / n for u, v in zip(p0, p1)) for k in range(n)]
    fine.append(points[-1])
    bm = bmesh.new()
    rings = []
    for x, y, z, w, h in fine:
        spring = h - w * 0.55
        profile = [(-w, 0), (w, 0)] + [(w * math.cos(math.pi * k / 16), spring + w * 0.55 * math.sin(math.pi * k / 16)) for k in range(17)]
        rings.append([bm.verts.new((x + side.x * u, y + side.y * u, z + v)) for u, v in profile])
    bm.faces.new(rings[0]); bm.faces.new(list(reversed(rings[-1])))
    n = len(rings[0])
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((r0[i], r1[i], r1[j], r0[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

RISE_FOOT, RISE_HEAD = 18.0, 3.0   # where the passages start to climb, and where they arrive under the tomb
RISE_H = 2.8                  # the height cut over each flight where it rises into the crypt, short of the crypt's ceiling
ARM, ARM_END, CRYPT_H = 4.0, 8.4, 2.9   # the crypt under the tomb, a cross: half the width of its arms, how far they reach, its height
LANDING = 6.4                 # from here to the arm's end its floor is whole again, over the flight: the landing before the doorway
DOOR_W, DOOR_H = 1.2, 2.9     # the doorway out through each face of the dais: half its width, and its height
ROOF = 0.32                   # the stone left between a flight and the floor it passes under
RISE_ROOFED = 9.6             # from here in, the flight's vault is held down under that floor

def rise_z(r):
    """The height of a flight's slope at a distance r from the axis."""
    return D["floor_top"] - (r - RISE_HEAD) * (D["floor_top"] - D["passage_z"]) / (RISE_FOOT - RISE_HEAD)

def passages():
    """The plan (sheet 01) dots a passage along each of the four axes, and the section (sheet 04) has
    them run level in from the drum's wall, then climb at about 30° under the dais to its middle. So
    there are four: the front one from the elevation's arch, and one each from the east, the west and
    the back of the drum. Each flight comes up through the floor of a cross-shaped crypt beneath the
    sarcophagus, and each arm of the cross goes on, over its flight, to a doorway in that face of the
    dais, as the interior view (sheet 06) draws it: four passages in, four doorways out."""
    z, w, h, ft = D["passage_z"], D["passage_half_w"], D["passage_h"], D["floor_top"]
    tw, top = D["tunnel_half_w"], D["tunnel_spring"] + D["tunnel_half_w"] - z
    under = lambda r: ft - ROOF - rise_z(r)                   # the height left for the flight beneath the crypt's floor
    climb = lambda ax, ay: [(ax * r, ay * r, zz, w, hh) for r, zz, hh in (
        (RISE_FOOT, z, h), (RISE_ROOFED, rise_z(RISE_ROOFED), under(RISE_ROOFED)), (LANDING, rise_z(LANDING), under(LANDING)),
        (LANDING - 0.02, rise_z(LANDING - 0.02), RISE_H), (RISE_HEAD, ft, RISE_H), (RISE_HEAD - 0.6, ft, RISE_H))]
    legs = [[(0, -110.0, z, tw, top), (0, -96.0, z, tw, top), (0, -95.8, z, w, h)] + climb(0, -1)]
    for ax, ay in ((1, 0), (-1, 0), (0, 1)):
        legs.append([(ax * 123.0, ay * 123.0, z, w + 1.2, h + 1.7), (ax * 116.0, ay * 116.0, z, w, h)] + climb(ax, ay))
    return legs

def passage_stairs():
    """Steps for the four flights up under the dais, laid over the cut slope: each tread's far edge
    sits on the slope, so the slope stays hidden beneath them."""
    z, ft, w = D["passage_z"], D["floor_top"], D["passage_half_w"]
    n = int(round((ft - z) / 0.2))
    rise, run = (ft - z) / n, (RISE_FOOT - RISE_HEAD) / n
    bm = bmesh.new()
    for ax, ay in ((1, 0), (-1, 0), (0, -1), (0, 1)):
        for k in range(n):
            r0 = RISE_FOOT - k * run
            a0, a1 = sorted((r0, r0 - run))
            if ax:
                box(ax * a0 if ax > 0 else -a1, ax * a1 if ax > 0 else -a0, -w + 0.01, w - 0.01, z - 0.3, z + (k + 1) * rise, bm)
            else:
                box(-w + 0.01, w - 0.01, ay * a0 if ay > 0 else -a1, ay * a1 if ay > 0 else -a0, z - 0.3, z + (k + 1) * rise, bm)
    return bm

def turned(q, quarter):
    """A box's (x0, x1, y0, y1) turned by quarter turns about the axis."""
    x0, x1, y0, y1 = q
    for _ in range(quarter % 4):
        x0, x1, y0, y1 = -y1, -y0, x0, x1
    return x0, x1, y0, y1

def crypt_parapets():
    """A low wall round three sides of each flight's well in the crypt's floor: along both its
    sides, and across the edge of the landing."""
    w, ft, bm = D["passage_half_w"], D["floor_top"], bmesh.new()
    for quarter in range(4):
        for q in ((w, w + 0.18, RISE_HEAD, LANDING + 0.18), (-w - 0.18, -w, RISE_HEAD, LANDING + 0.18), (-w, w, LANDING, LANDING + 0.18)):
            x0, x1, y0, y1 = turned(q, quarter)
            box(x0, x1, y0, y1, ft - 0.02, ft + 0.34, bm)            # a metre high at the visitors' scale
    return bm

def passage_lamps():
    """Oil lamps on the passage walls, every 12 units, in pairs facing across."""
    lamps = []
    for leg in passages():
        for p0, p1 in zip(leg, leg[1:]):
            a, b = Vector(p0[:3]), Vector(p1[:3])
            run = b - a
            n = int(run.length / 12)
            if p0[3] != D["passage_half_w"] or n < 1:
                continue
            side = Vector((-run.y, run.x, 0)).normalized()
            for k in range(n):
                q = a + run * ((k + 0.5) / n)
                for s in (1.9, -1.9):
                    lamps.append(tuple(q + side * s + Vector((0, 0, 2.5))))
    for quarter in range(4):                                          # and in the crypt, either side of each doorway out, and on the piers between its arms
        for x, y in ((2.75, ARM_END - 0.3), (-2.75, ARM_END - 0.3), (ARM - 0.3, 5.6), (0.3 - ARM, 5.6)):
            for _ in range(quarter):
                x, y = -y, x
            lamps.append((x, y, D["floor_top"] + 2.1))
    return lamps

def star_holes():
    """The vault's openings: the sky over Woolsthorpe at Newton's birth (docs/birth_sky.json), each
    star at its true place as seen from the middle of the sphere, its opening sized by brightness.
    South lies over the front of the monument."""
    sky = json.load(open(os.path.join(ROOT, "docs", "birth_sky.json")))
    moon = next(b for b in sky["bodies"] if b["name"] == "Moon")
    holes = [(Vector(moon["d"]).normalized(), 1.2)]
    up = [{"d": b["d"], "mag": b["mag"]} for b in sky["bodies"] if b["name"] != "Moon" and b["alt"] > 2]
    for st in sorted(sky["stars"] + up, key=lambda x: x["mag"]):
        v = Vector(st["d"]).normalized()
        r = max(0.1, min(0.42, 0.36 * 10 ** (-0.1 * st["mag"])))
        if all(v.dot(d) < math.cos((bore_flare(r) + bore_flare(q) + 0.1) / 67.0) for d, q in holes):
            holes.append((v, r))
    return holes

def bore_flare(r):
    """Radius of a bore where it opens into the void: all but straight, so it works as a light pipe."""
    return r * 1.35 + 0.05

def bore_target(d):
    """Every bore points at the sarcophagus: all the light in the sphere gathers on Newton, and from
    the tomb the sky shows through every star."""
    return Vector((0, 0, D["tomb_focus"]))

def bore_mouth(r):
    """Radius of a bore where it leaves the sphere: a pinhole, so the stone reads whole from outside.
    Must match outerRadius in web/tools/taper_bores.mjs, which made the same cut in the page's mesh."""
    return max(0.035, 0.28 * r)

def hole_cutter():
    """Cones through the 8 m shell, all aimed at the sarcophagus: as wide as ever where they open
    into the void, narrowing to a pinhole on the outside."""
    bm = bmesh.new()
    for d, r in star_holes():
        q = Vector((0, 0, D["sphere_cz"])) + d * D["shell_inner_R"]
        axis = (q - bore_target(d)).normalized()
        t = axis.orthogonal().normalized(); u = axis.cross(t)
        b_ = (d * D["shell_inner_R"]).dot(axis)
        h_out = -b_ + math.sqrt(b_ * b_ + D["sphere_R"] ** 2 - D["shell_inner_R"] ** 2)   # where the axis leaves the sphere
        wide = bore_flare(r) * 1.04
        w0 = wide + (r - wide) * 1.5 / 15.5               # the radius at the vault, as the straight bores had it
        slope = (bore_mouth(r) - w0) / h_out
        rings = [[bm.verts.new(q + axis * h + (t * math.cos(a) + u * math.sin(a)) * max(w0 + slope * h, 0.004)) for a in (2 * math.pi * k / 12 for k in range(12))]
                 for h in (-1.5, h_out + 0.5)]
        bm.faces.new(rings[0]); bm.faces.new(list(reversed(rings[-1])))
        for i in range(12):
            j = (i + 1) % 12
            bm.faces.new((rings[0][i], rings[1][i], rings[1][j], rings[0][j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

def uv_sphere(R, cz, seg=256, rings=128, bm=None):
    bm = bm or bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=R,
                              matrix=Matrix.Translation((0, 0, cz)))
    return bm

def boolean(target, cutter, op="DIFFERENCE", solver="EXACT"):
    m = target.modifiers.new("bool", "BOOLEAN")
    m.operation = op
    m.object = cutter
    try:
        m.solver = solver
    except TypeError:
        m.solver = "MANIFOLD"
    bpy.context.view_layer.objects.active = target
    with bpy.context.temp_override(object=target, active_object=target):
        bpy.ops.object.modifier_apply(modifier=m.name)

def temp_obj(name, bm):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob

def kill(ob):
    me = ob.data
    bpy.data.objects.remove(ob, do_unlink=True)
    if me and me.users == 0:
        bpy.data.meshes.remove(me)

# ----------------------------------------------------------------- materials
def node_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    return m, nt, bsdf, out

def inp(node, *names):
    for n in names:
        if n in node.inputs:
            return node.inputs[n]
    raise KeyError(names)

def ramp(nt, stops):
    r = nt.nodes.new("ShaderNodeValToRGB")
    el = r.color_ramp.elements
    el[0].position, el[0].color = stops[0]
    el[1].position, el[1].color = stops[-1]
    for p, c in stops[1:-1]:
        e = el.new(p); e.color = c
    return r

def noise(nt, vec, scale, detail=6, rough=0.55, dim=3):
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.noise_dimensions = f"{dim}D"
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    if vec is not None:
        nt.links.new(vec, n.inputs["Vector"])
    return n

def math_node(nt, op, a=None, b=None, va=0.0, vb=0.0):
    m = nt.nodes.new("ShaderNodeMath"); m.operation = op
    m.inputs[0].default_value = va; m.inputs[1].default_value = vb
    if a is not None: nt.links.new(a, m.inputs[0])
    if b is not None: nt.links.new(b, m.inputs[1])
    return m

def bump(nt, height, strength, distance=0.05):
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = strength
    b.inputs["Distance"].default_value = distance
    nt.links.new(height, b.inputs["Height"])
    return b

def mix_rgb(nt, fac, a, b, blend="MIX"):
    m = nt.nodes.new("ShaderNodeMix"); m.data_type = "RGBA"; m.blend_type = blend
    fac_s = [s_ for s_ in m.inputs if s_.name == "Factor" and s_.type == "VALUE"][0]
    a_s = [s_ for s_ in m.inputs if s_.name == "A" and s_.type == "RGBA"][0]
    b_s = [s_ for s_ in m.inputs if s_.name == "B" and s_.type == "RGBA"][0]
    if isinstance(fac, float): fac_s.default_value = fac
    else: nt.links.new(fac, fac_s)
    for sock, val in ((a_s, a), (b_s, b)):
        if isinstance(val, tuple): sock.default_value = val
        else: nt.links.new(val, sock)
    return m

# Paris "pierre de taille": Lutetian limestone, warm cream-grey.
LIME_A = (0.50, 0.45, 0.36, 1)
LIME_B = (0.42, 0.38, 0.30, 1)
LIME_C = (0.56, 0.51, 0.42, 1)

def mat_ashlar(name="Limestone ashlar"):
    """Coursed cut-stone masonry, mapped cylindrically so courses wrap the drum."""
    m, nt, bsdf, out = node_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Object"], sep.inputs[0])
    ang = math_node(nt, "ARCTAN2", sep.outputs[1], sep.outputs[0])
    rx = math_node(nt, "MULTIPLY", sep.outputs[0], sep.outputs[0])
    ry = math_node(nt, "MULTIPLY", sep.outputs[1], sep.outputs[1])
    rr = math_node(nt, "SQRT", math_node(nt, "ADD", rx.outputs[0], ry.outputs[0]).outputs[0])
    u = math_node(nt, "MULTIPLY", ang.outputs[0], rr.outputs[0])
    # use the larger of (arc length, x) so flat tops still get a pattern
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(u.outputs[0], comb.inputs[0]); nt.links.new(sep.outputs[2], comb.inputs[1])
    nt.links.new(rr.outputs[0], comb.inputs[2])
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.5; brick.squash = 1.0
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Brick Width"].default_value = 2.6      # blocks ≈ 2.6 × 1.3 m
    brick.inputs["Row Height"].default_value = 1.3
    brick.inputs["Mortar Size"].default_value = 0.035
    brick.inputs["Mortar Smooth"].default_value = 0.3
    brick.inputs["Bias"].default_value = 0.0
    brick.inputs["Color1"].default_value = LIME_A
    brick.inputs["Color2"].default_value = LIME_B
    brick.inputs["Mortar"].default_value = (0.42, 0.39, 0.33, 1)
    nt.links.new(comb.outputs[0], brick.inputs["Vector"])
    n1 = noise(nt, tc.outputs["Object"], 0.9, 8, 0.6)
    n2 = noise(nt, tc.outputs["Object"], 14.0, 10, 0.7)
    grime = ramp(nt, [(0.35, (1, 1, 1, 1)), (0.75, (0.72, 0.68, 0.62, 1))])
    nt.links.new(n1.outputs["Fac"], grime.inputs[0])
    col = mix_rgb(nt, 1.0, brick.outputs["Color"], grime.outputs[0], "MULTIPLY")
    nt.links.new(col.outputs[2], inp(bsdf, "Base Color"))
    rough = math_node(nt, "MULTIPLY_ADD", n2.outputs["Fac"], None, 0, 0.25)
    rough.inputs[1].default_value = 0.25; rough.inputs[2].default_value = 0.62
    nt.links.new(rough.outputs[0], inp(bsdf, "Roughness"))
    h = math_node(nt, "ADD", brick.outputs["Fac"], math_node(nt, "MULTIPLY", n2.outputs["Fac"], None, 0, 0.25).outputs[0])
    b = bump(nt, math_node(nt, "SUBTRACT", None, brick.outputs["Fac"], 1.0).outputs[0], 0.6, 0.06)
    b2 = bump(nt, n2.outputs["Fac"], 0.25, 0.02)
    nt.links.new(b2.outputs[0], b.inputs["Normal"])
    nt.links.new(b.outputs[0], inp(bsdf, "Normal"))
    return m

def mat_dressed(name="Limestone dressed", scale=0.35, streak=True):
    """Smooth dressed limestone: sphere, cornices, mouldings."""
    m, nt, bsdf, out = node_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1, 1, 0.18 if streak else 1)   # vertical rain streaks
    nt.links.new(tc.outputs["Object"], mp.inputs[0])
    n1 = noise(nt, mp.outputs[0], scale, 8, 0.62)
    n2 = noise(nt, tc.outputs["Object"], 3.0, 10, 0.65)
    n3 = noise(nt, tc.outputs["Object"], 40.0, 6, 0.7)
    r = ramp(nt, [(0.30, LIME_C), (0.55, LIME_A), (0.80, (0.47, 0.43, 0.36, 1))])
    nt.links.new(n1.outputs["Fac"], r.inputs[0])
    spec = ramp(nt, [(0.4, (1, 1, 1, 1)), (0.7, (0.9, 0.88, 0.84, 1))])
    nt.links.new(n2.outputs["Fac"], spec.inputs[0])
    col = mix_rgb(nt, 1.0, r.outputs[0], spec.outputs[0], "MULTIPLY")
    nt.links.new(col.outputs[2], inp(bsdf, "Base Color"))
    inp(bsdf, "Roughness").default_value = 0.72
    b = bump(nt, n3.outputs["Fac"], 0.12, 0.02)
    b0 = bump(nt, n2.outputs["Fac"], 0.08, 0.1)
    nt.links.new(b0.outputs[0], b.inputs["Normal"])
    nt.links.new(b.outputs[0], inp(bsdf, "Normal"))
    return m

def mat_paving(name="Limestone paving"):
    m, nt, bsdf, out = node_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.5
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Brick Width"].default_value = 1.6
    brick.inputs["Row Height"].default_value = 0.8
    brick.inputs["Mortar Size"].default_value = 0.012
    brick.inputs["Color1"].default_value = LIME_C
    brick.inputs["Color2"].default_value = LIME_A
    brick.inputs["Mortar"].default_value = (0.35, 0.33, 0.29, 1)
    nt.links.new(tc.outputs["Object"], brick.inputs["Vector"])
    n = noise(nt, tc.outputs["Object"], 0.15, 6, 0.6)
    g = ramp(nt, [(0.35, (1, 1, 1, 1)), (0.8, (0.78, 0.75, 0.7, 1))])
    nt.links.new(n.outputs["Fac"], g.inputs[0])
    c = mix_rgb(nt, 1.0, brick.outputs["Color"], g.outputs[0], "MULTIPLY")
    nt.links.new(c.outputs[2], inp(bsdf, "Base Color"))
    inp(bsdf, "Roughness").default_value = 0.78
    b = bump(nt, math_node(nt, "SUBTRACT", None, brick.outputs["Fac"], 1.0).outputs[0], 0.4, 0.02)
    nt.links.new(b.outputs[0], inp(bsdf, "Normal"))
    return m

def mat_simple(name, color, rough=0.8, **kw):
    m, nt, bsdf, out = node_mat(name)
    inp(bsdf, "Base Color").default_value = color
    inp(bsdf, "Roughness").default_value = rough
    for k, v in kw.items():
        inp(bsdf, k).default_value = v
    return m

def mat_gravel(name="Gravel (terrace walks)"):
    m, nt, bsdf, out = node_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    v = nt.nodes.new("ShaderNodeTexVoronoi"); v.inputs["Scale"].default_value = 28
    nt.links.new(tc.outputs["Object"], v.inputs["Vector"])
    n = noise(nt, tc.outputs["Object"], 0.4, 4, 0.5)
    r = ramp(nt, [(0.0, (0.48, 0.44, 0.37, 1)), (0.5, (0.60, 0.56, 0.48, 1)), (1.0, (0.40, 0.37, 0.32, 1))])
    nt.links.new(v.outputs["Distance"], r.inputs[0])
    g = ramp(nt, [(0.3, (1, 1, 1, 1)), (0.8, (0.8, 0.78, 0.72, 1))])
    nt.links.new(n.outputs["Fac"], g.inputs[0])
    c = mix_rgb(nt, 1.0, r.outputs[0], g.outputs[0], "MULTIPLY")
    nt.links.new(c.outputs[2], inp(bsdf, "Base Color"))
    inp(bsdf, "Roughness").default_value = 0.92
    b = bump(nt, v.outputs["Distance"], 0.5, 0.02)
    nt.links.new(b.outputs[0], inp(bsdf, "Normal"))
    return m

def mat_soil(name="Planting bed (soil, needle litter)"):
    m, nt, bsdf, out = node_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = noise(nt, tc.outputs["Object"], 2.5, 8, 0.7)
    r = ramp(nt, [(0.3, (0.11, 0.08, 0.05, 1)), (0.7, (0.20, 0.15, 0.09, 1))])
    nt.links.new(n.outputs["Fac"], r.inputs[0])
    nt.links.new(r.outputs[0], inp(bsdf, "Base Color"))
    inp(bsdf, "Roughness").default_value = 0.95
    b = bump(nt, n.outputs["Fac"], 0.6, 0.05)
    nt.links.new(b.outputs[0], inp(bsdf, "Normal"))
    return m

def mat_grass(name="Meadow grass"):
    m, nt, bsdf, out = node_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = noise(nt, tc.outputs["Object"], 0.004, 6, 0.6)
    n2 = noise(nt, tc.outputs["Object"], 0.05, 8, 0.6)
    n3 = noise(nt, tc.outputs["Object"], 3.0, 8, 0.7)
    r = ramp(nt, [(0.25, (0.030, 0.055, 0.014, 1)), (0.5, (0.055, 0.085, 0.022, 1)), (0.75, (0.10, 0.11, 0.04, 1))])
    f = math_node(nt, "ADD", n1.outputs["Fac"], math_node(nt, "MULTIPLY", n2.outputs["Fac"], None, 0, 0.6).outputs[0])
    f2 = math_node(nt, "MULTIPLY", f.outputs[0], None, 0, 0.625)
    nt.links.new(f2.outputs[0], r.inputs[0])
    nt.links.new(r.outputs[0], inp(bsdf, "Base Color"))
    inp(bsdf, "Roughness").default_value = 0.9
    b = bump(nt, n3.outputs["Fac"], 0.5, 0.03)
    nt.links.new(b.outputs[0], inp(bsdf, "Normal"))
    return m

def mat_water(name="Basin water"):
    m, nt, bsdf, out = node_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1, 0.35, 1)
    nt.links.new(tc.outputs["Object"], mp.inputs[0])
    n = noise(nt, mp.outputs[0], 1.2, 4, 0.5)
    inp(bsdf, "Base Color").default_value = (0.012, 0.02, 0.022, 1)
    inp(bsdf, "Roughness").default_value = 0.025
    inp(bsdf, "IOR").default_value = 1.333
    b = bump(nt, n.outputs["Fac"], 0.05, 0.05)
    nt.links.new(b.outputs[0], inp(bsdf, "Normal"))
    return m

def mat_cypress(name="Italian cypress foliage", seed=0.0):
    """Cupressus sempervirens 'Stricta': very dark blue-green, dense scale leaves."""
    m, nt, bsdf, out = node_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.6
    n = noise(nt, tc.outputs["Object"], 6.0, 8, 0.7)
    obj_info = nt.nodes.new("ShaderNodeObjectInfo")
    tint = ramp(nt, [(0.0, (0.010, 0.022, 0.012, 1)), (0.5, (0.016, 0.032, 0.016, 1)), (1.0, (0.026, 0.040, 0.018, 1))])
    nt.links.new(obj_info.outputs["Random"], tint.inputs[0])
    shade = ramp(nt, [(0.0, (0.25, 0.25, 0.25, 1)), (1.0, (1, 1, 1, 1))])
    nt.links.new(ao.outputs["AO"], shade.inputs[0])
    tip = ramp(nt, [(0.45, (1, 1, 1, 1)), (0.85, (1.7, 1.8, 1.25, 1))])
    nt.links.new(n.outputs["Fac"], tip.inputs[0])
    c1 = mix_rgb(nt, 1.0, tint.outputs[0], shade.outputs[0], "MULTIPLY")
    c2 = mix_rgb(nt, 1.0, c1.outputs[2], tip.outputs[0], "MULTIPLY")
    nt.links.new(c2.outputs[2], inp(bsdf, "Base Color"))
    inp(bsdf, "Roughness").default_value = 0.9
    try: inp(bsdf, "Specular IOR Level").default_value = 0.25
    except KeyError: pass
    try:
        inp(bsdf, "Subsurface Weight").default_value = 0.08
        inp(bsdf, "Subsurface Radius").default_value = (0.05, 0.12, 0.03)
    except KeyError:
        pass
    b = bump(nt, n.outputs["Fac"], 0.9, 0.08)
    nt.links.new(b.outputs[0], inp(bsdf, "Normal"))
    return m

def mat_bark():
    return mat_simple("Cypress bark", (0.12, 0.07, 0.045, 1), 0.9)

def mat_stars(name="Vault: pierced shell (star holes)"):
    """Stone painted black, so the stars stand out. The stars are the real bores cut through it.
    The page also paints Ptolemy's constellations on it in gold (web/src/world.js)."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    n = m.node_tree.nodes["Principled BSDF"]
    n.inputs["Base Color"].default_value = (0.04, 0.04, 0.042, 1)
    n.inputs["Roughness"].default_value = 0.9
    return m

def build():
    reset()
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    C_MON = coll("Cenotaph")
    C_TREES = coll("Cypresses (Boullée rows)")
    C_SCENE = coll("Landscape")
    C_FIG = coll("Figures and ornaments")
    C_CAM = coll("Cameras and lights")

    M = dict(
        ashlar=mat_ashlar(), dressed=mat_dressed(), sphere=mat_dressed("Limestone sphere", 0.12, True),
        paving=mat_paving(), gravel=mat_gravel(), soil=mat_soil(), grass=mat_grass(),
        water=mat_water(), stars=mat_stars(), bark=mat_bark(),
        dark=mat_simple("Shadowed doorway", (0.01, 0.01, 0.01, 1), 1.0),
        bronze=mat_simple("Bronze", (0.25, 0.14, 0.06, 1), 0.35, **{"Metallic": 1.0}),
        fire=mat_simple("Fire", (1, 0.4, 0.1, 1), 1.0, **{"Emission Color": (1.0, 0.45, 0.12, 1), "Emission Strength": 60.0}),
        cloth=[mat_simple(f"Cloth {i}", c, 0.85) for i, c in enumerate(
            [(0.08, 0.07, 0.06, 1), (0.25, 0.2, 0.14, 1), (0.35, 0.33, 0.3, 1), (0.05, 0.06, 0.1, 1), (0.3, 0.08, 0.05, 1)])],
        skin=mat_simple("Skin", (0.55, 0.38, 0.28, 1), 0.6),
    )
    M["cypress"] = mat_cypress()

    R, CZ = D["sphere_R"], D["sphere_cz"]
    # --- cutters --------------------------------------------------------
    sph71 = temp_obj("cut_sphere71", uv_sphere(71.0, CZ, 192, 96))
    cone_bm = bmesh.new()
    bmesh.ops.create_cone(cone_bm, cap_ends=True, segments=256, radius1=D["cone_r_back"] - 0.5,
                          radius2=D["cone_r_front"] + 1.4, depth=140.0,
                          matrix=Matrix.Translation((0, -65.0, CZ)) @ Matrix.Rotation(math.radians(90), 4, "X"))
    # Note: rotating +90° about X maps cone +Z (radius2 end) to -Y, the front.
    cone = temp_obj("cut_cone", cone_bm)

    # --- platform (ground terrace) ----------------------------------------
    plat = mesh_obj("Ground terrace (platform)", annulus(0, D["platform_R"], 0, D["platform_top"]), C_MON, M["ashlar"])
    plat.data.materials.append(M["paving"])
    sh = D["stair_half_w"]
    recess = temp_obj("cut_recess", box(-sh, sh, -175, D["stair_inner_y"], -1, 7))
    boolean(plat, recess); kill(recess)
    boolean(plat, sph71)
    # assign paving to top faces
    for p in plat.data.polygons:
        if p.normal.z > 0.9: p.material_index = 1
    # main stair
    st = bmesh.new()
    n = D["stair_steps"]; run = (D["stair_inner_y"] - (-D["platform_R"] - 0.5)) / n
    for i in range(n):
        y0 = -D["platform_R"] - 0.5 + i * run
        box(-sh, sh, y0, D["stair_inner_y"] + 0.01, 0, D["stair_rise"] * (i + 1), st)
    stairs = mesh_obj("Main stair", st, C_MON, M["paving"])
    # stair cheek walls
    cw = bmesh.new()
    for s in (-1, 1):
        box(s * sh - (0.9 if s < 0 else 0), s * sh + (0.9 if s > 0 else 0), -D["platform_R"] - 1.0,
            D["stair_inner_y"], 0, D["platform_top"] + 0.9, cw)
    mesh_obj("Stair cheek walls", cw, C_MON, M["dressed"])

    # --- drum -------------------------------------------------------------
    drum = mesh_obj("Drum (main cylinder)", annulus(0, D["drum_R"], D["platform_top"] - 0.5, D["drum_wall_top"]), C_MON, M["ashlar"])
    boolean(drum, sph71)
    # the front cut only peels back the drum's outer skin, down to a plain cylindrical core
    core = temp_obj("keep_core", annulus(0, D["core_R"], -5, 60, 360))
    boolean(cone, core, solver="MANIFOLD"); kill(core)
    boolean(drum, cone, solver="MANIFOLD")
    drum.data.materials.append(M["dressed"])
    i_core = len(drum.data.materials) - 1
    for p in drum.data.polygons:
        if p.center.y < 0 and abs(math.hypot(p.center.x, p.center.y) - D["core_R"]) < 0.5:
            p.material_index = i_core
    clear = temp_obj("cut_clear", uv_sphere(R - 0.05, CZ, 192, 96))     # no overlap with the shell, or a passage cut through both doubles its walls
    boolean(drum, clear); kill(clear)
    cutters = [temp_obj(f"cut_passage{i}", passage(leg)) for i, leg in enumerate(passages())]
    for c_ in cutters:
        boolean(drum, c_, solver="MANIFOLD")
    # The wall the cut bares is one sheet from the terrace to the cornice, with corners only at its head
    # and foot, so light baked into its corners was drawn out into upright streaks: courses of corners
    # every few metres let the shade under the overhang fall off as it does.
    bm = bmesh.new(); bm.from_mesh(drum.data)
    for k in range(13):
        faces = [f for f in bm.faces if f.material_index == i_core]
        geom = faces + list({e for f in faces for e in f.edges}) + list({v for f in faces for v in f.verts})
        bmesh.ops.bisect_plane(bm, geom=geom, dist=0.001, plane_co=(0, 0, D["platform_top"] + 2.9 * (k + 1)), plane_no=(0, 0, 1))
    bm.to_mesh(drum.data); bm.free()
    # frieze + dentil core + corona (continuous: the 'bridge' across the front opening)
    fr = mesh_obj("Drum frieze", annulus(60, D["drum_frieze_R"], D["drum_wall_top"], 45.4), C_MON, M["dressed"])
    boolean(fr, sph71)
    co = mesh_obj("Drum corona and terrace", annulus(60, D["drum_corona_R"], 45.4, D["drum_top"]), C_MON, M["dressed"])
    co.data.materials.append(M["gravel"])
    boolean(co, sph71)
    for p in co.data.polygons:
        if p.normal.z > 0.9 and p.center.length > 1: p.material_index = 1
    dn = bmesh.new()
    nd = int(2 * math.pi * D["drum_frieze_R"] / 2.2)
    for i in range(nd):
        a = 2 * math.pi * i / nd
        bm1 = box(-0.4, 0.4, -0.45, 0.45, 44.6, 45.4)
        bmesh.ops.transform(bm1, matrix=Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((D["drum_frieze_R"] + 0.45, 0, 0)), verts=bm1.verts)
        tmp = bpy.data.meshes.new("t"); bm1.to_mesh(tmp); bm1.free(); dn.from_mesh(tmp); bpy.data.meshes.remove(tmp)
    mesh_obj("Drum dentils", dn, C_MON, M["dressed"])

    # --- upper tier ---------------------------------------------------------
    tier = mesh_obj("Upper tier", annulus(55, D["tier_R"], D["drum_top"] - 0.2, D["tier_wall_top"]), C_MON, M["dressed"])
    tc_ = mesh_obj("Upper tier cornice and terrace", annulus(55, D["tier_cornice_R"], D["tier_wall_top"], D["tier_top"]), C_MON, M["dressed"])
    tc_.data.materials.append(M["gravel"])
    for ob in (tier, tc_):
        boolean(ob, sph71)
    for p in tc_.data.polygons:
        if p.normal.z > 0.9: p.material_index = 1

    # Front stair block: a solid stepped mass against the tier. Its trapezoid is the
    # elevation's central figure, its flanks are the two flights, and the plan's hatched
    # band sits in front of the tier wall. Each course is one 0.5 m step.
    vb, vt = D["v_bottom_half"], D["v_top_half"]
    slope = (vb - vt) / (D["tier_top"] - D["drum_top"])
    rise = D["stair_rise"]
    nsteps = int(round((D["tier_top"] - D["drum_top"]) / rise))
    vs = bmesh.new()
    for k in range(nsteps):
        zb = D["drum_top"] + k * rise
        half = vb - slope * (zb + rise - D["drum_top"])
        box(-half, half, D["stair_block_y"], D["stair_block_back"], zb, min(zb + rise, D["tier_top"] - 0.02), vs)   # just below the tier's top, or the two surfaces fight
    # plain dressed face, as drawn, with a thin stringer inside each flight
    for k in range(0, nsteps, 3):
        zb = D["drum_top"] + k * rise
        half = vb - slope * (zb + rise - D["drum_top"])
        for s_ in (-1, 1):
            box(s_ * (half - 3.0) - 0.38, s_ * (half - 3.0) + 0.38, D["stair_block_y"] - 0.14, D["stair_block_y"] + 0.02, zb, zb + rise * 3, vs)
    mesh_obj("Front stair block", vs, C_MON, M["dressed"])

    # --- sphere shell ---------------------------------------------------------
    sphere = mesh_obj("Sphere (Ø150 m shell)", uv_sphere(R, CZ, 384, 192), C_MON, M["sphere"])
    inner = temp_obj("cut_inner", uv_sphere(D["shell_inner_R"], CZ, 256, 128))
    inner.data.materials.append(M["stars"])     # boolean carries the cutter's material
    boolean(sphere, inner); kill(inner)
    # holes first, on the clean shell: the fast solver silently refuses a mesh that isn't watertight
    solid_faces = len(sphere.data.polygons)
    holes_cut = temp_obj("cut_holes", hole_cutter())
    boolean(sphere, holes_cut, solver="MANIFOLD"); kill(holes_cut)
    assert len(sphere.data.polygons) > solid_faces + 10000, "the vault's holes were not cut"
    for c_ in cutters:
        boolean(sphere, c_, solver="MANIFOLD")
    bore = M["sphere"].copy(); bore.name = "Bore"
    sphere.data.materials.append(M["stars"])
    sphere.data.materials.append(bore)
    i_stars, i_bore = len(sphere.data.materials) - 2, len(sphere.data.materials) - 1   # booleans leave empty slots below these
    for p in sphere.data.polygons:
        c_ = p.center - Vector((0, 0, CZ))
        if c_.length < D["shell_inner_R"] + 0.3 and c_.dot(p.normal) < 0:
            p.material_index = i_stars
        elif D["shell_inner_R"] + 0.3 <= c_.length < R - 0.05 and c_.z > -8:
            p.material_index = i_bore
    sphere.data.shade_smooth()
    # one flat floor, as in the section, with the ramp from the passages cut up through it
    floor_z = CZ - D["shell_inner_R"]
    plain = mesh_obj("Interior floor", annulus(0, 31, floor_z - 3, D["floor_top"], 128), C_MON, M["paving"])
    void = temp_obj("keep_void", uv_sphere(D["shell_inner_R"] + 0.05, CZ, 192, 96))
    boolean(plain, void, op="INTERSECT"); kill(void)                     # likewise: the floor stops at the shell
    dais = mesh_obj("Sarcophagus dais", stepped_dais(), C_MON, M["dressed"])
    for c_ in cutters:
        boolean(plain, c_, solver="MANIFOLD")
        boolean(dais, c_, solver="MANIFOLD")                      # the two flights climb up inside it
        kill(c_)
    ft = D["floor_top"]
    # the crypt under the tomb, a cross, and a way out through each face: one cut at a time, since overlapping boxes in one cutter leave a slab where they overlap
    hollows = [box(-ARM_END, ARM_END, -ARM, ARM, ft - 0.05, ft + CRYPT_H), box(-ARM, ARM, -ARM_END, ARM_END, ft - 0.05, ft + CRYPT_H)]
    for quarter in range(4):
        x0, x1, y0, y1 = turned((-DOOR_W, DOOR_W, ARM_END - 0.2, D["dais_base_half"] + 1.0), quarter)
        hollows.append(box(x0, x1, y0, y1, ft - 0.05, ft + DOOR_H))
    for hollow in hollows:
        cut = temp_obj("cut_crypt", hollow)
        boolean(dais, cut, solver="MANIFOLD"); kill(cut)
    # the flights' walls are ashlar all the way up, like the passages they come from, whatever they were cut through
    for ob in (plain, dais):
        ob.data.materials.append(M["ashlar"])
        i_ashlar = len(ob.data.materials) - 1
        for p in ob.data.polygons:
            c_ = p.center
            if D["passage_z"] - 0.5 < c_.z < ft - 0.03 and p.normal.z < 0.99 and min(abs(c_.x), abs(c_.y)) < D["passage_half_w"] + 0.05 and max(abs(c_.x), abs(c_.y)) < RISE_FOOT + 1:
                p.material_index = i_ashlar
    mesh_obj("Passage stairs", passage_stairs(), C_MON, M["dressed"])
    mesh_obj("Crypt parapets", crypt_parapets(), C_MON, M["dressed"])
    sz = D["mound_top"]
    sar = sarcophagus(sz)
    mesh_obj("Sarcophagus of Newton", sar, C_MON, M["dressed"])
    inscription(C_MON, M)

    # bridge portal (small doorway on the drum terrace at the sphere)
    pz, py = D["drum_top"], D["stair_block_y"]
    por = box(-3.2, 3.2, py - 0.8, py + 0.2, pz, pz + 6.4)
    box(-3.8, 3.8, py - 1.2, py + 0.2, pz + 6.4, pz + 7.23, por)
    mesh_obj("Bridge portal", por, C_MON, M["dressed"])
    mesh_obj("Bridge portal door", box(-1.6, 1.6, py - 0.86, py - 0.7, pz, pz + 4.6), C_MON, M["dark"])

    # lion pedestals at the foot of the front opening
    ped = bmesh.new()
    for s in (-1, 1):
        box(s * 25.0 if s > 0 else -61.0, 61.0 if s > 0 else -25.0, -125.0, -118.0, D["platform_top"], D["platform_top"] + 3.4, ped)
    mesh_obj("Lion pedestals", ped, C_MON, M["dressed"])
    # recumbent lions on the pedestals, facing out; the drawings show them only as small dark shapes
    lion = lion_mesh()
    lions = bmesh.new()
    for x in (-47.6, -27.4, 27.4, 47.6):
        before = len(lions.verts)
        lions.from_mesh(lion)
        lions.verts.ensure_lookup_table()
        bmesh.ops.transform(lions, matrix=Matrix.Translation((x, -121.5, D["platform_top"] + 3.4)) @ Matrix.Rotation(math.radians(-90), 4, "Z"),
                            verts=lions.verts[before:])
    bpy.data.meshes.remove(lion)
    mesh_obj("Lions", lions, C_FIG, M["dressed"], smooth=True)

    # brazier with fire on the top landing (the smoke in Boullée's elevation)
    bz = D["tier_top"]; by = -D["tier_R"] + 4
    br = bmesh.new()
    bmesh.ops.create_cone(br, cap_ends=True, segments=32, radius1=0.6, radius2=1.4, depth=1.0,
                          matrix=Matrix.Translation((0, by, bz + 2.3)))
    for i in range(3):
        a = 2 * math.pi * i / 3
        bmesh.ops.create_cone(br, cap_ends=True, segments=8, radius1=0.12, radius2=0.12, depth=2.2,
                              matrix=Matrix.Translation((0.7 * math.cos(a), by + 0.7 * math.sin(a), bz + 1.1)))
    mesh_obj("Funeral brazier", br, C_FIG, M["bronze"])
    fl = bmesh.new()
    bmesh.ops.create_cone(fl, cap_ends=True, segments=24, radius1=1.1, radius2=0.0, depth=2.6,
                          matrix=Matrix.Translation((0, by, bz + 4.1)))
    fire = mesh_obj("Brazier fire", fl, C_FIG, M["fire"])
    # smoke column
    sm = bmesh.new()
    bmesh.ops.create_cone(sm, cap_ends=True, segments=24, radius1=2.5, radius2=9.0, depth=40,
                          matrix=Matrix.Translation((3, by + 6, bz + 24)) @ Matrix.Rotation(math.radians(8), 4, "Y"))
    smoke = mesh_obj("Smoke column", sm, C_FIG)
    smat = bpy.data.materials.new("Smoke"); smat.use_nodes = True
    nt = smat.node_tree; [nt.nodes.remove(n_) for n_ in list(nt.nodes)]
    o = nt.nodes.new("ShaderNodeOutputMaterial"); pv = nt.nodes.new("ShaderNodeVolumePrincipled")
    tcn = nt.nodes.new("ShaderNodeTexCoord")
    nz = noise(nt, tcn.outputs["Object"], 0.25, 6, 0.6)
    rz = ramp(nt, [(0.45, (0, 0, 0, 1)), (0.75, (1, 1, 1, 1))])
    nt.links.new(nz.outputs["Fac"], rz.inputs[0])
    # fade with height
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tcn.outputs["Generated"], sep.inputs[0])
    fade = math_node(nt, "SUBTRACT", None, sep.outputs[2], 1.0)
    dens = math_node(nt, "MULTIPLY", rz.outputs[0], fade.outputs[0])
    dens2 = math_node(nt, "MULTIPLY", dens.outputs[0], None, 0, 0.12)
    nt.links.new(dens2.outputs[0], pv.inputs["Density"])
    pv.inputs["Color"].default_value = (0.55, 0.55, 0.55, 1)
    nt.links.new(pv.outputs[0], o.inputs["Volume"])
    smoke.data.materials.append(smat)

    # --- planting beds under each tree band ---------------------------------
    beds = bmesh.new()
    for r1, r2, z, gap in [(77.2, 82.3, D["tier_top"], None), (99.8, 104.9, D["drum_top"], 23.0),
                           (107.3, 112.8, D["drum_top"], 23.0), (137.8, 143.2, D["platform_top"], 24.0),
                           (145.6, 151.1, D["platform_top"], 24.0)]:
        seg = 360
        a0 = -math.pi / 2 + math.radians(gap if gap else 0)
        a1 = -math.pi / 2 + 2 * math.pi - math.radians(gap if gap else 0)
        if gap is None:
            # top tier: beds only where the terrace exists (outside the V top)
            g = math.degrees(math.asin(min(1, (D["v_top_half"] + 1.5) / r1)))
            a0 = -math.pi / 2 + math.radians(g); a1 = -math.pi / 2 + 2 * math.pi - math.radians(g)
        nseg = int(seg * (a1 - a0) / (2 * math.pi))
        rows = []
        for (r_, zz) in [(r1, z), (r2, z), (r2, z + 0.12), (r1, z + 0.12)]:
            rows.append([beds.verts.new((r_ * math.cos(a0 + (a1 - a0) * i / nseg), r_ * math.sin(a0 + (a1 - a0) * i / nseg), zz)) for i in range(nseg + 1)])
        for i in range(nseg):
            for k in range(4):
                a_, b_ = rows[k], rows[(k + 1) % 4]
                beds.faces.new((a_[i], a_[i + 1], b_[i + 1], b_[i]))
        for rr_ in ([rows[0][0], rows[1][0], rows[2][0], rows[3][0]], [rows[3][-1], rows[2][-1], rows[1][-1], rows[0][-1]]):
            beds.faces.new(rr_)
    bmesh.ops.recalc_face_normals(beds, faces=beds.faces)
    mesh_obj("Planting beds", beds, C_MON, M["soil"])

    kill(sph71); kill(cone)

    # --- cypress variants and the 10 rows ----------------------------------
    variants = make_cypress_variants(C_SCENE, M, 8)
    tree_count = place_rows(variants, C_TREES)

    # --- landscape ------------------------------------------------------------
    build_landscape(C_SCENE, M, variants)
    build_figures(C_FIG, M)
    build_lights_cameras(C_CAM)

    # record what was built
    D["tree_rows"] = tree_count
    D["tree_total"] = sum(tree_count.values())
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    with open(os.path.join(ROOT, "docs", "dimensions.json"), "w") as f:
        json.dump(D, f, indent=2)
    print("TREES", D["tree_total"], tree_count)

def make_cypress_variants(c, M, n):
    """Columnar Italian cypress, 10–11 m tall as drawn, crown ≈ 2.6 m wide."""
    lib = coll("Cypress library", c)
    lib.hide_render = True
    out = []
    tex = bpy.data.textures.new("cypress_clumps", "VORONOI")
    tex.noise_scale = 0.18; tex.distance_metric = "DISTANCE"
    tex2 = bpy.data.textures.new("cypress_fine", "CLOUDS")
    tex2.noise_scale = 0.07; tex2.noise_depth = 2
    for v in range(n):
        rnd = random.Random(100 + v)
        H = rnd.uniform(9.6, 11.4); rmax = rnd.uniform(1.15, 1.45); base = rnd.uniform(1.0, 1.6)
        bm = bmesh.new()
        seg, rings = 40, 72
        verts = []
        for j in range(rings + 1):
            t = j / rings
            z = base - 0.3 + t * (H - base + 0.3)
            # flame profile: widest ~25% up, long taper, pointed tip
            prof = (math.sin(math.pi * t ** 0.62) ** 0.7) * (1 - 0.2 * t)
            r_ = max(rmax * prof, 0.02)
            ring = []
            for i in range(seg):
                a = 2 * math.pi * i / seg
                ring.append(bm.verts.new((r_ * math.cos(a), r_ * math.sin(a), z)))
            verts.append(ring)
        for j in range(rings):
            for i in range(seg):
                k = (i + 1) % seg
                bm.faces.new((verts[j][i], verts[j][k], verts[j + 1][k], verts[j + 1][i]))
        bm.faces.new(list(reversed(verts[0]))); bm.faces.new(verts[-1])
        me = bpy.data.meshes.new(f"cypress_{v}")
        bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new(f"cypress_src_{v}", me); lib.objects.link(ob)
        sub = ob.modifiers.new("sub", "SUBSURF"); sub.levels = 1; sub.render_levels = 1
        d1 = ob.modifiers.new("clumps", "DISPLACE"); d1.texture = tex; d1.strength = 0.38; d1.mid_level = 0.6
        d1.texture_coords = "LOCAL"
        d2 = ob.modifiers.new("fine", "DISPLACE"); d2.texture = tex2; d2.strength = 0.12; d2.mid_level = 0.5
        d2.texture_coords = "LOCAL"
        # offset texture space per variant
        tc = bpy.data.objects.new(f"cyp_texspace_{v}", None); lib.objects.link(tc)
        tc.location = (rnd.uniform(-50, 50), rnd.uniform(-50, 50), 0)
        tc.scale = (1.0, 1.0, 3.5)    # stretch the clumps vertically: flame-like sprays
        d1.texture_coords = "OBJECT"; d1.texture_coords_object = tc
        d2.texture_coords = "OBJECT"; d2.texture_coords_object = tc
        dg = bpy.context.evaluated_depsgraph_get()
        me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        me2.name = f"Cypress mesh {v}"
        # trunk
        tb = bmesh.new(); tb.from_mesh(me2)
        for p in tb.faces: p.material_index = 0
        bmesh.ops.create_cone(tb, cap_ends=True, segments=10, radius1=0.2, radius2=0.12, depth=base + 0.2,
                              matrix=Matrix.Translation((0, 0, (base + 0.2) / 2 - 0.1)))
        tb.faces.ensure_lookup_table()
        nf = len(me2.polygons)
        for i, f in enumerate(tb.faces):
            if i >= nf: f.material_index = 1
        tb.to_mesh(me2); tb.free()
        me2.materials.append(M["cypress"]); me2.materials.append(M["bark"])
        me2.shade_smooth()
        bpy.data.objects.remove(ob); bpy.data.objects.remove(tc)
        bpy.data.meshes.remove(me)
        out.append(me2)
    return out

def place_rows(variants, c):
    counts = {}
    for ri, row in enumerate(ROWS):
        r, pitch, gap, z = row["r"], row["pitch"], row["gap"], row["z"]
        n_full = int(round(2 * math.pi / pitch))
        pitch = 2 * math.pi / n_full
        if gap is None:  # top tier: terrace stops at the V-cut opening
            gap = math.degrees(math.asin((D["v_top_half"] + 1.5) / r))
        front = -math.pi / 2
        made = 0
        rc = coll(f"Row {ri + 1:02d}  r={r:.1f} m", c)
        for i in range(n_full):
            a = front + (i + row["phase"]) * pitch
            d = math.degrees(abs(math.atan2(math.sin(a - front), math.cos(a - front))))
            if d < gap:
                continue
            me = variants[random.randrange(len(variants))]
            ob = bpy.data.objects.new(f"Cypress R{ri + 1:02d}-{made + 1:03d}", me)
            j = 0.12
            ob.location = (r * math.cos(a) + random.uniform(-j, j), r * math.sin(a) + random.uniform(-j, j), z + 0.1)
            ob.rotation_euler = (random.uniform(-0.012, 0.012), random.uniform(-0.012, 0.012), random.uniform(0, 6.283))
            s = random.uniform(0.94, 1.06)
            ob.scale = (s * random.uniform(0.95, 1.05), s * random.uniform(0.95, 1.05), s)
            rc.objects.link(ob)
            made += 1
        counts[f"row{ri + 1:02d}_r{r}"] = made
    return counts

def build_landscape(c, M, variants):
    # natural ground with gentle distant hills
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=240, y_segments=240, size=4500)
    for v in bm.verts:
        d = math.hypot(v.co.x, v.co.y)
        k = max(0.0, (d - 900) / 2600)
        h = (math.sin(v.co.x * 0.0021 + 1.3) * math.cos(v.co.y * 0.0017 - 0.4) + 0.6 * math.sin(v.co.x * 0.0047 + v.co.y * 0.0031)) * 70 * k ** 1.4
        v.co.z = h - 0.02
    g = mesh_obj("Ground (meadow and hills)", bm, c, M["grass"], smooth=True)
    # gravel esplanade in front of the stair and walks along the basin
    gb = bmesh.new()
    box(-40, 40, -205, -157.0, -0.02, 0.03, gb)
    box(-30, -22, -720, -205, -0.02, 0.03, gb); box(22, 30, -720, -205, -0.02, 0.03, gb)
    box(-40, 40, -745, -720, -0.02, 0.03, gb)
    mesh_obj("Esplanade and walks", gb, c, M["gravel"])
    # reflecting basin on the axis
    cp = bmesh.new()
    box(-22, -20, -720, -205, -0.5, 0.35, cp); box(20, 22, -720, -205, -0.5, 0.35, cp)
    box(-22, 22, -207, -205, -0.5, 0.35, cp); box(-22, 22, -720, -718, -0.5, 0.35, cp)
    mesh_obj("Basin coping", cp, c, M["dressed"])
    mesh_obj("Basin water", box(-20, 20, -718, -207, -0.6, 0.12), c, M["water"])
    # distant woodland ring
    wood = coll("Distant woodland", c)
    leaf = mat_simple("Broadleaf woodland", (0.016, 0.030, 0.011, 1), 0.9)
    ctex = bpy.data.textures.new("crown", "CLOUDS"); ctex.noise_scale = 0.35; ctex.noise_depth = 3
    crowns = []
    for k in range(4):
        bl = bmesh.new()
        bmesh.ops.create_icosphere(bl, subdivisions=4, radius=1.0)
        tmpme = bpy.data.meshes.new("crown_src"); bl.to_mesh(tmpme); bl.free()
        src = bpy.data.objects.new("crown_src", tmpme); c.objects.link(src)
        src.scale = (1, 1, 0.9 + 0.1 * k)
        dm = src.modifiers.new("d", "DISPLACE"); dm.texture = ctex; dm.strength = 0.45; dm.mid_level = 0.5
        emp = bpy.data.objects.new("crown_tex", None); c.objects.link(emp); emp.location = (k * 7.3, k * 3.1, 0)
        dm.texture_coords = "OBJECT"; dm.texture_coords_object = emp
        dg = bpy.context.evaluated_depsgraph_get()
        cm = bpy.data.meshes.new_from_object(src.evaluated_get(dg)); cm.name = f"Broadleaf crown {k}"
        cm.transform(Matrix.Diagonal((1, 1, 0.9 + 0.1 * k, 1)))
        cm.shade_smooth(); cm.materials.append(leaf)
        bpy.data.objects.remove(src); bpy.data.objects.remove(emp); bpy.data.meshes.remove(tmpme)
        crowns.append(cm)
    rnd = random.Random(7)
    dg_g = g.data
    import mathutils
    kd = mathutils.kdtree.KDTree(len(dg_g.vertices))
    for i, v in enumerate(dg_g.vertices): kd.insert(v.co, i)
    kd.balance()
    from mathutils import noise as mnoise
    placed = 0
    while placed < 16000:
        a = rnd.uniform(0, 2 * math.pi)
        d = rnd.uniform(800, 3000)
        x, y = d * math.cos(a), d * math.sin(a)
        if abs(x) < 140 and y < 0:      # keep the axial view open
            continue
        if mnoise.noise(Vector((x / 420, y / 420, 0.5))) < -0.05:   # copses and clearings
            continue
        placed += 1
        co, idx, _ = kd.find((x, y, 0))
        z = dg_g.vertices[idx].co.z
        ob = bpy.data.objects.new("wood", crowns[placed % len(crowns)])
        s = rnd.uniform(4.5, 8.5)
        ob.location = (x, y, z + s * 0.6)
        ob.scale = (s, s, s * rnd.uniform(0.9, 1.3))
        wood.objects.link(ob)
    # a cypress allée flanking the basin walks (two rows each side, 6 m pitch)
    al = coll("Basin allée cypresses", c)
    for sx in (-1, 1):
        for xr in (34.0, 40.0):
            y = -215.0 + (3.0 if xr == 40 else 0)
            while y > -712:
                ob = bpy.data.objects.new("allée cypress", variants[rnd.randrange(len(variants))])
                ob.location = (sx * xr, y, 0)
                ob.rotation_euler.z = rnd.uniform(0, 6.28)
                s = rnd.uniform(0.95, 1.05); ob.scale = (s, s, s)
                al.objects.link(ob)
                y -= 6.0

def lion_mesh(name="lion"):
    """Couchant lion from primitives merged by voxel remesh, then carved. Forward +X, up +Z, feet at z=0, about 4 m long and 2.3 m tall."""
    bm = bmesh.new()

    def ell(c, r, rot=None):
        t = bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=1.0)
        m = Matrix.Translation(c) @ (rot or Matrix.Identity(4)) @ Matrix.Diagonal((*r, 1))
        bmesh.ops.transform(bm, matrix=m, verts=t["verts"])

    def sweep(pts):
        """Smooth limb through (x, y, z, radius) points."""
        pts = [pts[0]] + pts + [pts[-1]]
        for i in range(1, len(pts) - 2):
            p0, p1, p2, p3 = [Vector(p) for p in pts[i - 1:i + 3]]
            n = max(2, int((p2.xyz - p1.xyz).length / 0.05))
            for k in range(n):
                t = k / n
                q = 0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2 + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3)
                ell(q.xyz, (q.w, q.w, q.w))

    # body
    sweep([(-1.3, 0, 0.66, 0.6), (-0.45, 0, 0.72, 0.68), (0.45, 0, 0.82, 0.68), (0.8, 0, 0.98, 0.58)])
    for s in (-1, 1):
        ell((-1.25, s * 0.5, 0.52), (0.76, 0.34, 0.52))                                     # haunch
        sweep([(-1.0, s * 0.72, 0.3, 0.24), (-0.45, s * 0.8, 0.17, 0.16), (-0.05, s * 0.8, 0.13, 0.13)])   # hind leg
        ell((0.18, s * 0.8, 0.12), (0.3, 0.2, 0.12))
        ell((0.42, s * 0.34, 1.1), (0.46, 0.2, 0.42))                                       # shoulder
        sweep([(0.62, s * 0.5, 0.68, 0.32), (0.56, s * 0.54, 0.26, 0.21), (1.2, s * 0.44, 0.17, 0.155), (1.72, s * 0.42, 0.15, 0.15)])   # foreleg
        ell((1.95, s * 0.42, 0.13), (0.27, 0.2, 0.13))
        for k, dy in enumerate((-0.135, -0.045, 0.045, 0.135)):
            ell((2.19 - abs(dy) * 0.4, s * 0.42 + dy, 0.09), (0.09, 0.05, 0.08))            # toes

    # neck, mane and head
    sweep([(0.72, 0, 1.08, 0.56), (1.02, 0, 1.6, 0.46)])
    ell((1.0, 0, 1.62), (0.56, 0.64, 0.76))
    ell((1.1, 0, 1.08), (0.42, 0.5, 0.56))
    ell((1.38, 0, 1.86), (0.36, 0.33, 0.32))                                                # skull
    ell((1.64, 0, 1.73), (0.27, 0.25, 0.19))                                                # muzzle
    ell((1.66, 0, 1.58), (0.2, 0.18, 0.08))                                                 # chin
    sweep([(1.42, 0, 2.03, 0.14), (1.66, 0, 1.92, 0.12), (1.84, 0, 1.8, 0.1)])              # broad nose
    ell((0.98, 0, 1.72), (0.3, 0.74, 0.82))                                                 # ruff framing the face
    for s in (-1, 1):
        ell((1.54, s * 0.19, 1.99), (0.14, 0.1, 0.05))                                      # brow
        ell((1.15, s * 0.31, 2.17), (0.09, 0.12, 0.14))                                     # ear
        ell((1.72, s * 0.12, 1.71), (0.16, 0.13, 0.12))                                     # whisker pad

    # tail, curled round the near flank
    sweep([(-1.85, 0.2, 0.55, 0.15), (-1.98, 0.62, 0.2, 0.115), (-1.55, 1.02, 0.11, 0.095), (-0.8, 1.1, 0.1, 0.085), (-0.15, 1.12, 0.1, 0.08)])
    ell((0.1, 1.13, 0.12), (0.28, 0.13, 0.12))

    src = bpy.data.meshes.new(name + "_src"); bm.to_mesh(src); bm.free()
    ob = bpy.data.objects.new(name + "_src", src); bpy.context.collection.objects.link(ob)
    r = ob.modifiers.new("r", "REMESH"); r.mode = "VOXEL"; r.voxel_size = 0.026; r.use_smooth_shade = True
    sm = ob.modifiers.new("s", "SMOOTH"); sm.factor = 0.6; sm.iterations = 12
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob); bpy.data.meshes.remove(src)

    # carve: mane locks, eyes, nostrils and mouth, by pushing along the normals
    bm = bmesh.new(); bm.from_mesh(me); bm.normal_update()
    axis0, axis1 = Vector((0.55, 0, 0.95)), Vector((1.25, 0, 1.95))
    def dent(p, c, r):
        d = (p - Vector(c)).length
        return max(0.0, 1 - (d / r) ** 2) ** 2
    moves = []
    for v in bm.verts:
        p, d = v.co, 0.0
        # mane: over neck and chest, stopping at the face
        ax = (axis1 - axis0).normalized()
        along = (p - axis0).dot(ax)
        off = p - axis0 - ax * along
        rad = off.length
        face = max(0.0, min(1.0, (p.x - 1.28) / 0.14))
        low = max(0.0, min(1.0, (rad - 0.3) / 0.14))
        mask = low * (1 - face) * max(0.0, min(1.0, (along + 0.75) / 0.3)) * max(0.0, min(1.0, (p.x - 0.28) / 0.28))
        if mask > 0 and p.z > 0.42:
            a = math.atan2(off.y, off.z + 1e-6)
            warp = 1.6 * mathutils.noise.noise(p * 2.2)
            lock = abs(math.sin(a * 16 + along * 2.6 + warp * 1.4))
            wave = 0.5 + 0.5 * math.sin(along * 11 + a * 5 + warp * 2)
            d += mask * (0.06 * (lock ** 0.5 - 0.5) + 0.018 * wave)
        for s in (-1, 1):
            d -= 0.06 * dent(p, (1.66, s * 0.2, 1.905), 0.085)     # eye socket
            d += 0.028 * dent(p, (1.68, s * 0.2, 1.9), 0.04)       # eyeball
            d -= 0.035 * dent(p, (1.9, s * 0.07, 1.745), 0.045)    # nostril
            d -= 0.07 * dent(p, (1.15, s * 0.32, 2.14), 0.07)      # ear hollow
        if abs(p.y) < 0.2 and 1.62 < p.z < 1.68 and p.x > 1.62:
            d -= 0.035 * max(0.0, min(1.0, (p.x - 1.62) / 0.1)) * (1 - abs(p.z - 1.65 - 0.1 * abs(p.y)) / 0.03 if abs(p.z - 1.65 - 0.1 * abs(p.y)) < 0.03 else 0)   # mouth line
        if p.x > 1.7 and abs(p.y) < 0.03 and 1.6 < p.z < 1.72:
            d -= 0.02                                              # groove below the nose
        moves.append(d)
    for v, d in zip(bm.verts, moves):
        v.co += v.normal * d
    bm.to_mesh(me); bm.free()

    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    dm = ob.modifiers.new("d", "DECIMATE"); dm.ratio = 1.0
    dg = bpy.context.evaluated_depsgraph_get()
    n = len(me.polygons)
    dm.ratio = min(1.0, 14000 / max(sum(len(p.vertices) - 2 for p in me.polygons), 1))
    dg.update()
    out = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob); bpy.data.meshes.remove(me)
    out.name = name
    return out

def inscription(c, M):
    """Three lines in the core's face below the bridge, wrapped round the cylinder, where the elevation
    (sheet 03) draws them: three faint strokes just under the shade of the cornice, centred on the axis.
    Measured on the sheet (1 px = 0.196 m), their middles stand at 36.6, 35.3 and 33.75 m, and they run
    21.6, 34.9 and 26.6 m long, the middle line the longest. The letters fill those lengths as widely
    spaced Roman capitals: 1.1 m tall for the name, 0.9 m for the rest, which leaves a clear gap between
    the lines at the sheet's pitch. His name stands as on his tomb in Westminster Abbey, ISAACVS NEWTON,
    and the last words echo its epitaph. The sizes and spacings are for Times New Roman, whose capitals
    stand at 0.504 of the font size; the spacing was solved so each line comes out at its measured length."""
    path = "/System/Library/Fonts/Supplemental/Times New Roman.ttf"
    font = bpy.data.fonts.load(path) if os.path.exists(path) else None
    r = D["core_R"]
    bm = bmesh.new()
    lines = (("ISAACVS NEWTON", 1.1, 36.63, 1.481), ("QVI NATVRAE LEGES PATEFECIT", 0.9, 35.26, 1.571), ("HVMANI GENERIS DECVS", 0.9, 33.75, 1.587))
    for text, cap, mid, spacing in lines:
        size, z = cap / 0.504, mid - cap / 2           # z is the baseline
        cu = bpy.data.curves.new("line", "FONT")
        cu.body = text; cu.size = size; cu.align_x = "CENTER"; cu.extrude = 0.025; cu.resolution_u = 4
        cu.space_character = spacing; cu.space_word = spacing / 1.14
        if font:
            cu.font = font
        ob = bpy.data.objects.new("line", cu); bpy.context.collection.objects.link(ob)
        dg = bpy.context.evaluated_depsgraph_get(); dg.update()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        bpy.data.objects.remove(ob); bpy.data.curves.remove(cu)
        for v in me.vertices:
            a = v.co.x / r
            v.co = ((r + 0.03 + v.co.z) * math.sin(a), -(r + 0.03 + v.co.z) * math.cos(a), z + v.co.y)
        bm.from_mesh(me); bpy.data.meshes.remove(me)
    mesh_obj("Inscription", bm, c, M["dark"])

def stepped_dais():
    """The raised trapezoid of the interior sheet: a square dais of shallow steps, one closed solid."""
    z0, z1, n = D["floor_top"], D["mound_top"], D["dais_steps"]
    b, t = D["dais_base_half"], D["dais_top_half"]
    rise, tread = (z1 - z0) / n, (b - t) / n
    profile = [(b, z0 - 0.1)]
    for k in range(n):
        profile += [(b - k * tread, z0 + (k + 1) * rise), (b - (k + 1) * tread, z0 + (k + 1) * rise)]
    bm = bmesh.new()
    rings = [[bm.verts.new((sx * h, sy * h, zz)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for h, zz in profile]
    bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

def sarcophagus(z):
    """A classical tomb after the section: stepped plinth, panelled body with pilasters, dentilled
    cornice and a pedimented lid with acroteria, its long face to the front."""
    bm = bmesh.new()
    L, W = 3.2, 1.75                                   # half length and half width of the body
    box(-L - 0.75, L + 0.75, -W - 0.75, W + 0.75, z, z + 0.28, bm)
    box(-L - 0.5, L + 0.5, -W - 0.5, W + 0.5, z + 0.28, z + 0.52, bm)
    box(-L - 0.28, L + 0.28, -W - 0.28, W + 0.28, z + 0.52, z + 0.72, bm)
    box(-L - 0.12, L + 0.12, -W - 0.12, W + 0.12, z + 0.72, z + 0.86, bm)
    top = z + 2.9
    box(-L, L, -W, W, z + 0.86, top, bm)
    for sy in (-1, 1):                                 # long faces: pilasters and recessed panels
        y = sy * W
        xs = [-L + 0.22, -L * 0.34, L * 0.34, L - 0.22]
        for x in xs:
            box(x - 0.2, x + 0.2, min(y, y + sy * 0.12), max(y, y + sy * 0.12), z + 0.86, top - 0.2, bm)
            box(x - 0.27, x + 0.27, min(y, y + sy * 0.18), max(y, y + sy * 0.18), z + 0.86, z + 1.02, bm)
            box(x - 0.27, x + 0.27, min(y, y + sy * 0.18), max(y, y + sy * 0.18), top - 0.34, top - 0.2, bm)
        for x0, x1 in zip(xs, xs[1:]):
            a_, b_ = x0 + 0.34, x1 - 0.34
            for u0, u1, v0, v1 in ((a_, b_, z + 1.18, z + 1.26), (a_, b_, top - 0.54, top - 0.46), (a_, a_ + 0.08, z + 1.18, top - 0.46), (b_ - 0.08, b_, z + 1.18, top - 0.46)):
                box(u0, u1, min(y, y + sy * 0.06), max(y, y + sy * 0.06), v0, v1, bm)
        for k in range(23):                            # a garland across the middle panel
            t = k / 22
            x = -L * 0.3 + t * L * 0.6
            q = top - 0.7 - 0.62 * (1 - (2 * t - 1) ** 2)
            bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.1, matrix=Matrix.Translation((x, y + sy * 0.1, q)))
        for x in (-L * 0.3, L * 0.3):                  # rosettes holding it
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.17, matrix=Matrix.Translation((x, y + sy * 0.13, top - 0.68)))
    for sx in (-1, 1):                                 # end faces
        for y in (-W + 0.22, W - 0.22):
            box(min(sx * L, sx * (L + 0.12)), max(sx * L, sx * (L + 0.12)), y - 0.2, y + 0.2, z + 0.86, top - 0.2, bm)
    box(-L - 0.14, L + 0.14, -W - 0.14, W + 0.14, top - 0.2, top, bm)
    box(-L - 0.3, L + 0.3, -W - 0.3, W + 0.3, top, top + 0.16, bm)
    n = 46
    for k in range(n + 1):                             # dentils
        x = -L - 0.3 + 2 * (L + 0.3) * k / n
        for y0, y1 in ((-W - 0.42, -W - 0.3), (W + 0.3, W + 0.42)):
            box(x - 0.05, x + 0.05, y0, y1, top + 0.03, top + 0.15, bm)
    box(-L - 0.5, L + 0.5, -W - 0.5, W + 0.5, top + 0.16, top + 0.34, bm)
    t0 = top + 0.34
    lid = prism_y([(-L - 0.5, t0), (L + 0.5, t0), (0, t0 + 1.05)], -W - 0.5, W + 0.5)
    tmp = bpy.data.meshes.new("t"); lid.to_mesh(tmp); lid.free(); bm.from_mesh(tmp); bpy.data.meshes.remove(tmp)
    for sy in (-1, 1):                                 # raking cornice and a rosette in the pediment
        rake = prism_y([(-L - 0.62, t0 - 0.02), (L + 0.62, t0 - 0.02), (0, t0 + 1.2)], min(sy * (W + 0.5), sy * (W + 0.62)), max(sy * (W + 0.5), sy * (W + 0.62)))
        tmp = bpy.data.meshes.new("t"); rake.to_mesh(tmp); rake.free(); bm.from_mesh(tmp); bpy.data.meshes.remove(tmp)
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.26, matrix=Matrix.Translation((0, sy * (W + 0.66), t0 + 0.42)))
    for x, y, h, s in [(0, 0, t0 + 1.05, 0.34)] + [(sx * (L + 0.5), sy * (W + 0.5), t0, 0.26) for sx in (-1, 1) for sy in (-1, 1)]:
        box(x - s * 0.7, x + s * 0.7, y - s * 0.7, y + s * 0.7, h, h + s * 0.5, bm)     # acroteria
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=s, matrix=Matrix.Translation((x, y, h + s * 1.2)))
    return bm

def build_figures(c, M):
    """Human figures (1.75 m) for scale, placed like those in Boullée's drawings."""
    rnd = random.Random(3)
    meshes = []
    for i, cl in enumerate(M["cloth"]):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=0.26, radius2=0.2, depth=1.45,
                              matrix=Matrix.Translation((0, 0, 0.725)))
        bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=8, radius=0.12, matrix=Matrix.Translation((0, 0, 1.6)))
        me = bpy.data.meshes.new(f"figure_{i}"); bm.to_mesh(me); bm.free()
        me.materials.append(cl); me.materials.append(M["skin"])
        nverts_body = 10 * 2 + 2
        for p in me.polygons:
            if p.center.z > 1.47: p.material_index = 1
        meshes.append(me)
    def group(cx, cy, z, n, spread):
        for k in range(n):
            ob = bpy.data.objects.new("figure", meshes[rnd.randrange(len(meshes))])
            ob.location = (cx + rnd.uniform(-spread, spread), cy + rnd.uniform(-spread, spread), z)
            s = rnd.uniform(0.92, 1.06) / D["people_scale"]; ob.scale = (s, s, s)
            c.objects.link(ob)
    pt, dt = D["platform_top"], D["drum_top"]
    group(0, -133, pt, 6, 6)           # at the head of the main stair
    group(-12, -175, 0.03, 7, 5)       # esplanade
    group(14, -190, 0.03, 4, 3)
    group(-6, -113, pt, 5, 4)          # before the arch
    group(10, -116, pt, 3, 2)
    group(-14, -96, dt, 6, 3)          # on the bridge terrace
    group(9, -96, dt, 4, 2)
    group(-26, -300, 0.03, 3, 2); group(26, -420, 0.03, 4, 2)  # along the basin
    group(7.5, -5.0, D["floor_top"], 3, 1.0)    # inside, on the floor below the sarcophagus

def CZ_floor():
    return D["sphere_cz"] - D["shell_inner_R"]

def look_at(ob, target):
    d = Vector(target) - ob.location
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()

def SKY_ROT(azim):
    # Maps a compass azimuth (radians from +X, counter-clockwise) to the sky
    # node's sun_rotation. Checked with an equirectangular render: the sky's sun
    # disc lands on the lamp direction.
    return SKY_ROT_OFFSET + SKY_ROT_SIGN * azim

SKY_ROT_OFFSET, SKY_ROT_SIGN = math.radians(90), -1.0

def build_lights_cameras(c):
    sc = bpy.context.scene
    # sun: late afternoon, light from the left as in Boullée's drawings
    sun_d = bpy.data.lights.new("Sun", "SUN"); sun_d.energy = 4.2; sun_d.angle = math.radians(0.53)
    sun_d.color = (1.0, 0.93, 0.82)
    sun = bpy.data.objects.new("Sun", sun_d); c.objects.link(sun)
    elev, azim = math.radians(28), math.radians(-160)    # sun from the left, slightly in front
    sun_dir = Vector((math.cos(elev) * math.cos(azim), math.cos(elev) * math.sin(azim), math.sin(elev)))
    sun.rotation_euler = (-sun_dir).to_track_quat("-Z", "Y").to_euler()
    # world sky
    w = bpy.data.worlds.new("Sky"); sc.world = w; w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    sky = nt.nodes.new("ShaderNodeTexSky")
    for t in ("MULTIPLE_SCATTERING", "NISHITA", "SINGLE_SCATTERING", "HOSEK_WILKIE"):
        try:
            sky.sky_type = t; break
        except TypeError:
            continue
    for k, v in dict(sun_elevation=elev, sun_rotation=SKY_ROT(azim), altitude=200.0, air_density=1.0,
                     dust_density=1.0, aerosol_density=1.0, sun_disc=True, sun_direction=sun_dir).items():
        if hasattr(sky, k):
            try: setattr(sky, k, v)
            except (TypeError, ValueError): pass
    nt.links.new(sky.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = 0.16
    sun_d.energy = 3.2
    # cameras
    def cam(name, loc, target, lens=35, ortho=None):
        cd = bpy.data.cameras.new(name); cd.lens = lens; cd.clip_end = 20000; cd.clip_start = 0.1
        if ortho:
            cd.type = "ORTHO"; cd.ortho_scale = ortho
        ob = bpy.data.objects.new(name, cd); c.objects.link(ob)
        ob.location = loc; look_at(ob, target)
        if ortho:
            cd.clip_start = 1500 - 260   # skip landscape between camera and monument
        return ob
    hero = cam("CAM_Hero_aerial", (-430, -540, 150), (0, -10, 50), 50)
    cam("CAM_Approach_basin", (0, -719, 1.75), (0, 0, 56), 30)
    # ortho cameras framed to overlay Boullée's sheets 1:1 (see compare step)
    cam("CAM_Elevation_ortho", (0, -1500, 83.2), (0, 0, 83.2), ortho=301.2)
    cam("CAM_Plan_ortho", (0, 0, 1500), (0, 0, 0), ortho=335.4)
    cam("CAM_Terrace_among_cypress", (-34.5, -100.2, D["drum_top"] + 1.65), (-55, -30, 75), 16)
    cam("CAM_Interior_vault", (6, -24, D["floor_top"] + 0.6), (0, 20, 60), 13)
    cam("CAM_Forecourt", (-62, -150, D["platform_top"] + 1.7), (0, -30, 44), 20)
    sc.camera = hero

if __name__ == "__main__":
    build()
    out = os.path.join(ROOT, "model", "newtons_cenotaph.blend")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
    print("SAVED", out)
