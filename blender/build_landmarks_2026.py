# -*- coding: utf-8 -*-
"""
河北化院 3D 校园 · 地标焕新包（2026-12-29）—— Blender 建模脚本

用法:
    /opt/python3.11/bin/python3.11 build_landmarks_2026.py -- <输出目录>

产出:
    <输出目录>/campus_landmarks.glb   给网页用的模型（含 col_* 碰撞盒）
    <输出目录>/campus_landmarks.blend 工程文件
    <输出目录>/textures/*.png         贴图

内容（均为对照用户 2026-12-29 提供的两段航拍视频还原）:
    1. 综合实训中心 csm_*   : x[319.6,422.5] z[12.4,72.2]，白石材格网 + 竖向条窗 +
                              三跨高大玻璃幕墙 + 底层架空方形门洞 + 东端玻璃塔
    2. 创新创业基地 cie_*   : x[329.5,426.1] z[111.1,178.1]，西侧巨型门框（可穿行）+
                              南北两翼 + 东端连接体 + 中央庭院，白石材格网 + 竖条窗
    3. 气膜体育馆 dome2_*   : 膜面 3 条青蓝条带 + 东侧两层「体育部」附楼（横幅、门厅）+
                              红色围栏
    4. 南湖湖心亭 pav2_*    : 六角红顶飞檐亭 + 白色圆台 + 5 处荷花形喷泉

坐标约定:
    校园本地坐标 (x 东, y 上, z 南)  ->  Blender (x, -z, y)
    导出 glb 时 Blender Z-up 转 Y-up，回到校园坐标，网页里直接挂在校园模型下。
"""
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT_DIR = os.path.abspath(argv[0]) if argv else os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
TEX_DIR = os.path.join(OUT_DIR, "textures")
os.makedirs(TEX_DIR, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'

VIS = bpy.data.collections.new("地标焕新")
COL = bpy.data.collections.new("碰撞")
scene.collection.children.link(VIS)
scene.collection.children.link(COL)

GY = -1.6  # 校园地面高度

# ================= 颜色 & 贴图 =================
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

# 白色细瓷砖（综合实训中心）：4×4 块 / 张，一块 1.2m → 一张 4.8m
def draw_tile_light(arr, w, h):
    arr[:, :, :3] = hex_srgb(0x9aa1a8)  # 灰缝
    rng = np.random.default_rng(20261229)
    n = 4
    s = w // n
    for r in range(n):
        for c in range(n):
            v = 230 + int(rng.integers(-5, 5))
            base = np.array([v - 1, v, v + 1]) / 255.0
            arr[r * s + 3:(r + 1) * s - 3, c * s + 3:(c + 1) * s - 3, :3] = base
    # 轻微高光
    arr[h // 2:, :, :3] *= 0.985

# 暖白小瓷砖（创新创业基地）：3×3 块 / 张，一块 1.5m → 一张 4.5m
def draw_tile_warm(arr, w, h):
    arr[:, :, :3] = hex_srgb(0xb2aea6)
    rng = np.random.default_rng(8877)
    n = 3
    s = w // n
    for r in range(n):
        for c in range(n):
            v = 236 + int(rng.integers(-4, 4))
            base = np.array([v, v - 1, v - 5]) / 255.0
            arr[r * s + 3:(r + 1) * s - 3, c * s + 3:(c + 1) * s - 3, :3] = base

# 玻璃幕墙：一格 1.5m × 2.25m（256×384），竖向渐变 + 反射云带 + 竖梃/窗槛
def draw_curtain(arr, w, h):
    sky_top, sky_mid, glass_bot = (173, 196, 214), (108, 140, 166), (52, 76, 98)
    for y in range(h):
        t = (y + 0.5) / h          # 0 底 → 1 顶
        if t > 0.55:
            k = (t - 0.55) / 0.45
            col = tuple((sky_mid[j] + (sky_top[j] - sky_mid[j]) * k) / 255.0 for j in range(3))
        else:
            k = t / 0.55
            col = tuple((glass_bot[j] + (sky_mid[j] - glass_bot[j]) * k) / 255.0 for j in range(3))
        arr[y, :, :3] = col
    # 水平方向柔和亮带（像相邻玻璃反射的云），不形成斜纹
    for y in range(int(h * 0.30), int(h * 0.46)):
        k = 1.0 - abs((y - h * 0.38) / (h * 0.08))
        arr[y, :, :3] = arr[y, :, :3] * (1 - 0.16 * k) + 0.16 * k
    # 中偏左一条竖向柔光
    xs = np.linspace(0, 1, w)[None, :, None]
    band = np.exp(-((xs - 0.34) / 0.16) ** 2) * 0.10
    arr[:, :, :3] = np.clip(arr[:, :, :3] + band * np.array([1.0, 1.0, 1.0])[None, None, :], 0, 1)
    # 竖梃 + 层间窗槛墙
    arr[:, 0:11, :3] = hex_srgb(0x1d252c)
    arr[:, w - 4:w, :3] = hex_srgb(0x1d252c)
    arr[0:34, :, :3] = hex_srgb(0x28313a)   # 窗槛墙（楼板位置）
    arr[34:37, :, :3] = hex_srgb(0x6d7a86)
    arr[h - 7:h, :, :3] = hex_srgb(0x1d252c)
    arr[:, 0:2, :3] = hex_srgb(0x4d5b68)

# 深色竖条窗玻璃：一格 1.5m × 2.25m，竖向渐变 + 柔和反光，不做斜纹
def draw_glass_dark(arr, w, h):
    top, bot = (116, 142, 162), (37, 51, 64)
    for y in range(h):
        t = (y + 0.5) / h
        col = tuple((bot[j] + (top[j] - bot[j]) * (t ** 1.7)) / 255.0 for j in range(3))
        arr[y, :, :3] = col
    xs = np.linspace(0, 1, w)[None, :, None]
    band = np.exp(-((xs - 0.42) / 0.20) ** 2) * 0.12
    arr[:, :, :3] = np.clip(arr[:, :, :3] + band, 0, 1)
    arr[:, 0:5, :3] = hex_srgb(0x161d24)
    arr[:, w - 3:w, :3] = hex_srgb(0x161d24)
    arr[0:5, :, :3] = hex_srgb(0x161d24)
    arr[h - 6:h, :, :3] = hex_srgb(0x161d24)
    arr[0:3, :, :3] = hex_srgb(0x161d24)

IMG_TILE_L = make_image("lm_tile_light", 512, 512, draw_tile_light)
IMG_TILE_W = make_image("lm_tile_warm", 512, 512, draw_tile_warm)
IMG_CURTAIN = make_image("lm_curtain", 256, 384, draw_curtain)
IMG_GLASS = make_image("lm_glass", 128, 256, draw_glass_dark)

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
    # 默认双面（glTF doubleSided=true），方便薄板/屋顶在网页里两面可见
    m.use_backface_culling = False
    return m

tileL = make_mat("lm_tile_light", rough=0.72, metal=0.02, img=IMG_TILE_L)
tileW = make_mat("lm_tile_warm", rough=0.74, metal=0.02, img=IMG_TILE_W)
curtain = make_mat("lm_curtain", rough=0.18, metal=0.25, img=IMG_CURTAIN, emit_img=True, emit_strength=0.34)
glassDark = make_mat("lm_glass", rough=0.22, metal=0.2, img=IMG_GLASS, emit_img=True, emit_strength=0.18)
white = make_mat("lm_white", 0xf2f2ee, rough=0.62, metal=0.03)
whiteWarm = make_mat("lm_whitewarm", 0xe9e5da, rough=0.7)
roofGrey = make_mat("lm_roof", 0x9a9fa5, rough=0.92)
roofBox = make_mat("lm_roofbox", 0x8e959c, rough=0.78, metal=0.12)
roofDark = make_mat("lm_roofdark", 0x6f757c, rough=0.8)
greenRoof = make_mat("lm_greenroof", 0x5c9a4a, rough=0.95)
pave = make_mat("lm_pave", 0xb9bcc0, rough=0.92)
dark = make_mat("lm_dark", 0x343a41, rough=0.6, metal=0.2)
signRed = make_mat("lm_signred", 0xb3261e, rough=0.6)
bannerRed = make_mat("lm_banner", 0xb8261d, rough=0.7)
bannerText = make_mat("lm_bannertext", 0xffd95a, rough=0.6, emit=0xffd24a, emit_strength=0.15)
railRed = make_mat("lm_redrail", 0xd0442e, rough=0.55, metal=0.1)

# 气膜馆条带
stripe1 = make_mat("lm_stripe", 0x1e9cbd, rough=0.34, metal=0.0, emit=0x1e9cbd, emit_strength=0.10)
stripe2 = make_mat("lm_stripe_hi", 0x63c8d8, rough=0.3, metal=0.0, emit=0x63c8d8, emit_strength=0.14)

# 湖心亭
pavRed = make_mat("lm_pav_red", 0xa72820, rough=0.62)
pavCol = make_mat("lm_pav_col", 0x7a2b21, rough=0.55, metal=0.05)
pavGold = make_mat("lm_pav_gold", 0xd9b04a, rough=0.32, metal=0.7)
pavCream = make_mat("lm_pav_cream", 0xefe6d2, rough=0.7)
pavCeil = make_mat("lm_pav_ceil", 0x5b2a22, rough=0.75)
pavStone = make_mat("lm_pav_stone", 0xe4e0d6, rough=0.85)
pavWood = make_mat("lm_pav_wood", 0x8a3b2a, rough=0.6)
fountain = make_mat("lm_fountain", 0xe9f8f2, rough=0.25, emit=0xa9e6da, emit_strength=0.42)

FONT = None
for fp in [r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\simhei.ttf",
           "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
           "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"]:
    if os.path.exists(fp):
        try:
            FONT = bpy.data.fonts.load(fp)
            print("字体:", fp)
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

def _uv(bm, pu=None, pv=None):
    bm.normal_update()
    uvl = bm.loops.layers.uv.verify()
    pu = pu or 1.0
    pv = pv or pu
    for f in bm.faces:
        n = f.normal
        for lp in f.loops:
            co = lp.vert.co
            if abs(n.x) > 0.5:
                u, v = (-co.y if n.x < 0 else co.y), co.z
            elif abs(n.y) > 0.5:
                u, v = (co.x if n.y < 0 else -co.x), co.z
            else:
                u, v = co.x, co.y
            lp[uvl].uv = (u / pu, v / pv)

def box(name, x0, x1, y0, y1, z0, z1, mat, pu=None, pv=None):
    bm = bmesh.new()
    _cube(bm, x0, x1, y0, y1, z0, z1)
    _uv(bm, pu, pv)
    return new_obj(name, bm, [mat])

def boxes(name, items, mat, pu=None, pv=None):
    bm = bmesh.new()
    for (x0, x1, y0, y1, z0, z1) in items:
        _cube(bm, x0, x1, y0, y1, z0, z1)
    _uv(bm, pu, pv)
    return new_obj(name, bm, [mat])

def cyls(name, items, mat, segs=12, uv=False):
    """items: (cx, cz, y0, y1, r)"""
    bm = bmesh.new()
    for (cx, cz, y0, y1, r) in items:
        ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                                    radius1=r, radius2=r, depth=(y1 - y0))
        bmesh.ops.translate(bm, verts=ret["verts"], vec=(cx, -cz, (y0 + y1) / 2.0))
    if uv:
        _uv(bm)
    return new_obj(name, bm, [mat])

def cone(name, cx, cz, y0, y1, r_bot, r_top, mat, segs=16):
    bm = bmesh.new()
    ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                                radius1=r_bot, radius2=r_top, depth=(y1 - y0))
    bmesh.ops.translate(bm, verts=ret["verts"], vec=(cx, -cz, (y0 + y1) / 2.0))
    _uv(bm)
    return new_obj(name, bm, [mat])

