# -*- coding: utf-8 -*-
"""
河北化院 3D 校园 · 综合楼 —— Blender 建模脚本

用法（在命令行）:
    blender -b -P build_complex_hall.py -- <输出目录> [--render]

产出:
    <输出目录>/complex_hall.blend   可直接在 Blender 里打开继续改
    <输出目录>/complex_hall.glb     给网页用的模型（含 col_* 碰撞盒）
    <输出目录>/textures/*.png       贴图（同时打包进 .blend）

坐标约定:
    校园本地坐标 (x 东, y 上, z 南)  ->  Blender (x, -z, y)
    导出 glb 时 Blender 的 Z-up 会转成 Y-up，正好回到校园坐标，
    所以网页里把这个 glb 直接挂到校园模型上就是正确位置。

改这座楼只需要改下面的「参数」和「建模」两段，
重新跑一遍脚本就会生成新的 .blend / .glb。
"""
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
RENDER = "--render" in argv
argv = [a for a in argv if not a.startswith("--")]
OUT_DIR = os.path.abspath(argv[0]) if argv else os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
TEX_DIR = os.path.join(OUT_DIR, "textures")
os.makedirs(TEX_DIR, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'

VIS = bpy.data.collections.new("综合楼")
COL = bpy.data.collections.new("碰撞")
scene.collection.children.link(VIS)
scene.collection.children.link(COL)

# ================= 参数 =================
GY = -1.6                       # 校园地面高度
xF, xW, xCol0, xCol1 = -183.4, -182.2, -184.0, -182.8
xStep0, xEsc0, xPlat0, xPlat1, xBack = -181.4, -181.0, -168.2, -165.2, -156.0
zN, zHallN, zGalN, zEscN, zEscS, zGalS, zHallS = 57.0, 61.0, 62.2, 64.0, 72.1, 73.9, 75.1
zArcN, zArcS, zS = 76.2, 78.9, 79.1
y2, y3, ySlab, yRoof = 5.0, 9.0, 4.7, 17.0
NSTEP, RUN, RISE = 33, 0.4, 0.2

# ================= 颜色与贴图 =================
def srgb_to_lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def hex_lin(h):
    return tuple(srgb_to_lin((h >> s) & 255) for s in (16, 8, 0))

def hex_srgb(h):
    return tuple(((h >> s) & 255) / 255.0 for s in (16, 8, 0))

def make_image(name, w, h, draw):
    img = bpy.data.images.new(name, w, h, alpha=False)
    arr = np.ones((h, w, 4), dtype=np.float32)
    draw(arr, w, h)
    img.pixels.foreach_set(arr.ravel())
    img.filepath_raw = os.path.join(TEX_DIR, name + ".png")
    img.file_format = 'PNG'
    img.save()
    return img

# 米色大块外墙砖：每 2.4m × 2.4m 一个周期（2 列 4 行）
def draw_tile(arr, w, h):
    arr[:, :, :3] = hex_srgb(0xbda98a)
    for r in range(4):
        for c in range(2):
            v = 232 + ((r * 5 + c * 11) % 7) - 3
            col = (v / 255.0, (v - 17) / 255.0, (v - 46) / 255.0)
            y1 = h - r * 128
            y0 = y1 - 128
            x0 = c * 256
            arr[y0 + 3:y1 - 3, x0 + 3:x0 + 253, :3] = col

# 白色方板：每 1.3m × 1.3m 一个周期
def draw_panel(arr, w, h):
    arr[:, :, :3] = hex_srgb(0x8d9296)
    arr[5:h - 5, 5:w - 5, :3] = hex_srgb(0xf5f4ef)

# 深红木格栅：每 0.6m 一个周期（4 根竖向格条）
def draw_grille(arr, w, h):
    arr[:, :, :3] = hex_srgb(0x26120f)
    c0, c1, c2 = hex_srgb(0x5a211a), hex_srgb(0x7d3328), hex_srgb(0x531e18)
    for i in range(4):
        for x in range(6, 44):
            t = (x - 6) / 38.0
            if t < 0.5:
                k = t / 0.5
                col = tuple(c0[j] + (c1[j] - c0[j]) * k for j in range(3))
            else:
                k = (t - 0.5) / 0.5
                col = tuple(c1[j] + (c2[j] - c1[j]) * k for j in range(3))
            arr[:, i * 64 + x, :3] = col

# 玻璃幕墙：每 1.5m × 2.0m 一个周期，深色竖梃与横档
def draw_curtain(arr, w, h):
    top, mid, bot = hex_srgb(0xa3bccd), hex_srgb(0x7391a8), hex_srgb(0x54728a)
    for y in range(h):
        t = (y + 0.5) / h
        if t >= 0.45:
            k = (t - 0.45) / 0.55
            col = tuple(mid[j] + (top[j] - mid[j]) * k for j in range(3))
        else:
            k = t / 0.45
            col = tuple(bot[j] + (mid[j] - bot[j]) * k for j in range(3))
        arr[y, :, :3] = col
    # 斜向高光
    for y in range(h):
        xl = 30 + 120.0 * y / h
        xr = 90 + 120.0 * y / h
        a, b = int(max(0, xl)), int(min(w, xr))
        if b > a:
            arr[y, a:b, :3] = arr[y, a:b, :3] * 0.83 + 0.17
    arr[:, 0:9, :3] = hex_srgb(0x252b32)
    arr[h - 8:h, :, :3] = hex_srgb(0x252b32)

IMG_TILE = make_image("hall_tile", 512, 512, draw_tile)
IMG_PANEL = make_image("hall_panel", 256, 256, draw_panel)
IMG_GRILLE = make_image("hall_grille", 256, 64, draw_grille)
IMG_CURTAIN = make_image("hall_curtain", 256, 340, draw_curtain)

def make_mat(name, color=0xffffff, rough=0.8, metal=0.0, alpha=1.0,
             emit=None, emit_strength=0.0, img=None, emit_img=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*hex_lin(color), 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        try:
            m.surface_render_method = 'BLENDED'
        except Exception:
            pass
        try:
            m.blend_method = 'BLEND'
        except Exception:
            pass
    if emit is not None:
        bsdf.inputs["Emission Color"].default_value = (*hex_lin(emit), 1.0)
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    if img is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        tex.location = (-420, 300)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if emit_img:
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = emit_strength
    return m

tileMat = make_mat("hall_tile", rough=0.82, metal=0.02, img=IMG_TILE)
whitePanelMat = make_mat("hall_panel", rough=0.68, metal=0.03, img=IMG_PANEL)
grilleMat = make_mat("hall_grille", rough=0.6, metal=0.05, img=IMG_GRILLE)
cwMat = make_mat("hall_curtain", rough=0.22, metal=0.2, img=IMG_CURTAIN,
                 emit_img=True, emit_strength=0.34)
whiteMat = make_mat("hall_white", 0xf2f1ec, rough=0.72)
stoneMat = make_mat("hall_stone", 0xdccaa6, rough=0.86)
nosingMat = make_mat("hall_nosing", 0xb9a786, rough=0.8)
paveMat = make_mat("hall_pave", 0xb9bcbf, rough=0.92)
escStepMat = make_mat("hall_escstep", 0x3a3f45, rough=0.6, metal=0.35)
darkMat = make_mat("hall_dark", 0x272c32, rough=0.55, metal=0.3)
steelMat = make_mat("hall_steel", 0xc9ced3, rough=0.28, metal=0.85)
glassMat = make_mat("hall_glass", 0xa9cfdf, rough=0.08, metal=0.25, alpha=0.34)
skyGlassMat = make_mat("hall_skyglass", 0xbfe0f2, rough=0.08, metal=0.2, alpha=0.36)
darkGlassMat = make_mat("hall_darkglass", 0x35434f, rough=0.22, metal=0.35)
roofMat = make_mat("hall_roof", 0x5d646c, rough=0.94)
redMat = make_mat("hall_red", 0xb3271f, rough=0.7)
yellowMat = make_mat("hall_yellow", 0xf0c21a, rough=0.7)
blackMat = make_mat("hall_black", 0x1b1d20, rough=0.6, metal=0.3)
lampMat = make_mat("hall_lamp", 0xfff3d6, rough=0.5, emit=0xffd27a, emit_strength=0.9)
signMat = make_mat("hall_sign", 0xb3261e, rough=0.6)
signTextMat = make_mat("hall_signtext", 0xf6e9c8, rough=0.6)
bannerMat = make_mat("hall_banner", 0xb8261d, rough=0.7)
bannerBorderMat = make_mat("hall_bannerborder", 0xf3d77a, rough=0.7)
bannerTextMat = make_mat("hall_bannertext", 0xfff3cf, rough=0.7)
warnMat = make_mat("hall_warn", 0xf2c81e, rough=0.6)
warnBlackMat = make_mat("hall_warnblack", 0x1a1a1a, rough=0.6)

FONT = None
for fp in [r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\simhei.ttf",
           r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simsun.ttc",
           "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"]:
    if os.path.exists(fp):
        try:
            FONT = bpy.data.fonts.load(fp)
            break
        except Exception as e:
            print("字体加载失败:", fp, e)

# ================= 几何辅助 =================
def new_obj(name, bm, mats, coll=VIS):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob

def _cube(bm, x0, x1, y0, y1, z0, z1):
    ret = bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = (x1 - x0), (z1 - z0), (y1 - y0)
    cx, cy, cz = (x0 + x1) / 2.0, -(z0 + z1) / 2.0, (y0 + y1) / 2.0
    for v in ret["verts"]:
        v.co.x = v.co.x * sx + cx
        v.co.y = v.co.y * sy + cy
        v.co.z = v.co.z * sz + cz
    return ret["verts"]

def _uv(bm, per=None, west_index=None, west_per=None):
    bm.normal_update()
    uvl = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        p = per
        if west_index is not None and n.x < -0.5:
            f.material_index = west_index
            p = west_per
        for lp in f.loops:
            co = lp.vert.co
            if abs(n.x) > 0.5:
                u, v = (-co.y if n.x < 0 else co.y), co.z
            elif abs(n.y) > 0.5:
                u, v = (co.x if n.y < 0 else -co.x), co.z
            else:
                u, v = co.x, co.y
            if p:
                u /= p
                v /= p
            lp[uvl].uv = (u, v)

def box(name, x0, x1, y0, y1, z0, z1, mat, per=None, west=None, west_per=None):
    bm = bmesh.new()
    _cube(bm, x0, x1, y0, y1, z0, z1)
    if west is None:
        _uv(bm, per)
        return new_obj(name, bm, [mat])
    _uv(bm, per, west_index=1, west_per=west_per)
    return new_obj(name, bm, [mat, west])

def boxes(name, items, mat, per=None):
    bm = bmesh.new()
    for (x0, x1, y0, y1, z0, z1) in items:
        _cube(bm, x0, x1, y0, y1, z0, z1)
    _uv(bm, per)
    return new_obj(name, bm, [mat])

def cyls(name, items, mat, segs=12):
    bm = bmesh.new()
    for (cx, cz, y0, y1, r) in items:
        ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                                    radius1=r, radius2=r, depth=(y1 - y0))
        bmesh.ops.translate(bm, verts=ret["verts"], vec=(cx, -cz, (y0 + y1) / 2.0))
    _uv(bm)
    return new_obj(name, bm, [mat])

def cone(name, cx, cz, y0, y1, r_bot, r_top, mat, segs=12):
    bm = bmesh.new()
    ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                                radius1=r_bot, radius2=r_top, depth=(y1 - y0))
    bmesh.ops.translate(bm, verts=ret["verts"], vec=(cx, -cz, (y0 + y1) / 2.0))
    _uv(bm)
    return new_obj(name, bm, [mat])