def sphere(name, cx, cz, yc, r, mat, segs=12, rings=8):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=r)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(cx, -cz, yc))
    return new_obj(name, bm, [mat])

def beam(name, xa, za, xb, zb, yc, hh, dd, mat):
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

def tube(name, pa, pb, r, mat, segs=8):
    """校园坐标 pa=(x,y,z) -> pb 的圆柱"""
    va = Vector((pa[0], -pa[2], pa[1]))
    vb = Vector((pb[0], -pb[2], pb[1]))
    d = vb - va
    bm = bmesh.new()
    ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                                radius1=r, radius2=r, depth=d.length)
    q = d.normalized().to_track_quat('Z', 'Y')
    mat4 = Matrix.Translation((va + vb) / 2.0) @ q.to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=mat4, verts=ret["verts"])
    return new_obj(name, bm, [mat])

def mesh_obj(name, verts, faces, mat, uvs=None):
    """verts: 校园坐标 (x,y,z) 列表；faces: 顶点索引环"""
    bm = bmesh.new()
    vs = [bm.verts.new((p[0], -p[2], p[1])) for p in verts]
    uvl = bm.loops.layers.uv.verify()
    for fi, f in enumerate(faces):
        try:
            face = bm.faces.new([vs[i] for i in f])
        except Exception:
            continue
        if uvs:
            for lp, uv in zip(face.loops, uvs[fi]):
                lp[uvl].uv = uv
    return new_obj(name, bm, [mat])

def text(name, body, size, x, y, z, mat, facing="W", extrude=0.012):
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
        # 面朝 -x（西），文字从左到右对应 z 增大方向（南）
        ob.matrix_world = Matrix(((0, 0, -1, x), (-1, 0, 0, -z), (0, 1, 0, y), (0, 0, 0, 1)))
    else:
        # 面朝 +x（东），文字从左到右对应 z 减小方向（北）
        ob.matrix_world = Matrix(((0, 0, 1, x), (1, 0, 0, -z), (0, 1, 0, y), (0, 0, 0, 1)))
    return ob

def col(name, x0, x1, z0, z1, top, bottom=None):
    b = GY - 0.3 if bottom is None else bottom
    bm = bmesh.new()
    _cube(bm, x0, x1, b, top, z0, z1)
    _uv(bm)
    return new_obj(name, bm, [], COL)

# ============================================================
# 1. 综合实训中心  x[319.6,422.5] z[12.4,72.2] top 22.6
# ============================================================
CS = dict(x0=319.6, x1=422.5, z0=12.4, z1=72.2, top=22.6)
CX0, CX1, CZ0, CZ1, CTOP = CS["x0"], CS["x1"], CS["z0"], CS["z1"], CS["top"]
OP_X0, OP_X1, OP_TOP, OP_BACK = 377.0, 392.5, 8.6, 63.5   # 底层方形贯通门洞
TL = 4.8      # tile_light 一张 4.8m
CU, CV = 1.5, 2.25  # 幕墙一格
GU, GV = 1.5, 2.25  # 竖条窗一格