def panel(name, w, h, x, y, z, mat, facing="W", tu=None, tv=None):
    bm = bmesh.new()
    hw, hh = w / 2.0, h / 2.0
    if facing == "W":
        pts = [(x, -(z - hw), y - hh), (x, -(z + hw), y - hh),
               (x, -(z + hw), y + hh), (x, -(z - hw), y + hh)]
    else:
        pts = [(x, -(z + hw), y - hh), (x, -(z - hw), y - hh),
               (x, -(z - hw), y + hh), (x, -(z + hw), y + hh)]
    f = bm.faces.new([bm.verts.new(p) for p in pts])
    uvl = bm.loops.layers.uv.verify()
    for lp in f.loops:
        co = lp.vert.co
        u = -co.y if facing == "W" else co.y
        v = co.z
        if tu:
            u /= tu
        if tv:
            v /= tv
        lp[uvl].uv = (u, v)
    return new_obj(name, bm, [mat])

def sloped(name, length, hh, dd, xc, yc, zc, mat, slope):
    bm = bmesh.new()
    ret = bmesh.ops.create_cube(bm, size=1.0)
    for v in ret["verts"]:
        v.co.x *= length
        v.co.y *= dd
        v.co.z *= hh
    _uv(bm)
    ob = new_obj(name, bm, [mat])
    ob.location = (xc, -zc, yc)
    ob.rotation_euler = (0.0, -slope, 0.0)
    return ob