# 主体：左段 / 右段 / 门洞上方 / 门洞后实体
box("csm_left", CX0, OP_X0, GY, CTOP, CZ0, CZ1, tileL, TL)
box("csm_right", OP_X1, CX1, GY, CTOP, CZ0, CZ1, tileL, TL)
box("csm_bridge", OP_X0, OP_X1, OP_TOP, CTOP, CZ0, CZ1, tileL, TL)
box("csm_back", OP_X0, OP_X1, GY, OP_TOP, CZ0, OP_BACK, tileL, TL)
# 门洞：地面 / 吊顶 / 内退玻璃门厅
box("csm_portal_floor", OP_X0, OP_X1, GY - 0.02, GY + 0.10, OP_BACK, CZ1 + 0.6, pave)
box("csm_portal_ceil", OP_X0, OP_X1, OP_TOP - 0.14, OP_TOP, OP_BACK, CZ1 + 0.3, whiteWarm)
box("csm_portal_lobby", OP_X0 + 0.6, OP_X1 - 0.6, GY + 0.12, OP_TOP - 0.16, OP_BACK + 0.02, OP_BACK + 0.16, glassDark, 2.0, 2.4)
box("csm_portal_frame_l", OP_X0, OP_X0 + 0.35, GY, OP_TOP, CZ1 - 0.05, CZ1 + 0.16, white)
box("csm_portal_frame_r", OP_X1 - 0.35, OP_X1, GY, OP_TOP, CZ1 - 0.05, CZ1 + 0.16, white)
# 底层门洞内的滑动门（贴在门厅玻璃上）
box("csm_portal_door", OP_X0 + 5.4, OP_X1 - 5.4, GY + 0.12, GY + 3.2, OP_BACK + 0.16, OP_BACK + 0.26, dark)
box("csm_portal_lobby_mull", (OP_X0 + OP_X1) / 2 - 0.08, (OP_X0 + OP_X1) / 2 + 0.08, GY + 0.12, OP_TOP - 0.16, OP_BACK + 0.16, OP_BACK + 0.24, dark)

# 南立面（z=72.2）：左侧 4 条竖向玻璃条窗 + 底层通长玻璃 + 雨棚
south = []
for xc in (332.6, 339.1, 345.6, 352.1):
    south.append((xc - 0.75, xc + 0.75, 4.4, 21.3, CZ1 - 0.02, CZ1 + 0.14))
boxes("csm_s_slots", south, glassDark, GU, GV)
box("csm_s_ground", 323.0, 364.0, GY + 0.3, 2.9, CZ1 - 0.02, CZ1 + 0.12, glassDark, 2.2, 2.4)
box("csm_s_canopy", 321.8, 365.2, 3.0, 3.32, CZ1, CZ1 + 1.35, white)
box("csm_s_band", 323.0, 364.0, 2.9, 4.4, CZ1 - 0.01, CZ1 + 0.10, tileL, TL)

# 南立面：门洞上方大玻璃幕墙（y 9.0~21.4）
box("csm_s_curtain", OP_X0 + 0.55, OP_X1 - 0.55, 9.05, 21.35, CZ1 - 0.02, CZ1 + 0.16, curtain, CU, CV)
for nm, xa, xb in [("csm_s_cf_l", OP_X0, OP_X0 + 0.55), ("csm_s_cf_r", OP_X1 - 0.55, OP_X1)]:
    box(nm, xa, xb, OP_TOP, 21.85, CZ1 - 0.02, CZ1 + 0.24, white)
box("csm_s_cf_top", OP_X0, OP_X1, 21.35, 21.95, CZ1 - 0.02, CZ1 + 0.24, white)
# 幕墙内透出的水平楼板线（浅色横带）
for yy in (12.2, 15.1, 18.0):
    box("csm_s_cf_h%d" % int(yy), OP_X0 + 0.55, OP_X1 - 0.55, yy, yy + 0.14, CZ1 + 0.16, CZ1 + 0.22, whiteWarm)

# 东南角玻璃塔（南立面东端通高玻璃 + 屋顶以上塔身）
box("csm_s_tower_glass", 402.0, 421.4, GY + 0.3, 26.9, CZ1 - 0.02, CZ1 + 0.16, curtain, CU, CV)
box("csm_s_tower_fl", 401.3, 402.0, GY, 27.4, CZ1 - 0.05, CZ1 + 0.25, white)
box("csm_s_tower_fr", 421.4, 422.5, GY, 27.4, CZ1 - 0.05, CZ1 + 0.25, white)
box("csm_tower_body", 402.0, 421.4, CTOP, 27.4, 43.0, CZ1, curtain, CU, CV)
box("csm_tower_cap", 401.3, 422.5, 27.4, 27.95, 42.3, CZ1 + 0.25, white)

# 东立面（x=422.5）
box("csm_e_curtain", CX1 - 0.02, CX1 + 0.14, 3.2, 21.3, 19.0, 43.0, curtain, CU, CV)
box("csm_e_ground", CX1 - 0.02, CX1 + 0.12, GY + 0.3, 2.9, 16.0, 68.0, glassDark, 2.2, 2.4)
box("csm_e_canopy", CX1, CX1 + 1.3, 3.0, 3.32, 15.2, 69.0, white)
box("csm_e_band", CX1 - 0.01, CX1 + 0.10, 2.9, 4.4, 16.0, 68.0, tileL, TL)
# 东立面北段竖条窗
east = []
for zc in (49.5, 56.0, 62.5, 67.5):
    east.append((CX1 - 0.02, CX1 + 0.14, 4.6, 21.0, zc - 0.7, zc + 0.7))
boxes("csm_e_slots", east, glassDark, GU, GV)

# 西立面（x=319.6）：一整条大玻璃带 + 底层通长玻璃
box("csm_w_curtain", CX0 - 0.14, CX0 + 0.02, 3.4, 21.3, 20.0, 41.0, curtain, CU, CV)
box("csm_w_frame_t", CX0 - 0.2, CX0 + 0.04, 21.3, 21.9, 19.2, 41.8, white)
box("csm_w_ground", CX0 - 0.12, CX0 + 0.02, GY + 0.3, 2.9, 16.0, 68.0, glassDark, 2.2, 2.4)
box("csm_w_canopy", CX0 - 1.25, CX0, 3.0, 3.32, 15.2, 69.0, white)
box("csm_w_band", CX0 - 0.10, CX0 + 0.01, 2.9, 3.4, 16.0, 68.0, tileL, TL)
west = []
for zc, w in [(46.5, 0.9), (53.0, 1.4), (59.5, 1.4), (65.5, 1.4)]:
    west.append((CX0 - 0.13, CX0 + 0.01, 4.4, 21.0, zc - w / 2, zc + w / 2))
boxes("csm_w_slots", west, glassDark, GU, GV)

# 北立面（z=12.4）：6 条竖窗 + 底层通长玻璃
north = []
for xc in (331.0, 346.0, 361.0, 380.0, 396.0, 411.0):
    north.append((xc - 0.75, xc + 0.75, 4.4, 21.2, CZ0 - 0.14, CZ0 + 0.02))
boxes("csm_n_slots", north, glassDark, GU, GV)
box("csm_n_ground", 325.0, 417.0, GY + 0.3, 2.9, CZ0 - 0.12, CZ0 + 0.02, glassDark, 2.2, 2.4)
box("csm_n_band", 325.0, 417.0, 2.9, 4.4, CZ0 - 0.10, CZ0 + 0.01, tileL, TL)

# 屋顶：女儿墙 + 屋面层 + 设备
box("csm_roofslab", CX0 + 0.4, CX1 - 0.4, CTOP - 0.05, CTOP + 0.10, CZ0 + 0.4, CZ1 - 0.4, roofGrey)
para = [
    (CX0, CX1, CTOP, CTOP + 1.05, CZ0, CZ0 + 0.45),
    (CX0, CX1, CTOP, CTOP + 1.05, CZ1 - 0.45, CZ1),
    (CX0, CX0 + 0.45, CTOP, CTOP + 1.05, CZ0, CZ1),
    (CX1 - 0.45, CX1, CTOP, CTOP + 1.05, CZ0, CZ1),
]
box("csm_parapet", *para[0], white)
box("csm_parapet_n", *para[1], white)
box("csm_parapet_w", *para[2], white)
box("csm_parapet_e", *para[3], white)
equip = []
for (xa, xb, za, zb, hh) in [
    (326.0, 337.0, 20.0, 27.0, 1.5), (345.0, 355.0, 20.0, 26.0, 1.2),
    (362.0, 373.0, 22.0, 29.0, 1.7), (382.0, 395.0, 19.0, 27.0, 1.4),
    (326.0, 339.0, 45.0, 53.0, 1.4), (350.0, 363.0, 50.0, 57.0, 1.6),
    (372.0, 385.0, 46.0, 55.0, 1.2), (393.0, 399.0, 34.0, 40.0, 1.9),
    (350.0, 360.0, 36.0, 41.0, 1.1), (330.0, 339.0, 34.0, 39.0, 1.0),
]:
    equip.append((xa, xb, CTOP + 0.10, CTOP + hh, za, zb))
boxes("csm_roof_equip", equip, roofBox)
box("csm_roof_skylight", OP_X0 + 2.0, OP_X1 - 2.0, CTOP + 0.10, CTOP + 0.55, 32.0, 38.0, glassDark, 2.0, 2.0)

# 碰撞盒（门洞留空）
col("col_csm_left", CX0, OP_X0, CZ0, CZ1, CTOP + 1.2)
col("col_csm_right", OP_X1, CX1, CZ0, CZ1, CTOP + 1.2)
col("col_csm_back", OP_X0, OP_X1, CZ0, OP_BACK, CTOP + 1.2)

# ============================================================
# 2. 创新创业基地  x[329.5,426.1] z[111.1,178.1] top 22.6
# ============================================================
IX0, IX1, IZ0, IZ1, ITOP = 329.5, 426.1, 111.1, 178.1, 22.6
GATE_X1 = 340.5
OP_Z0, OP_Z1, BEAM_BOT = 124.0, 165.1, 15.0   # 巨型门框洞口
WN_X0, WN_Z1 = 340.5, 127.1                   # 北翼 z 111.1..127.1
WS_X0, WS_Z0 = 340.5, 162.1                   # 南翼 z 162.1..178.1
REAR_X0 = 408.1                               # 东端连接体 x 408.1..426.1
TW = 4.5      # tile_warm 一张 4.5m

# 门框：北墩 / 南墩 / 顶梁
box("cie_gate_n", IX0, GATE_X1, GY, ITOP, IZ0, OP_Z0, tileW, TW)
box("cie_gate_s", IX0, GATE_X1, GY, ITOP, OP_Z1, IZ1, tileW, TW)
box("cie_gate_beam", IX0, GATE_X1, BEAM_BOT, ITOP, IZ0, IZ1, tileW, TW)
box("cie_gate_soffit", IX0 + 0.1, GATE_X1 - 0.1, BEAM_BOT - 0.10, BEAM_BOT + 0.01, OP_Z0, OP_Z1, whiteWarm)
# 门框朝向校园（西立面 x=329.5）的大字 + 门墩竖窗
text("cie_sign", "创新创业基地", 2.15, IX0 - 0.16, 18.9, (OP_Z0 + OP_Z1) / 2, signRed, "W", extrude=0.06)
for (xa, xb) in [(IX0 - 0.14, IX0 + 0.02), (GATE_X1 - 0.02, GATE_X1 + 0.14)]:
    sl = []
    for zc in (114.2, 117.6, 120.9, 168.2, 171.4, 174.6):
        sl.append((xa, xb, 4.4, 21.2, zc - 0.6, zc + 0.6))
    boxes("cie_gate_slots_%s" % ("w" if xa < IX0 else "e"), sl, glassDark, GU, GV)

# 北翼 / 南翼 / 东端连接体
box("cie_wing_n", WN_X0, IX1, GY, ITOP, IZ0, WN_Z1, tileW, TW)
box("cie_wing_s", WS_X0, IX1, GY, ITOP, WS_Z0, IZ1, tileW, TW)
box("cie_rear", REAR_X0, IX1, GY, ITOP, WN_Z1, WS_Z0, tileW, TW)

# 院内立面（北翼 z=127.1 朝南；南翼 z=162.1 朝北）
slot_x = [345.5 + 6.4 * i for i in range(10)]
in_n = [(x - 0.75, x + 0.75, 4.4, 20.8, WN_Z1 - 0.02, WN_Z1 + 0.14) for x in slot_x]
in_s = [(x - 0.75, x + 0.75, 4.4, 20.8, WS_Z0 - 0.14, WS_Z0 + 0.02) for x in slot_x]
boxes("cie_in_n_slots", in_n, glassDark, GU, GV)
boxes("cie_in_s_slots", in_s, glassDark, GU, GV)
box("cie_in_n_ground", 343.0, 405.5, GY + 0.3, 2.9, WN_Z1 - 0.02, WN_Z1 + 0.12, glassDark, 2.2, 2.4)
box("cie_in_s_ground", 343.0, 405.5, GY + 0.3, 2.9, WS_Z0 - 0.12, WS_Z0 + 0.02, glassDark, 2.2, 2.4)
box("cie_in_n_band", 343.0, 405.5, 2.9, 4.4, WN_Z1 - 0.01, WN_Z1 + 0.10, tileW, TW)
box("cie_in_s_band", 343.0, 405.5, 2.9, 4.4, WS_Z0 - 0.10, WS_Z0 + 0.01, tileW, TW)

# 外墙立面：南外墙 z=178.1、北外墙 z=111.1
slot2 = [345.5 + 6.4 * i for i in range(12)] + [418.5]
out_s = [(x - 0.75, x + 0.75, 4.4, 20.8, IZ1 - 0.02, IZ1 + 0.14) for x in slot2]
out_n = [(x - 0.75, x + 0.75, 4.4, 20.8, IZ0 - 0.14, IZ0 + 0.02) for x in slot2]
boxes("cie_out_s_slots", out_s, glassDark, GU, GV)
boxes("cie_out_n_slots", out_n, glassDark, GU, GV)
box("cie_out_s_ground", 343.0, 423.0, GY + 0.3, 2.9, IZ1 - 0.02, IZ1 + 0.12, glassDark, 2.2, 2.4)
box("cie_out_n_ground", 343.0, 423.0, GY + 0.3, 2.9, IZ0 - 0.12, IZ0 + 0.02, glassDark, 2.2, 2.4)
box("cie_out_s_band", 343.0, 423.0, 2.9, 4.4, IZ1 - 0.01, IZ1 + 0.10, tileW, TW)
box("cie_out_n_band", 343.0, 423.0, 2.9, 4.4, IZ0 - 0.10, IZ0 + 0.01, tileW, TW)