def diag(name, xa, za, xb, zb, yc, hh, dd, mat):
    length = math.hypot(xb - xa, zb - za)
    bm = bmesh.new()
    ret = bmesh.ops.create_cube(bm, size=1.0)
    for v in ret["verts"]:
        v.co.x *= length
        v.co.y *= dd
        v.co.z *= hh
    _uv(bm)
    ob = new_obj(name, bm, [mat])
    ob.location = ((xa + xb) / 2.0, -(za + zb) / 2.0, yc)
    ob.rotation_euler = (0.0, 0.0, math.atan2(-(zb - za), xb - xa))
    return ob

def tri(name, pts, mat):
    bm = bmesh.new()
    bm.faces.new([bm.verts.new((p[0], -p[2], p[1])) for p in pts])
    return new_obj(name, bm, [mat])

def text(name, body, size, x, y, z, mat, facing="W", extrude=0.004):
    cu = bpy.data.curves.new(name + "_cu", 'FONT')
    cu.body = body
    if FONT:
        cu.font = FONT
    cu.size = size
    cu.align_x = 'CENTER'
    cu.align_y = 'CENTER'
    cu.extrude = extrude
    tmp = bpy.data.objects.new(name + "_tmp", cu)
    scene.collection.objects.link(tmp)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    me.name = name
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    VIS.objects.link(ob)
    if facing == "W":
        ob.matrix_world = Matrix(((0, 0, -1, x), (-1, 0, 0, -z), (0, 1, 0, y), (0, 0, 0, 1)))
    return ob