# 东立面（x=426.1）竖条窗
east2 = []
for zc in (118.0, 124.4, 130.8, 137.2, 143.6, 150.0, 156.4, 162.8, 169.2):
    east2.append((IX1 - 0.02, IX1 + 0.14, 4.4, 20.8, zc - 0.75, zc + 0.75))
boxes("cie_e_slots", east2, glassDark, GU, GV)
box("cie_e_ground", IX1 - 0.02, IX1 + 0.12, GY + 0.3, 2.9, 114.5, 175.0, glassDark, 2.2, 2.4)
box("cie_e_band", IX1 - 0.01, IX1 + 0.10, 2.9, 4.4, 114.5, 175.0, tileW, TW)

# 东端连接体朝向庭院的立面（x=408.1）：大玻璃幕墙 + 门廊 + 雨棚
box("cie_rear_curtain", REAR_X0 - 0.16, REAR_X0 + 0.02, 2.6, 21.0, 134.5, 154.5, curtain, CU, CV)
box("cie_rear_cf_l", REAR_X0 - 0.22, REAR_X0 + 0.04, 2.0, 21.6, 133.6, 134.5, white)
box("cie_rear_cf_r", REAR_X0 - 0.22, REAR_X0 + 0.04, 2.0, 21.6, 154.5, 155.4, white)
box("cie_rear_cf_t", REAR_X0 - 0.22, REAR_X0 + 0.04, 21.0, 21.6, 133.6, 155.4, white)
box("cie_rear_door", REAR_X0 - 0.10, REAR_X0 + 0.02, GY + 0.3, 2.6, 137.0, 152.0, glassDark, 2.0, 2.4)
box("cie_rear_canopy", REAR_X0 - 4.3, REAR_X0, 4.85, 5.35, 135.0, 154.0, white)
cyls("cie_rear_cols", [(REAR_X0 - 3.9, 136.2, GY, 4.85, 0.42), (REAR_X0 - 3.9, 152.8, GY, 4.85, 0.42)], white, 16)

# 院内东南角玻璃塔（突出于庭院一侧）
box("cie_tower_glass", 401.8, REAR_X0, GY, 25.6, 153.8, WS_Z0, curtain, CU, CV)
box("cie_tower_cap", 401.2, REAR_X0 + 0.2, 25.6, 26.15, 153.2, WS_Z0 + 0.2, white)
box("cie_tower_edge", 401.2, 401.8, GY, 25.9, 153.2, 154.0, white)

# 庭院绿化 + 绿顶低层裙房 + 旗杆
box("cie_lawn_n", 343.0, 404.0, GY, GY + 0.16, WN_Z1 + 1.4, WN_Z1 + 5.6, greenRoof)
box("cie_lawn_s", 343.0, 401.0, GY, GY + 0.16, WS_Z0 - 5.6, WS_Z0 - 1.4, greenRoof)
box("cie_podium_s", 350.0, 398.0, GY, 3.6, WS_Z0 - 1.8, WS_Z0 + 1.4, tileW, TW)
box("cie_podium_s_green", 350.0, 398.0, 3.6, 3.9, WS_Z0 - 1.8, WS_Z0 + 1.4, greenRoof)
box("cie_podium_n", 382.0, 404.0, GY, 3.6, WN_Z1 - 1.4, WN_Z1 + 1.5, tileW, TW)
box("cie_podium_n_green", 382.0, 404.0, 3.6, 3.9, WN_Z1 - 1.4, WN_Z1 + 1.5, greenRoof)
# 低层裙房面向庭院的玻璃
box("cie_podium_s_glass", 353.0, 395.0, GY + 0.3, 2.8, WS_Z0 - 1.90, WS_Z0 - 1.78, glassDark, 2.0, 2.4)
box("cie_podium_n_glass", 385.0, 401.0, GY + 0.3, 2.8, WN_Z1 + 1.62, WN_Z1 + 1.74, glassDark, 2.0, 2.4)
# 旗杆 4 根（门框内侧）
poles = [(343.2, 132.5), (343.2, 139.0), (343.2, 145.5), (343.2, 152.0)]
cyls("cie_poles", [(x, z, GY, 8.4, 0.07) for (x, z) in poles], white, 8)
flag_boxes = [(x - 0.04, x + 0.04, 7.2, 8.2, z + 0.06, z + 1.5) for (x, z) in poles]
boxes("cie_flags", flag_boxes, signRed)

# 屋顶：女儿墙、屋面、绿化、设备
box("cie_roof_n", WN_X0 + 0.3, IX1 - 0.3, ITOP - 0.05, ITOP + 0.10, IZ0 + 0.3, WN_Z1 - 0.3, roofGrey)
box("cie_roof_s", WS_X0 + 0.3, IX1 - 0.3, ITOP - 0.05, ITOP + 0.10, WS_Z0 + 0.3, IZ1 - 0.3, roofGrey)
box("cie_roof_r", REAR_X0 + 0.3, IX1 - 0.3, ITOP - 0.05, ITOP + 0.10, WN_Z1 + 0.3, WS_Z0 - 0.3, roofGrey)
box("cie_roof_gate", IX0 + 0.3, GATE_X1 - 0.3, ITOP - 0.05, ITOP + 0.10, IZ0 + 0.3, IZ1 - 0.3, roofGrey)
box("cie_green_n", 356.0, 404.0, ITOP + 0.10, ITOP + 0.22, 114.0, 122.0, greenRoof)
box("cie_green_s", 356.0, 404.0, ITOP + 0.10, ITOP + 0.22, 166.0, 174.0, greenRoof)
paras = [
    ("cie_para_nn", IX0, IX1, ITOP, ITOP + 1.0, IZ0, IZ0 + 0.45),
    ("cie_para_ss", IX0, IX1, ITOP, ITOP + 1.0, IZ1 - 0.45, IZ1),
    ("cie_para_ww", IX0, IX0 + 0.45, ITOP, ITOP + 1.0, IZ0, IZ1),
    ("cie_para_ee", IX1 - 0.45, IX1, ITOP, ITOP + 1.0, IZ0, IZ1),
]
for nm, xa, xb, ya, yb, za, zb in paras:
    box(nm, xa, xb, ya, yb, za, zb, white)
eq2 = []
for (xa, xb, za, zb, hh) in [
    (348.0, 360.0, 115.0, 121.0, 1.9), (366.0, 378.0, 115.0, 121.0, 2.2),
    (384.0, 394.0, 114.5, 120.5, 1.7), (364.0, 376.0, 167.0, 173.0, 2.0),
    (384.0, 396.0, 167.0, 173.5, 2.3), (412.0, 422.0, 130.0, 140.0, 2.4),
    (412.0, 422.0, 147.0, 158.0, 2.0),
]:
    eq2.append((xa, xb, ITOP + 0.10, ITOP + hh, za, zb))