def col(name, x0, x1, z0, z1, top, bottom=None):
    b = GY - 0.3 if bottom is None else bottom
    bm = bmesh.new()
    _cube(bm, x0, x1, b, top, z0, z1)
    _uv(bm)
    return new_obj(name, bm, [], COL)

# ================= 建模 =================
# ---- 地面铺装 ----
box("hall_forecourt", xF, xStep0, GY - 0.02, GY + 0.05, zN, zS, paveMat)
box("hall_arcade_floor", xW, xBack, GY - 0.02, GY + 0.05, zArcN, zArcS, paveMat)

# ---- 北翼：底层商铺、二层窗、三四层深红木格栅 ----
box("hall_wing_n", xW, xBack, GY, yRoof, zN, zHallN, tileMat, per=2.4)
box("hall_wing_n_grille", xW - 0.16, xW, y3, yRoof - 0.4, zN, zHallN, grilleMat, per=0.6)
box("hall_wing_n_grille_in", xW, xBack, y3, yRoof - 0.4, zHallN, zHallN + 0.14, grilleMat, per=0.6)
panel("hall_wing_n_window", 3.2, 2.6, xW - 0.03, 6.9, 59.0, darkGlassMat, "W")
panel("hall_shop_glass", 3.0, 4.0, xW - 0.03, 0.9, 59.0, darkGlassMat, "W")
box("hall_shop_frame_top", xW - 0.1, xW, 2.95, 3.1, 57.4, 60.6, whiteMat)
for z in [57.4, 58.3, 59.7, 60.6]:
    box("hall_shop_frame_v", xW - 0.1, xW, GY, 3.0, z - 0.05, z + 0.05, whiteMat)
box("hall_shop_sign", xW - 0.12, xW, 3.3, 4.5, 57.3, 60.7, signMat)
text("hall_shop_sign_text", "校园超市", 0.68, xW - 0.124, 3.9, 59.0, signTextMat)

# ---- 南翼：底层可穿行门洞 + 玻璃门，上部米色砖与白色方板挑出体量 ----
box("hall_wing_s_wall_n", xW, xBack, GY, ySlab, zHallS, zArcN, tileMat, per=2.4)
box("hall_wing_s_wall_s", xW, xBack, GY, ySlab, zArcS, zS, tileMat, per=2.4)
box("hall_wing_s_low", xW, xBack, ySlab, y3, zHallS, zS, tileMat, per=2.4)
box("hall_wing_s_top", xW - 0.4, xBack, y3, yRoof, zHallS, zS, tileMat, per=2.4,
    west=whitePanelMat, west_per=1.3)
box("hall_arcade_ceiling", xW, xBack, ySlab - 0.08, ySlab, zArcN, zArcS, whiteMat)
panel("hall_arcade_transom", zArcS - zArcN, 1.9, xW - 0.02, 3.75, (zArcN + zArcS) / 2, glassMat, "W")
for z in [zArcN + 0.08, zArcS - 0.08]:
    box("hall_arcade_door", xW, xW + 0.85, GY + 0.05, GY + 2.75, z - 0.025, z + 0.025, glassMat)
    box("hall_arcade_door_top", xW, xW + 0.85, GY + 2.7, GY + 2.78, z - 0.04, z + 0.04, darkMat)
    box("hall_arcade_door_edge", xW + 0.8, xW + 0.86, GY + 0.05, GY + 2.75, z - 0.04, z + 0.04, darkMat)
box("hall_arcade_door_head", xW - 0.06, xW + 0.06, GY + 2.78, GY + 2.9, zArcN, zArcS, darkMat)
for x in [-178, -172, -166, -160]:
    cyls("hall_arcade_light", [(x, (zArcN + zArcS) / 2, ySlab - 0.135, ySlab - 0.085, 0.22)], lampMat, segs=14)

# ---- 二层连廊（白色横梁带）+ 玻璃栏板 ----
box("hall_bridge", xF, xW, ySlab, 6.0, zN, zS, whiteMat)
box("hall_bridge_glass_w", xF + 0.04, xF + 0.08, 6.0, 7.0, zN, zS, glassMat)
box("hall_bridge_rail_w", xF + 0.02, xF + 0.1, 7.0, 7.06, zN, zS, steelMat)
box("hall_bridge_glass_e", xW - 0.1, xW - 0.06, y2, 6.1, zGalN, zGalS, glassMat)
box("hall_bridge_rail_e", xW - 0.12, xW - 0.04, 6.1, 6.16, zGalN, zGalS, steelMat)

# ---- 两根通高大方柱 ----
for (z0, z1) in [(zHallN, zGalN), (zGalS, zHallS)]:
    box("hall_column", xCol0, xCol1, GY, 17.4, z0, z1, whiteMat)
    box("hall_column_base", xCol0 - 0.08, xCol1 + 0.08, GY, GY + 0.45, z0 - 0.08, z1 + 0.08, stoneMat)
    col("col_hall_column", xCol0, xCol1, z0, z1, 17.4)

# ---- 中央大台阶 + 两侧自动扶梯 ----
stair_boxes, nosing_boxes, escN, escS = [], [], [], []
for i in range(NSTEP):
    x0 = xStep0 + i * RUN
    x1 = x0 + RUN
    top = GY + (i + 1) * RISE
    stair_boxes.append((x0, x1, GY - 0.02, top, zEscN, zEscS))
    nosing_boxes.append((x0, x0 + 0.07, top - 0.03, top + 0.006, zEscN, zEscS))
    col("col_hall_stair_%02d" % i, x0, x1, zEscN, zEscS, top)
    e0 = xEsc0 + i * RUN
    e1 = e0 + RUN
    etop = GY + (i + 1) * RISE
    escN.append((e0, e1, GY - 0.02, etop, zGalN, zEscN))
    escS.append((e0, e1, GY - 0.02, etop, zEscS, zGalS))
    col("col_hall_escN_%02d" % i, e0, e1, zGalN, zEscN, etop)
    col("col_hall_escS_%02d" % i, e0, e1, zEscS, zGalS, etop)
boxes("hall_stairs", stair_boxes, stoneMat)
boxes("hall_stairs_nosing", nosing_boxes, nosingMat)
boxes("hall_escalator_n", escN, escStepMat)
boxes("hall_escalator_s", escS, escStepMat)

slope = math.atan2(NSTEP * RISE, NSTEP * RUN)
LEN = math.hypot(NSTEP * RISE, NSTEP * RUN)
xmS = (xStep0 + xPlat0) / 2.0
ymS = (GY + y2) / 2.0
xmE = (xEsc0 + xPlat0 + RUN) / 2.0
for z in [zEscN, zEscS]:
    sloped("hall_stair_glass", LEN, 1.0, 0.05, xmS, ymS + 0.62, z, glassMat, slope)
    sloped("hall_stair_rail", LEN, 0.07, 0.09, xmS, ymS + 1.14, z, steelMat, slope)