boxes("cie_roof_equip", eq2, roofBox)

# 碰撞盒（门框洞口 z[124,165.1] 留空可穿行；庭院开敞）
col("col_cie_gate_n", IX0, GATE_X1, IZ0, OP_Z0, ITOP + 1.2)
col("col_cie_gate_s", IX0, GATE_X1, OP_Z1, IZ1, ITOP + 1.2)
col("col_cie_wing_n", WN_X0, IX1, IZ0, WN_Z1, ITOP + 1.2)
col("col_cie_wing_s", WS_X0, IX1, WS_Z0, IZ1, ITOP + 1.2)
col("col_cie_rear", REAR_X0, IX1, WN_Z1, WS_Z0, ITOP + 1.2)
col("col_cie_podium_s", 350.0, 398.0, WS_Z0 - 1.8, WS_Z0 + 1.4, 4.2)
col("col_cie_podium_n", 382.0, 404.0, WN_Z1 - 1.4, WN_Z1 + 1.5, 4.2)

# ============================================================
# 3. 气膜体育馆升级：3 条青蓝条带 + 体育部附楼 + 红围栏
# ============================================================
D_CX, D_CZ, D_RX, D_RZ, D_Y0, D_H = 211.0, 73.5, 51.05, 35.05, 1.2, 14.85

# 气膜馆壳体真实高度网格（从 base 模型 dome_shell 三角网采样的 (x,z) 高度，15 行 × 21 列）
# x: 160..262（步长 5.1），z: 38.5..108.5（步长 5.0），-9.9 表示该格在膜面之外
DOME_GRID = [
    [-9.9,-9.9,-9.9,-9.9,-9.9,-9.9,-9.9,-9.9,-9.9,-9.9,1.20,-9.9,-9.9,-9.9,-9.9,-9.9,-9.9,-9.9,-9.9,-9.9,-9.9],
    [-9.9,-9.9,-9.9,4.08,6.39,7.50,8.17,8.54,8.70,8.74,8.78,8.74,8.70,8.54,8.17,7.50,6.39,4.08,-9.9,-9.9,-9.9],
    [-9.9,-9.9,5.95,8.23,9.56,10.44,10.98,11.32,11.50,11.52,11.55,11.52,11.50,11.32,10.98,10.44,9.56,8.23,5.95,-9.9,-9.9],
    [-9.9,5.15,8.29,10.09,11.31,12.16,12.77,13.07,13.23,13.29,13.31,13.29,13.23,13.07,12.77,12.16,11.31,10.09,8.29,5.15,-9.9],
    [-9.9,6.76,9.32,11.06,12.31,13.21,13.87,14.25,14.46,14.54,14.55,14.54,14.46,14.25,13.87,13.21,12.31,11.06,9.32,6.76,-9.9],
    [-9.9,7.33,9.84,11.57,12.83,13.79,14.47,14.95,15.24,15.36,15.38,15.36,15.24,14.95,14.47,13.79,12.83,11.57,9.84,7.33,-9.9],
    [-9.9,7.50,10.02,11.70,12.98,13.97,14.73,15.26,15.61,15.81,15.83,15.81,15.61,15.26,14.73,13.97,12.98,11.70,10.02,7.50,-9.9],
    [1.20,7.58,10.07,11.74,13.01,14.00,14.76,15.31,15.67,15.90,15.99,15.90,15.67,15.31,14.76,14.00,13.01,11.74,10.07,7.58,1.20],
    [-9.9,7.50,10.02,11.70,12.98,13.97,14.73,15.26,15.61,15.81,15.83,15.81,15.61,15.26,14.73,13.97,12.98,11.70,10.02,7.50,-9.9],
    [-9.9,7.33,9.84,11.57,12.83,13.79,14.47,14.95,15.24,15.36,15.38,15.36,15.24,14.95,14.47,13.79,12.83,11.57,9.84,7.33,-9.9],
    [-9.9,6.76,9.32,11.06,12.31,13.21,13.87,14.25,14.46,14.54,14.55,14.54,14.46,14.25,13.87,13.21,12.31,11.06,9.32,6.76,-9.9],
    [-9.9,5.15,8.29,10.09,11.31,12.16,12.77,13.07,13.23,13.29,13.31,13.29,13.23,13.07,12.77,12.16,11.31,10.09,8.29,5.15,-9.9],
    [-9.9,-9.9,5.95,8.23,9.56,10.44,10.98,11.32,11.50,11.52,11.55,11.52,11.50,11.32,10.98,10.44,9.56,8.23,5.95,-9.9,-9.9],
    [-9.9,-9.9,-9.9,4.08,6.39,7.50,8.17,8.54,8.70,8.74,8.78,8.74,8.70,8.54,8.17,7.50,6.39,4.08,-9.9,-9.9,-9.9],
    [-9.9,-9.9,-9.9,-9.9,-9.9,-9.9,-9.9,-9.9,-9.9,-9.9,1.20,-9.9,-9.9,-9.9,-9.9,-9.9,-9.9,-9.9,-9.9,-9.9,-9.9]
]
GX0, GDX, GNX = 160.0, 5.1, 21
GZ0, GDZ, GNZ = 38.5, 5.0, 15

def _grid_h(x, z):
    fx = (x - GX0) / GDX
    fz = (z - GZ0) / GDZ
    ix = int(math.floor(fx)); iz = int(math.floor(fz))
    if ix < 0 or iz < 0 or ix >= GNX - 1 or iz >= GNZ - 1:
        return -999.0
    tx = fx - ix; tz = fz - iz
    h00 = DOME_GRID[iz][ix]; h10 = DOME_GRID[iz][ix + 1]
    h01 = DOME_GRID[iz + 1][ix]; h11 = DOME_GRID[iz + 1][ix + 1]
    if min(h00, h10, h01, h11) < -900:
        return -999.0
    return (h00 * (1 - tx) + h10 * tx) * (1 - tz) + (h01 * (1 - tx) + h11 * tx) * tz

def dome_y(x, z):
    return _grid_h(x, z)

def make_ribbon(name, zc, halfw, mat, lift=0.07):
    """沿气膜馆长轴（x 方向）贴合真实膜面高度的条带；两端在 y<3.0 处收口（不钻入地面）"""
    rows = 5
    cols = 72
    # 每一行（z）可用 x 范围：高度 >= 3.0 的连续区间
    lo, hi = 0.0, 0.0
    for r in range(rows):
        z = zc - halfw + 2 * halfw * r / (rows - 1)
        xs = [GX0 + i * GDX for i in range(GNX)]
        ok = [x for x in xs if dome_y(x, z) >= 3.0]
        if len(ok) < 2:
            ok = [211.0 - 30.0, 211.0 + 30.0]
        lo = min(lo, min(ok)) if r > 0 else min(ok)
        hi = max(hi, max(ok)) if r > 0 else max(ok)
    lo -= 2.2; hi += 2.2
    verts = []
    for r in range(rows):
        z = zc - halfw + 2 * halfw * r / (rows - 1)
        for c in range(cols + 1):
            x = lo + (hi - lo) * c / cols
            yy = dome_y(x, z)
            if yy < -900:
                yy = 2.0
            verts.append((x, max(yy, 2.0) + lift, z))
    faces = []
    for r in range(rows - 1):
        for c in range(cols):
            a = r * (cols + 1) + c
            b = a + 1
            d = a + cols + 1
            e = d + 1
            faces.append((a, d, e, b))
    ob = mesh_obj(name, verts, faces, mat)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    return ob