for (zOut, zIn) in [(zGalN + 0.05, zEscN - 0.09), (zEscS + 0.09, zGalS - 0.05)]:
    sloped("hall_esc_glass", LEN, 0.95, 0.04, xmE, ymS + 0.58, zOut, glassMat, slope)
    sloped("hall_esc_rail", LEN, 0.08, 0.1, xmE, ymS + 1.08, zOut, blackMat, slope)
    sloped("hall_esc_rail", LEN, 0.08, 0.1, xmE, ymS + 1.08, zIn, blackMat, slope)
for (z0, z1) in [(zGalN, zEscN), (zEscS, zGalS)]:
    box("hall_esc_landing", xEsc0 - 1.0, xEsc0, GY, GY + 0.04, z0 + 0.05, z1 - 0.05, escStepMat)
box("hall_esc_sign_n", xEsc0 - 0.62, xEsc0 - 0.12, GY + 0.3, GY + 0.66, zEscN - 0.06, zEscN - 0.02, yellowMat)
box("hall_esc_sign_s", xEsc0 - 0.62, xEsc0 - 0.12, GY + 0.3, GY + 0.66, zEscS + 0.02, zEscS + 0.06, yellowMat)

# ---- 二层平台与两侧走道 ----
box("hall_platform", xPlat0, xPlat1, GY, y2 - 0.04, zHallN, zHallS, tileMat, per=2.4)
box("hall_platform_floor", xPlat0, xPlat1, y2 - 0.04, y2, zHallN, zHallS, stoneMat)
for (z0, z1) in [(zHallN, zGalN), (zGalS, zHallS)]:
    box("hall_gallery_wall", xW, xPlat0, GY, ySlab, z0, z1, tileMat, per=2.4)
    box("hall_gallery_slab", xCol1, xPlat0, ySlab, y2, z0, z1, whiteMat)
    col("col_hall_gallery", xCol1, xPlat1, z0, z1, y2)
for (z, s) in [(zGalN, -1), (zGalS, 1)]:
    zc = z + s * 0.06
    box("hall_gallery_upstand", xCol1, xPlat0, y2, y2 + 0.9, zc - 0.06, zc + 0.06, whiteMat)
    box("hall_gallery_glass", xCol1, xPlat0, y2 + 0.9, y2 + 1.9, zc - 0.02, zc + 0.02, glassMat)
    box("hall_gallery_rail", xCol1, xPlat0, y2 + 1.9, y2 + 1.96, zc - 0.04, zc + 0.04, steelMat)

# ---- 玻璃幕墙与主体 ----
panel("hall_curtain_wall", zHallS - zHallN, yRoof - y2, xPlat1 - 0.02, (y2 + yRoof) / 2,
      (zHallN + zHallS) / 2, cwMat, "W", tu=1.5, tv=2.0)
for z in [66.4, 68.05, 69.7]:
    box("hall_cw_door_post", xPlat1 - 0.1, xPlat1 - 0.02, y2, y2 + 2.7, z - 0.06, z + 0.06, darkMat)
box("hall_cw_door_head", xPlat1 - 0.1, xPlat1 - 0.02, y2 + 2.64, y2 + 2.76, 66.34, 69.76, darkMat)
box("hall_body", xPlat1, xBack, GY, yRoof, zHallN, zHallS, tileMat, per=2.4)
for (z0, z1) in [[62.2, 64.4], [65.4, 67.6], [68.5, 70.7], [71.7, 73.9], [57.8, 60.2], [75.9, 78.3]]:
    for (ya, yb) in [[5.6, 8.2], [9.6, 12.2], [13.6, 16.2]]:
        panel("hall_east_window", z1 - z0, yb - ya, xBack + 0.03, (ya + yb) / 2,
              (z0 + z1) / 2, darkGlassMat, "E")

# ---- 玻璃采光顶：深色框架 + 白色斜梁 ----
box("hall_skylight_glass", xCol1, xPlat1, yRoof, yRoof + 0.08, zHallN, zHallS, skyGlassMat)
for i in range(11):
    x = xCol1 + (xPlat1 - xCol1) * i / 10.0
    box("hall_skylight_mullion_x", x - 0.05, x + 0.05, yRoof - 0.06, yRoof + 0.1, zHallN, zHallS, darkMat)