for i, dz in enumerate((-10.6, 0.0, 10.6)):
    make_ribbon("dome2_stripe_%d" % i, D_CZ + dz, 1.32, stripe1, lift=0.40)
    make_ribbon("dome2_stripe_hi_%d" % i, D_CZ + dz, 0.50, stripe2, lift=0.44)

# 体育部附楼：x[258,270.8] z[62,82]，两层，top 6.9
AX0, AX1, AZ0, AZ1, ATOP = 258.0, 270.8, 62.0, 82.0, 6.9
box("dome2_annex_body", AX0, AX1, GY, ATOP, AZ0, AZ1, white, 3.0)
box("dome2_annex_band", AX0 - 0.05, AX1 + 0.05, 2.0, 2.32, AZ0 - 0.05, AZ1 + 0.05, whiteWarm)
box("dome2_annex_plinth", AX0 - 0.08, AX1 + 0.08, GY, GY + 0.45, AZ0 - 0.08, AZ1 + 0.08, dark)
box("dome2_annex_roof", AX0 - 0.25, AX1 + 0.25, ATOP, ATOP + 0.28, AZ0 - 0.25, AZ1 + 0.25, roofGrey)
box("dome2_annex_para_f", AX0 - 0.25, AX1 + 0.25, ATOP + 0.28, ATOP + 0.62, AZ0 - 0.25, AZ0 - 0.05, white)
box("dome2_annex_para_b", AX0 - 0.25, AX1 + 0.25, ATOP + 0.28, ATOP + 0.62, AZ1 + 0.05, AZ1 + 0.25, white)
box("dome2_annex_ac", AX0 + 3.0, AX0 + 6.0, ATOP + 0.28, ATOP + 1.45, AZ0 + 14.0, AZ0 + 17.6, roofBox)
box("dome2_annex_tank", AX0 + 8.2, AX0 + 9.6, ATOP + 0.28, ATOP + 1.9, AZ0 + 12.5, AZ0 + 14.0, roofBox)
# 东立面（x=270.8）：入口门厅 + 窗
box("dome2_door_frame", AX1 - 0.02, AX1 + 0.12, GY + 0.45, 1.75, 69.1, 75.1, white)
box("dome2_door_glass", AX1 + 0.08, AX1 + 0.16, GY + 0.45, 1.55, 69.45, 74.75, dark)
box("dome2_door_glass2", AX1 + 0.16, AX1 + 0.18, GY + 0.45, 1.55, 72.05, 72.15, white)
box("dome2_entry_step", AX1, AX1 + 1.6, GY, GY + 0.22, 68.3, 75.9, pave)
box("dome2_entry_canopy", AX1, AX1 + 1.8, 2.0, 2.24, 67.8, 76.4, white)
# 东立面窗（两层）
win_e = []
for zc in (64.8, 67.3, 76.6, 79.2):
    win_e.append((AX1 - 0.02, AX1 + 0.12, 0.35, 1.55, zc - 0.72, zc + 0.72))
for zc in (64.9, 68.4, 72.9, 76.5, 79.7):
    win_e.append((AX1 - 0.02, AX1 + 0.12, 3.75, 4.95, zc - 0.72, zc + 0.72))
boxes("dome2_annex_windows_e", win_e, glassDark, 1.4, 1.4)
# 南立面窗（z=82）
win_s = []
for xc in (261.6, 264.7, 267.7):
    win_s.append((xc - 0.65, xc + 0.65, 0.35, 1.55, AZ1 - 0.02, AZ1 + 0.12))
    win_s.append((xc - 0.65, xc + 0.65, 3.75, 4.95, AZ1 - 0.02, AZ1 + 0.12))
boxes("dome2_annex_windows_s", win_s, glassDark, 1.4, 1.4)
# 横幅（红底黄字）在 2 层顶部
box("dome2_banner_band", AX1 + 0.1, AX1 + 0.22, 5.15, 6.42, AZ0 + 1.2, AZ1 - 1.2, bannerRed)
text("dome2_banner_text", "发展体育运动  增强学生体质", 0.82, AX1 + 0.26, 5.79, 72.0, bannerText, "E", extrude=0.03)
# 门头红字「体育部」
text("dome2_sign_text", "体 育 部", 0.86, AX1 + 0.14, 2.88, 72.1, signRed, "E", extrude=0.05)

# 红色围栏：沿 z=85.6（x 262→300）+ 沿 x=300（z 85.6→64）
def fence_run(name, pts, h_top=0.55):
    bm = bmesh.new()
    for (xa, za, xb, zb) in pts:
        length = math.hypot(xb - xa, zb - za)
        n = max(2, int(round(length / 2.8)) + 1)
        for i in range(n):
            t = i / (n - 1)
            px, pz = xa + (xb - xa) * t, za + (zb - za) * t
            ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=6, radius1=0.06, radius2=0.06, depth=h_top - GY)
            bmesh.ops.translate(bm, verts=ret["verts"], vec=(px, -pz, (h_top + GY) / 2))
        for yy in (GY + 0.45, GY + 1.05, h_top - 0.12):
            ret = bmesh.ops.create_cube(bm, size=1.0)
            for v in ret["verts"]:
                v.co.x *= length
                v.co.y *= 0.06
                v.co.z *= 0.07
            ang = math.atan2(-(zb - za), xb - xa)
            mat4 = Matrix.Translation(((xa + xb) / 2, -(za + zb) / 2, yy)) @ Matrix.Rotation(ang, 4, 'Z')
            bmesh.ops.transform(bm, matrix=mat4, verts=ret["verts"])
    return new_obj(name, bm, [railRed])

fence_run("dome2_fence", [(262.0, 85.8, 300.0, 85.8), (300.0, 85.8, 300.0, 63.5)])

col("col_dome_annex", AX0, AX1 + 0.15, AZ0, AZ1, ATOP + 0.7)

# ============================================================
# 4. 南湖湖心亭（六角红顶飞檐亭）+ 圆台 + 荷花形喷泉
# ============================================================
PX, PZ = 210.0, 168.0
# 三层白色圆台
cyls("pav2_terrace_base", [(PX, PZ, -2.2, -1.05, 9.6)], pavStone, 40)
cyls("pav2_terrace_step2", [(PX, PZ, -2.2, -0.68, 8.7)], pavStone, 40)
cyls("pav2_terrace_step1", [(PX, PZ, -2.2, -0.32, 7.9)], pavStone, 40)
cyls("pav2_terrace_top", [(PX, PZ, -2.2, 0.02, 7.15)], pavStone, 40)
cyls("pav2_terrace_cap", [(PX, PZ, 0.02, 0.10, 6.95)], whiteWarm, 40)