for i in range(7):
    z = zHallN + (zHallS - zHallN) * i / 6.0
    box("hall_skylight_mullion_z", xCol1, xPlat1, yRoof - 0.06, yRoof + 0.1, z - 0.05, z + 0.05, darkMat)
diag("hall_skylight_beam", xCol1 + 0.3, zHallN + 0.3, xPlat1 - 0.3, zHallS - 0.3, yRoof - 0.35, 0.5, 0.34, whiteMat)
diag("hall_skylight_beam", xCol1 + 0.3, zHallS - 0.3, xPlat1 - 0.3, zHallN + 0.3, yRoof - 0.35, 0.5, 0.34, whiteMat)
box("hall_skylight_edge_n", xCol1, xPlat1, yRoof - 0.55, yRoof, zHallN, zHallN + 0.4, whiteMat)
box("hall_skylight_edge_s", xCol1, xPlat1, yRoof - 0.55, yRoof, zHallS - 0.4, zHallS, whiteMat)
box("hall_skylight_edge_w", xCol1 - 0.1, xCol1 + 0.4, yRoof - 0.55, yRoof, zHallN, zHallS, whiteMat)

# ---- 屋面与女儿墙 ----
box("hall_roof_n", xW, xBack, yRoof, yRoof + 0.06, zN, zHallN, roofMat)
box("hall_roof_s", xW - 0.4, xBack, yRoof, yRoof + 0.06, zHallS, zS, roofMat)
box("hall_roof_body", xPlat1, xBack, yRoof, yRoof + 0.06, zHallN, zHallS, roofMat)
box("hall_parapet_n", xW, xBack, yRoof, yRoof + 0.5, zN, zN + 0.25, whiteMat)
box("hall_parapet_s", xW - 0.4, xBack, yRoof, yRoof + 0.5, zS - 0.25, zS, whiteMat)
box("hall_parapet_e", xBack - 0.25, xBack, yRoof, yRoof + 0.5, zN, zS, whiteMat)
box("hall_parapet_wn", xW, xW + 0.25, yRoof, yRoof + 0.5, zN, zHallN, whiteMat)
box("hall_parapet_ws", xW - 0.4, xW - 0.15, yRoof, yRoof + 0.5, zHallS, zS, whiteMat)

# ---- 红色横幅与黄色警示牌 ----
bz, byy, bw, bh = 75.65, 3.9, 0.95, 0.42
box("hall_banner", xW - 0.05, xW - 0.03, byy - bh / 2, byy + bh / 2, bz - bw / 2, bz + bw / 2, bannerMat)
box("hall_banner_border_t", xW - 0.056, xW - 0.05, byy + bh / 2 - 0.035, byy + bh / 2 - 0.015, bz - bw / 2 + 0.015, bz + bw / 2 - 0.015, bannerBorderMat)
box("hall_banner_border_b", xW - 0.056, xW - 0.05, byy - bh / 2 + 0.015, byy - bh / 2 + 0.035, bz - bw / 2 + 0.015, bz + bw / 2 - 0.015, bannerBorderMat)
box("hall_banner_border_l", xW - 0.056, xW - 0.05, byy - bh / 2 + 0.015, byy + bh / 2 - 0.015, bz - bw / 2 + 0.015, bz - bw / 2 + 0.035, bannerBorderMat)
box("hall_banner_border_r", xW - 0.056, xW - 0.05, byy - bh / 2 + 0.015, byy + bh / 2 - 0.015, bz + bw / 2 - 0.035, bz + bw / 2 - 0.015, bannerBorderMat)
text("hall_banner_text", "勤学笃行", 0.2, xW - 0.053, byy, bz, bannerTextMat)

wz, wy, ws = 75.65, 1.35, 0.62
box("hall_warning_sign", xW - 0.05, xW - 0.03, wy - ws / 2, wy + ws / 2, wz - ws / 2, wz + ws / 2, warnMat)
tri("hall_warning_tri", [
    (xW - 0.053, wy + ws / 2 - 0.126, wz),
    (xW - 0.053, wy + ws / 2 - 0.431, wz - 0.184),
    (xW - 0.053, wy + ws / 2 - 0.431, wz + 0.184),
], warnBlackMat)
text("hall_warning_text", "!", 0.19, xW - 0.056, wy + ws / 2 - 0.339, wz, warnMat)

# ---- 门前红黄警示桩与黑色路灯 ----
bollardX, by = -187.0, -1.25
red_items, yel_items = [], []
for i in range(11):
    z = 58.4 + i * 1.93
    red_items.append((bollardX, z, by, by + 0.86, 0.07))
    yel_items.append((bollardX, z, by + 0.3, by + 0.42, 0.076))
    yel_items.append((bollardX, z, by + 0.56, by + 0.68, 0.076))
cyls("hall_bollard_red", red_items, redMat)
cyls("hall_bollard_yellow", yel_items, yellowMat)
lampX, lampZ = -186.3, 64.6
cone("hall_lamp_post", lampX, lampZ, by, by + 3.6, 0.09, 0.07, blackMat)
box("hall_lamp_head", lampX - 0.2, lampX + 0.2, by + 3.6, by + 4.05, lampZ - 0.2, lampZ + 0.2, lampMat)
box("hall_lamp_cap", lampX - 0.26, lampX + 0.26, by + 4.05, by + 4.13, lampZ - 0.26, lampZ + 0.26, blackMat)

# ---- 其余碰撞盒（整体体块）----
col("col_hall_wing_n", xW, xBack, zN, zHallN, yRoof)
col("col_hall_wing_s_n", xW, xBack, zHallS, zArcN, yRoof)
col("col_hall_wing_s_s", xW, xBack, zArcS, zS, yRoof)
col("col_hall_body", xPlat1, xBack, zHallN, zHallS, yRoof)
col("col_hall_platform", xPlat0, xPlat1, zHallN, zHallS, y2)

# ================= 保存与导出 =================
blend_path = os.path.join(OUT_DIR, "complex_hall.blend")
glb_path = os.path.join(OUT_DIR, "complex_hall.glb")
try:
    bpy.ops.file.pack_all()
except Exception as e:
    print("pack_all 失败:", e)
bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
try:
    bpy.ops.export_scene.gltf(
        filepath=glb_path, export_format='GLB', use_selection=False,
        export_apply=False, export_yup=True, export_texcoords=True,
        export_normals=True, export_materials='EXPORT', export_image_format='AUTO',
        export_cameras=False, export_lights=False)
except Exception as e:
    print("完整参数导出失败，改用最简参数:", e)
    bpy.ops.export_scene.gltf(filepath=glb_path, export_format='GLB')

print("=== 完成 ===")
print("blend:", blend_path, os.path.getsize(blend_path))
print("glb  :", glb_path, os.path.getsize(glb_path))
print("对象数:", len(bpy.data.objects), " 碰撞盒:", len(COL.objects))

# ================= 可选预览渲染 =================
if RENDER:
    try:
        scene.render.engine = 'CYCLES'
        scene.cycles.device = 'CPU'
        scene.cycles.samples = 32
        scene.render.resolution_x = 1280
        scene.render.resolution_y = 800
        world = bpy.data.worlds.new("w")
        scene.world = world
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        bg.inputs[0].default_value = (0.55, 0.68, 0.85, 1.0)
        bg.inputs[1].default_value = 1.0
        sun = bpy.data.lights.new("sun", 'SUN')
        sun.energy = 3.0
        so = bpy.data.objects.new("sun", sun)
        scene.collection.objects.link(so)
        so.rotation_euler = (math.radians(55), 0.0, math.radians(-60))
        cam_data = bpy.data.cameras.new("cam")
        cam_data.lens = 26
        cam = bpy.data.objects.new("cam", cam_data)
        scene.collection.objects.link(cam)
        scene.camera = cam
        COL.hide_render = True

        def shoot(fname, eye, target):
            e = Vector((eye[0], -eye[2], eye[1]))
            t = Vector((target[0], -target[2], target[1]))
            cam.location = e
            cam.rotation_euler = (t - e).normalized().to_track_quat('-Z', 'Y').to_euler()
            scene.render.filepath = os.path.join(OUT_DIR, fname)
            bpy.ops.render.render(write_still=True)

        shoot("blender_front.png", (-208, 8, 68), (-170, 6, 68))
        shoot("blender_aerial.png", (-215, 45, 40), (-170, 5, 68))
        print("预览渲染完成")
    except Exception as e:
        print("预览渲染失败:", e)