# 六角柱 + 柱础 + 额枋 + 坐凳栏杆
R_COL = 3.35
ANG = [math.radians(60 * k + 30) for k in range(6)]
cols_pts = [(PX + R_COL * math.cos(a), PZ + R_COL * math.sin(a)) for a in ANG]
cyls("pav2_columns", [(x, z, 0.10, 3.62, 0.23) for (x, z) in cols_pts], pavCol, 14)
cyls("pav2_colbase", [(x, z, 0.10, 0.42, 0.34) for (x, z) in cols_pts], pavStone, 14)
for k in range(6):
    (xa, za), (xb, zb) = cols_pts[k], cols_pts[(k + 1) % 6]
    beam("pav2_beam_%d" % k, xa, za, xb, zb, 3.44, 0.34, 0.30, pavCol)
    # 坐凳（留出西侧 150°~210° 之间的入口）
    mx, mz = (xa + xb) / 2, (za + zb) / 2
    mid_ang = 60 * k + 60
    if k == 2:
        continue  # 西侧留门
    beam("pav2_seat_%d" % k, xa, za, xb, zb, 0.58, 0.12, 0.46, pavWood)
    beam("pav2_rail_%d" % k, xa, za, xb, zb, 1.18, 0.10, 0.10, pavCol)
    # 栏杆小柱
    for t in (0.25, 0.5, 0.75):
        px, pz = xa + (xb - xa) * t, za + (zb - za) * t
        cyls("pav2_bal_%d_%d" % (k, int(t * 100)), [(px, pz, 0.64, 1.14, 0.055)], pavCol, 8)

# 檐下吊顶（深红木色六边形）
bmesh_ceil = bmesh.new()
r_ceil = 3.5
for yy in (3.52, 3.50):
    vs = [bmesh_ceil.verts.new((PX + r_ceil * math.cos(a), -(PZ + r_ceil * math.sin(a)), yy)) for a in ANG]
    bmesh_ceil.faces.new(vs if yy > 3.51 else list(reversed(vs)))
ob = new_obj("pav2_ceiling", bmesh_ceil, [pavCeil])

# 屋面：6 角翘起 + 6 凹檐中点，顶点在中央
ROOF_EAVE_C, ROOF_EAVE_M = 5.55, 4.55
EAVE_YC, EAVE_YM, APEX_Y = 4.38, 3.52, 6.55
rim = []
for k in range(6):
    a = ANG[k]
    rim.append((PX + ROOF_EAVE_C * math.cos(a), PZ + ROOF_EAVE_C * math.sin(a), EAVE_YC, "c", a))
    am = ANG[k] + math.radians(30)
    rim.append((PX + ROOF_EAVE_M * math.cos(am), PZ + ROOF_EAVE_M * math.sin(am), EAVE_YM, "m", am))
# 屋面板：顶点 + 其中间环（使屋面略呈曲线）+ 檐口
verts_r = [(PX, APEX_Y, PZ)]
ring_mid = []
for (x, z, y, kind, a) in rim:
    rr = 0.56 * math.hypot(x - PX, z - PZ)
    yy = y + 0.62   # 中间环略高，形成上翘的曲面
    ring_mid.append(len(verts_r))
    verts_r.append((PX + rr * math.cos(a), yy, PZ + rr * math.sin(a)))
ring_rim = []
for (x, z, y, kind, a) in rim:
    ring_rim.append(len(verts_r))
    verts_r.append((x, y, z))
faces_r = []
for i in range(12):
    j = (i + 1) % 12
    faces_r.append((0, ring_mid[i], ring_mid[j]))
    faces_r.append((ring_mid[i], ring_rim[i], ring_rim[j], ring_mid[j]))
make_roof = mesh_obj("pav2_roof", verts_r, faces_r, pavRed)
bm = bmesh.new(); bm.from_mesh(make_roof.data)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(make_roof.data); bm.free()

# 檐口封边（奶油色挂檐）+ 翘角脊 + 宝顶
bm = bmesh.new()
for i in range(12):
    j = (i + 1) % 12
    a = rim[i]; b = rim[j]
    p0 = (a[0], a[2] - 0.30, a[1]); p1 = (a[0], a[2], a[1])
    p2 = (b[0], b[2], b[1]); p3 = (b[0], b[2] - 0.30, b[1])
    vs = [bm.verts.new((p[0], -p[2], p[1])) for p in (p0, p1, p2, p3)]
    bm.faces.new(vs)
    vs2 = [bm.verts.new((p[0], -p[2], p[1])) for p in (p0, p1, p2, p3)]
    bm.faces.new(list(reversed(vs2)))
new_obj("pav2_eave_fascia", bm, [pavCream])

for k in range(6):
    x, z, y, kind, a = rim[k * 2]
    # 翘角脊：从中间环角点到檐角
    mi = ring_mid[k * 2]
    mx, my, mz = verts_r[mi]
    tube("pav2_ridge_%d" % k, (mx, my + 0.04, mz), (x, y + 0.06, z), 0.11, pavGold, 8)
    sphere("pav2_ridge_tip_%d" % k, x + 0.22 * math.cos(a), z + 0.22 * math.sin(a), y + 0.14, 0.16, pavGold, 8, 6)
cylinder_top = cone("pav2_finial_base", PX, PZ, APEX_Y - 0.15, APEX_Y + 0.55, 0.72, 0.22, pavGold, 16)
sphere("pav2_finial_ball", PX, PZ, APEX_Y + 0.80, 0.40, pavGold, 14, 10)
cone("pav2_finial_tip", PX, PZ, APEX_Y + 0.98, APEX_Y + 1.65, 0.14, 0.02, pavGold, 12)
# 亭内红灯笼
sphere("pav2_lantern", PX, PZ, 3.05, 0.30, bannerRed, 12, 8)
cyls("pav2_lantern_rod", [(PX, PZ, 3.25, 3.52, 0.03)], dark, 6)

# 荷花形喷泉（5 处）
def flower(name, cx, cz, scale=1.0, n=8, y=-1.445):
    bm = bmesh.new()
    # 花心
    ret = bmesh.ops.create_circle(bm, cap_ends=True, cap_tris=False, segments=24, radius=0.95 * scale)
    bmesh.ops.translate(bm, verts=ret["verts"], vec=(cx, -cz, y))
    for k in range(n):
        a = 2 * math.pi * k / n + 0.18
        ret = bmesh.ops.create_circle(bm, cap_ends=True, cap_tris=False, segments=16, radius=1.0)
        # 椭圆花瓣：局部 x 长 1.65，局部 y 宽 0.62
        for v in ret["verts"]:
            lx = v.co.x * 1.68 * scale
            ly = v.co.y * 0.64 * scale
            wx = cx + 2.05 * scale * math.cos(a) + lx * math.cos(a) - ly * math.sin(a)
            wy = -(cz + 2.05 * scale * math.sin(a) + lx * math.sin(a) + ly * math.cos(a))
            v.co.x, v.co.y, v.co.z = wx, wy, y
    ob = new_obj(name, bm, [fountain])
    return ob

flower("pav2_fountain_0", 178.0, 186.0, 1.05)
flower("pav2_fountain_1", 201.0, 191.5, 0.9, n=8, y=-1.44)
flower("pav2_fountain_2", 249.0, 183.5, 1.0, n=10, y=-1.44)
flower("pav2_fountain_3", 182.5, 153.0, 0.92, n=8, y=-1.44)
flower("pav2_fountain_4", 256.0, 160.5, 0.88, n=8, y=-1.44)
flower("pav2_fountain_5", 231.0, 141.0, 0.8, n=6, y=-1.44)

# ================= 打包贴图、保存、导出 =================
blend_path = os.path.join(OUT_DIR, "campus_landmarks.blend")
glb_path = os.path.join(OUT_DIR, "campus_landmarks.glb")
bpy.context.view_layer.update()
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