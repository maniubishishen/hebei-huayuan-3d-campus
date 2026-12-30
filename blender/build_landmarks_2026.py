# -*- coding: utf-8 -*-
"""
河北化院 3D 校园 · 地标焕新包 v2（2026-12-29）—— Blender 建模脚本

用法:
    /opt/python3.11/bin/python3.11 build_landmarks_2026.py -- <输出目录>

产出:
    <输出目录>/campus_landmarks.glb   给网页用的模型（含 col_* 碰撞盒）
    <输出目录>/campus_landmarks.blend 工程文件
    <输出目录>/textures/*.png         贴图

内容（对照用户 2026-12-29 两段航拍视频与 7 张截图逐项还原）:
    1. 综合实训中心 csm_*   : x[319.6,422.5] z[12.4,72.2]，白石材格网 + 竖向条窗 +
                              三跨高大玻璃幕墙 + 底层架空方形门洞 + 东端玻璃塔；
                              西立面按截图改为「北段条窗 + 中段大玻璃带 + 南角双条窗」
    2. 创新创业基地 cie_*   : 西侧巨型门框 + 南北两翼 + 东端连接体 + 中央庭院；
                              院内东端按截图改为窄高玻璃幕墙 + 两侧竖条窗 + 白色门廊（红字）
    3. 气膜体育馆 dome2_*   : 膜面西端 2 组「双条」青蓝条带 + 东侧「体育馆」附楼
                              （“体育强国中国强 国运兴则体育兴”横幅 + 体育馆门头）+ 红色围栏
    4. 南湖 lake2_*        : 按截图重建不规则花生形湖岸 + 圆形绿岛 + 木桥/石桥 +
                              红色环湖步道 + 石砌驳岸/白色景石 + 6 处荷花形喷泉
    5. 田径场看台 stad_*    : 五色（黄蓝红蓝黄）阶梯看台 + 白色基座/门窗/栏板 + 真实草坪贴图
    6. 8、9号宿舍楼 dorm_*  : x[-182,-88] z[176,284] 六层白色 U 形围合宿舍：
                              东西两翼 + 北侧连接体 + 南侧 3 层门廊裙房 + 中央庭院 + 屋顶机房

坐标约定:
    校园本地坐标 (x 东, y 上, z 南)  ->  Blender (x, -z, y)
    导出 glb 时 Blender Z-up 转 Y-up，回到校园坐标，网页里直接挂在校园模型下。
"""
import bpy, bmesh, math, os, sys, random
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
    # v3：瓷砖细格改为 6×6 块/张（一张 6m → 一块 1.0m），缝更细更浅，墙面接近截图浅灰白
    arr[:, :, :3] = hex_srgb(0xbfc4c8)  # 灰缝
    rng = np.random.default_rng(20261229)
    n = 6
    s = w // n
    for r in range(n):
        for c in range(n):
            v = 222 + int(rng.integers(-4, 4))
            base = np.array([v - 2, v - 1, v + 1]) / 255.0
            arr[r * s + 2:(r + 1) * s - 2, c * s + 2:(c + 1) * s - 2, :3] = base
    # 轻微高光
    arr[h // 2:, :, :3] *= 0.985

# 暖白小瓷砖（创新创业基地）：3×3 块 / 张，一块 1.5m → 一张 4.5m
def draw_tile_warm(arr, w, h):
    arr[:, :, :3] = hex_srgb(0xb4b1aa)
    rng = np.random.default_rng(8877)
    n = 4
    s = w // n
    for r in range(n):
        for c in range(n):
            v = 224 + int(rng.integers(-4, 4))
            base = np.array([v, v - 2, v - 6]) / 255.0
            arr[r * s + 2:(r + 1) * s - 2, c * s + 2:(c + 1) * s - 2, :3] = base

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

# v3：南湖水面贴图（橄榄绿底 + 天空反光浅斑 + 细波纹）
def draw_water(arr, w, h):
    yy, xx = np.meshgrid(np.linspace(0, 1, h), np.linspace(0, 1, w), indexing='ij')
    olive = np.array([66, 94, 76]) / 255.0
    light = np.array([90, 118, 96]) / 255.0
    bright = np.array([128, 150, 130]) / 255.0
    val = 0.30 + 0.18 * (yy - 0.5) + 0.14 * np.sin(xx * 6.2 + 1.3) * np.sin(yy * 7.8 + 0.4) + 0.04 * np.sin(xx * 15.0 + yy * 11.0)
    val = np.clip(val, 0, 1)
    col = olive[None, None, :] * (1 - val[:, :, None]) + light[None, None, :] * val[:, :, None]
    patch = 0.5 + 0.5 * np.sin(xx * 2.7 + 0.5) * np.sin(yy * 3.9 + 1.1)
    m = np.clip((patch - 0.52) / 0.40, 0, 1)
    col = col * (1 - 0.40 * m[:, :, None]) + bright[None, None, :] * (0.40 * m[:, :, None])
    rip = 0.012 * np.sin(yy * 70 + np.sin(xx * 9) * 2.5)
    col = np.clip(col + rip[:, :, None], 0, 1)
    arr[:, :, :3] = col

IMG_WATER = make_image("lm_water", 512, 512, draw_water)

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
stripe1 = make_mat("lm_stripe", 0x1fa9ce, rough=0.34, metal=0.0, emit=0x1fa9ce, emit_strength=0.10)
stripe2 = make_mat("lm_stripe_hi", 0x25aede, rough=0.32, metal=0.0, emit=0x25aede, emit_strength=0.12)

fountain = make_mat("lm_fountain", 0xe9f8f2, rough=0.25, emit=0xa9e6da, emit_strength=0.42)

# ---- v2 新增材质：南湖 / 看台 / 宿舍楼 ----
lawnMat = make_mat("lm_lawn", 0x67964a, rough=0.95)
lakeWater = make_mat("lm_lakewater", 0xffffff, rough=0.16, metal=0.05, img=IMG_WATER, emit_img=True, emit_strength=0.18)
lakeGrass = make_mat("lm_lakegrass", 0x619343, rough=0.95)
lakePath = make_mat("lm_lakepath", 0xc35b55, rough=0.92)
lakePathEdge = make_mat("lm_lakepath_edge", 0xd7cfc2, rough=0.92)
lakeSand = make_mat("lm_lakesand", 0xd9c8a6, rough=0.95)
lakeStone = make_mat("lm_lakestone", 0xdedbd0, rough=0.9)
bridgeWood = make_mat("lm_bridgewood", 0x5e4638, rough=0.8)
bridgeGrey = make_mat("lm_bridgegrey", 0x9aa0a0, rough=0.85)
shrubMat = make_mat("lm_shrub", 0x4d8236, rough=0.95)
stadYellow = make_mat("lm_stad_yellow", 0xe8b24e, rough=0.7)
stadBlue = make_mat("lm_stad_blue", 0x55b9de, rough=0.7)
stadRed = make_mat("lm_stad_red", 0xc9433e, rough=0.7)
stadWhite = make_mat("lm_stad_white", 0xe9eae6, rough=0.85)
stadConcrete = make_mat("lm_stad_concrete", 0xd6d8d3, rough=0.92)
stadDoor = make_mat("lm_stad_door", 0x4c5560, rough=0.7)
dormWall = make_mat("lm_dorm_wall", 0xe4e5e1, rough=0.9)
dormTrim = make_mat("lm_dorm_trim", 0xf3f4f1, rough=0.82)
dormRoof = make_mat("lm_dorm_roof", 0xc6cbc8, rough=0.94)
dormPave = make_mat("lm_dorm_pave", 0xc9cccb, rough=0.93)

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
OP_X0, OP_X1, OP_TOP, OP_BACK = 368.0, 392.0, 8.4, 62.5   # 底层大矩形贯通门洞（宽 24m 高 8.4m）
TL = 6.0      # tile_light 一张 6.0m（6×6 块，一块 1.0m）
TW = 6.0      # tile_warm 一张 6.0m（4×4 块，一块 1.5m）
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

# 南立面（z=72.2）：按截图 00:54 —— 左侧 25m 实墙 + 4 条窄高竖窗槽（2.2m 宽，2.6m 白壁柱间隔）
south = []
for xc in (347.1, 352.9, 358.7, 364.5):
    south.append((xc - 1.05, xc + 1.05, 4.4, 21.3, CZ1 - 0.02, CZ1 + 0.14))
boxes("csm_s_slots", south, glassDark, GU, GV)
# 底层一排 4 个宽玻璃橱窗（位于竖窗带下方）
for i, xc in enumerate((347.1, 352.9, 358.7, 364.5)):
    box("csm_s_shop%d" % i, xc - 1.15, xc + 1.15, GY + 0.25, 2.95, CZ1 - 0.02, CZ1 + 0.12, glassDark, 2.2, 2.4)
box("csm_s_ground", 323.0, 366.0, GY + 0.3, 2.9, CZ1 - 0.02, CZ1 + 0.10, glassDark, 2.2, 2.4)
box("csm_s_canopy", 321.8, 366.6, 3.0, 3.32, CZ1, CZ1 + 1.35, white)
box("csm_s_band", 323.0, 366.0, 2.9, 4.4, CZ1 - 0.01, CZ1 + 0.10, tileL, TL)

# 南立面：门洞上方大幅玻璃幕墙（y 8.9~21.35，15 列 × 5 行）
box("csm_s_curtain", OP_X0 + 0.5, OP_X1 - 0.5, 8.9, 21.35, CZ1 - 0.02, CZ1 + 0.16, curtain, CU, CV)
for nm, xa, xb in [("csm_s_cf_l", OP_X0, OP_X0 + 0.5), ("csm_s_cf_r", OP_X1 - 0.5, OP_X1)]:
    box(nm, xa, xb, OP_TOP, 21.95, CZ1 - 0.02, CZ1 + 0.26, white)
box("csm_s_cf_top", OP_X0, OP_X1, 21.35, 21.95, CZ1 - 0.02, CZ1 + 0.26, white)
box("csm_s_cf_bot", OP_X0, OP_X1, OP_TOP - 0.22, OP_TOP + 0.05, CZ1 - 0.04, CZ1 + 0.30, white)
# 幕墙内透出的水平楼板线（浅色横带）
for yy in (12.2, 15.1, 18.0):
    box("csm_s_cf_h%d" % int(yy), OP_X0 + 0.5, OP_X1 - 0.5, yy, yy + 0.14, CZ1 + 0.16, CZ1 + 0.22, whiteWarm)
# 门洞右侧白色巨柱（x 392..402）带 2 条窄竖窗
for i, xc in enumerate((394.6, 398.6)):
    box("csm_s_pier_slot%d" % i, xc - 0.55, xc + 0.55, 4.4, 21.2, CZ1 - 0.02, CZ1 + 0.14, glassDark, GU, GV)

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

# 西立面（x=319.6）：按截图 00:56 —— 北段 7 组细竖窗条 + 中段整幅大玻璃带（18m）+ 南角 2 条窄竖窗
box("csm_w_curtain", CX0 - 0.14, CX0 + 0.02, 3.4, 21.3, 46.2, 64.2, curtain, 1.25, 2.25)
box("csm_w_frame_t", CX0 - 0.2, CX0 + 0.04, 21.3, 21.9, 45.4, 65.0, white)
box("csm_w_frame_l", CX0 - 0.2, CX0 + 0.04, 3.2, 21.9, 45.4, 46.2, white)
box("csm_w_frame_r", CX0 - 0.2, CX0 + 0.04, 3.2, 21.9, 64.2, 65.0, white)
box("csm_w_ground", CX0 - 0.12, CX0 + 0.02, GY + 0.3, 2.9, 14.0, 70.0, glassDark, 2.2, 2.4)
box("csm_w_canopy", CX0 - 1.25, CX0, 3.0, 3.32, 13.4, 70.6, white)
box("csm_w_band", CX0 - 0.10, CX0 + 0.01, 2.9, 3.4, 14.0, 70.0, tileL, TL)
west = []
for zc in [15.4 + 4.5 * i for i in range(7)]:
    west.append((CX0 - 0.13, CX0 + 0.01, 4.4, 21.0, zc - 0.50, zc + 0.50))
for zc in (66.4, 69.6):
    west.append((CX0 - 0.13, CX0 + 0.01, 4.4, 21.0, zc - 0.50, zc + 0.50))
boxes("csm_w_slots", west, glassDark, GU, GV)
# 西立面底层白柱（通长玻璃橱窗分格）
wpil = []
for zc in [15.4 + 4.5 * i for i in range(13)]:
    wpil.append((CX0 - 0.30, CX0 - 0.02, GY, 3.05, zc - 0.28, zc + 0.28))
boxes("csm_w_pilasters", wpil, white)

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

# ---- 北门校名墙：改由网页端 addGateName() 用图二贴图覆盖（底模 gate_n_wall 正面），此处不再放板 ----

# ============================================================
# 2. 创新创业基地  x[329.5,426.1] z[111.1,178.1] top 22.6
# ============================================================
IX0, IX1, IZ0, IZ1, ITOP = 329.5, 426.1, 111.1, 178.1, 22.6
GATE_X1 = 340.5
OP_Z0, OP_Z1, BEAM_BOT = 124.0, 165.1, 15.0   # 巨型门框洞口
WN_X0, WN_Z1 = 340.5, 127.1                   # 北翼 z 111.1..127.1
WS_X0, WS_Z0 = 340.5, 162.1                   # 南翼 z 162.1..178.1
REAR_X0 = 408.1                               # 东端连接体 x 408.1..426.1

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

# 院内立面（北翼 z=127.1 朝南；南翼 z=162.1 朝北）：按截图 01:05 改为 3.2m 节奏的密集细竖条窗
slot_x = [344.5 + 3.2 * i for i in range(19)]
in_n = [(x - 0.55, x + 0.55, 4.4, 20.8, WN_Z1 - 0.02, WN_Z1 + 0.14) for x in slot_x]
in_s = [(x - 0.55, x + 0.55, 4.4, 20.8, WS_Z0 - 0.14, WS_Z0 + 0.02) for x in slot_x]
boxes("cie_in_n_slots", in_n, glassDark, GU, GV)
boxes("cie_in_s_slots", in_s, glassDark, GU, GV)
box("cie_in_n_ground", 343.0, 405.5, GY + 0.3, 2.9, WN_Z1 - 0.02, WN_Z1 + 0.12, glassDark, 2.2, 2.4)
box("cie_in_s_ground", 343.0, 405.5, GY + 0.3, 2.9, WS_Z0 - 0.12, WS_Z0 + 0.02, glassDark, 2.2, 2.4)
box("cie_in_n_band", 343.0, 405.5, 2.9, 4.4, WN_Z1 - 0.01, WN_Z1 + 0.10, tileW, TW)
box("cie_in_s_band", 343.0, 405.5, 2.9, 4.4, WS_Z0 - 0.10, WS_Z0 + 0.01, tileW, TW)

# 外墙立面：南外墙 z=178.1、北外墙 z=111.1
slot2 = [344.5 + 3.2 * i for i in range(25)] + [424.2]
out_s = [(x - 0.55, x + 0.55, 4.4, 20.8, IZ1 - 0.02, IZ1 + 0.14) for x in slot2]
out_n = [(x - 0.55, x + 0.55, 4.4, 20.8, IZ0 - 0.14, IZ0 + 0.02) for x in slot2]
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

# 东端连接体朝向庭院的立面（x=408.1）：按截图 01:05 —— 中段窄高玻璃幕墙 + 两侧竖条窗 + 白色门廊红字
box("cie_rear_curtain", REAR_X0 - 0.16, REAR_X0 + 0.02, 2.2, 21.2, 138.0, 151.0, curtain, CU, CV)
box("cie_rear_cf_l", REAR_X0 - 0.22, REAR_X0 + 0.04, 2.0, 21.8, 137.2, 138.0, white)
box("cie_rear_cf_r", REAR_X0 - 0.22, REAR_X0 + 0.04, 2.0, 21.8, 151.0, 151.8, white)
box("cie_rear_cf_t", REAR_X0 - 0.22, REAR_X0 + 0.04, 21.2, 21.8, 137.2, 151.8, white)
box("cie_rear_cf_b", REAR_X0 - 0.22, REAR_X0 + 0.04, 1.8, 2.2, 137.2, 151.8, white)
rear_slots = []
for zc in (129.4, 132.3, 135.2, 153.8, 156.7, 159.6):
    rear_slots.append((REAR_X0 - 0.14, REAR_X0 + 0.02, 4.4, 20.8, zc - 0.62, zc + 0.62))
boxes("cie_rear_slots", rear_slots, glassDark, GU, GV)
# 门廊：两根白色方柱 + 顶梁 + 红色“创新创业基地”门头 + 退进玻璃门
box("cie_portal_col_l", REAR_X0 - 3.7, REAR_X0, GY, 7.1, 136.2, 137.5, white)
box("cie_portal_col_r", REAR_X0 - 3.7, REAR_X0, GY, 7.1, 151.4, 152.7, white)
box("cie_portal_beam", REAR_X0 - 3.9, REAR_X0, 5.85, 7.2, 136.0, 152.9, white)
box("cie_portal_ceil", REAR_X0 - 3.7, REAR_X0 + 0.05, 5.66, 5.86, 137.5, 151.4, whiteWarm)
box("cie_rear_door", REAR_X0 - 0.10, REAR_X0 + 0.02, GY + 0.25, 5.6, 138.6, 150.4, glassDark, 2.0, 2.4)
box("cie_rear_step", REAR_X0 - 4.4, REAR_X0, GY, GY + 0.22, 136.2, 152.6, pave)
text("cie_rear_sign", "创新创业基地", 1.30, REAR_X0 - 3.94, 6.50, 144.45, signRed, "W", extrude=0.05)
# 东端庭院玻璃塔身改为深蓝反光玻璃（更接近截图里的深色玻璃塔）
box("cie_tower_dk_w", 401.70, 401.84, GY + 0.3, 25.4, 153.8, WS_Z0 - 0.02, glassDark, 2.0, 2.4)
box("cie_tower_dk_n", 401.84, REAR_X0 - 0.02, GY + 0.3, 25.4, 153.68, 153.82, glassDark, 2.0, 2.4)

# 院内东南角玻璃塔（突出于庭院一侧）
box("cie_tower_glass", 401.8, REAR_X0, GY, 25.6, 153.8, WS_Z0, curtain, CU, CV)
box("cie_tower_cap", 401.2, REAR_X0 + 0.2, 25.6, 26.15, 153.2, WS_Z0 + 0.2, white)
box("cie_tower_edge", 401.2, 401.8, GY, 25.9, 153.2, 154.0, white)

# 庭院绿化 + 绿顶低层裙房 + 旗杆
box("cie_lawn_n", 343.0, 404.0, GY, GY + 0.16, WN_Z1 + 1.2, WN_Z1 + 9.0, lawnMat)
box("cie_lawn_s", 343.0, 401.0, GY, GY + 0.16, WS_Z0 - 9.0, WS_Z0 - 1.2, lawnMat)
box("cie_podium_s", 350.0, 398.0, GY, 3.6, WS_Z0 - 1.8, WS_Z0 + 1.4, tileW, TW)
box("cie_podium_s_green", 350.0, 398.0, 3.6, 3.9, WS_Z0 - 1.8, WS_Z0 + 1.4, greenRoof)
box("cie_podium_n", 382.0, 404.0, GY, 3.6, WN_Z1 - 1.4, WN_Z1 + 1.5, tileW, TW)
box("cie_podium_n_green", 382.0, 404.0, 3.6, 3.9, WN_Z1 - 1.4, WN_Z1 + 1.5, greenRoof)
# 低层裙房面向庭院的玻璃
box("cie_podium_s_glass", 353.0, 395.0, GY + 0.3, 2.8, WS_Z0 - 1.90, WS_Z0 - 1.78, glassDark, 2.0, 2.4)
box("cie_podium_n_glass", 385.0, 401.0, GY + 0.3, 2.8, WN_Z1 + 1.62, WN_Z1 + 1.74, glassDark, 2.0, 2.4)
# 旗杆 4 根（门框内侧）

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

def make_ribbon_x(name, xc, halfw, mat, lift=0.07):
    """按截图 01:09：条带是沿气膜馆短轴（z 方向）翻过穹顶的弧带，固定在 x 位置。
    沿 x 方向取 rows 行、z 方向取 cols 列，贴合真实膜面高度；两端在 y<3.0 处收口。"""
    rows = 5
    cols = 72
    lo, hi = 0.0, 0.0
    for r in range(rows):
        x = xc - halfw + 2 * halfw * r / (rows - 1)
        zs = [GZ0 + i * GDZ for i in range(GNZ)]
        ok = [z for z in zs if dome_y(x, z) >= 3.0]
        if len(ok) < 2:
            ok = [73.5 - 24.0, 73.5 + 24.0]
        lo = min(lo, min(ok)) if r > 0 else min(ok)
        hi = max(hi, max(ok)) if r > 0 else max(ok)
    lo -= 2.0; hi += 2.0
    verts = []
    for r in range(rows):
        x = xc - halfw + 2 * halfw * r / (rows - 1)
        for c in range(cols + 1):
            z = lo + (hi - lo) * c / cols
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

# 西端 2 组「双条」青蓝弧带（每组 2 条，条宽 1.5m，组间距约 9m，统一亮青蓝）
for i, xc in enumerate([189.9, 192.7, 227.2, 230.0]):
    make_ribbon_x("dome2_stripe_%d" % i, xc, 0.90, stripe1, lift=0.42)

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
# 横幅（红底黄字）在 2 层顶部 —— 按截图 01:09 原文
box("dome2_banner_band", AX1 + 0.1, AX1 + 0.22, 5.15, 6.42, AZ0 + 0.6, AZ1 - 0.6, bannerRed)
text("dome2_banner_text", "体育强国中国强  国运兴则体育兴", 0.84, AX1 + 0.26, 5.79, 72.0, bannerText, "E", extrude=0.03)
# 门头红字「体育馆」
text("dome2_sign_text", "体 育 馆", 0.96, AX1 + 0.14, 2.88, 72.1, signRed, "E", extrude=0.05)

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
# 4. 南湖 lake2_*（按截图 01:18 重建：不规则花生形湖岸 + 圆形绿岛 + 木桥/石桥
#    + 红色环湖步道 + 石砌驳岸/景石 + 6 处荷花形喷泉）
# ============================================================
def chaikin(pts, it=2):
    for _ in range(it):
        out = []
        n = len(pts)
        for i in range(n):
            p = pts[i]; q = pts[(i + 1) % n]
            out.append((0.75 * p[0] + 0.25 * q[0], 0.75 * p[1] + 0.25 * q[1]))
            out.append((0.25 * p[0] + 0.75 * q[0], 0.25 * p[1] + 0.75 * q[1]))
        pts = out
    return pts

def _poly_area(pts):
    s = 0.0
    n = len(pts)
    for i in range(n):
        x1, z1 = pts[i]; x2, z2 = pts[(i + 1) % n]
        s += x1 * z2 - x2 * z1
    return s * 0.5

def offset_poly(pts, d, closed=True):
    n = len(pts)
    ccw = _poly_area(pts) > 0
    out = []
    for i in range(n):
        p1 = pts[i]
        if closed:
            p0 = pts[(i - 1) % n]; p2 = pts[(i + 1) % n]
        else:
            p0 = pts[max(i - 1, 0)]; p2 = pts[min(i + 1, n - 1)]
        e1 = (p1[0] - p0[0], p1[1] - p0[1]) if (i > 0 or closed) else (p2[0] - p1[0], p2[1] - p1[1])
        e2 = (p2[0] - p1[0], p2[1] - p1[1]) if (i < n - 1 or closed) else e1
        l1 = math.hypot(*e1) or 1e-6; l2 = math.hypot(*e2) or 1e-6
        n1 = (e1[1] / l1, -e1[0] / l1); n2 = (e2[1] / l2, -e2[0] / l2)
        if not ccw:
            n1 = (-n1[0], -n1[1]); n2 = (-n2[0], -n2[1])
        bx = n1[0] + n2[0]; bz = n1[1] + n2[1]
        bl = math.hypot(bx, bz) or 1e-6
        bx /= bl; bz /= bl
        dot = bx * n1[0] + bz * n1[1]
        k = d / max(0.40, dot)
        out.append((p1[0] + bx * k, p1[1] + bz * k))
    return out

def _force_up(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if sum(f.normal.z for f in bm.faces) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(ob.data); bm.free()

def poly_face_up(name, pts, y, mat, uvs=None):
    verts = [(p[0], y, p[1]) for p in pts]
    ob = mesh_obj(name, verts, [tuple(range(len(pts)))], mat, uvs=uvs)
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(ob.data); bm.free()
    _force_up(ob)
    return ob

def poly_ring(name, pts, d0, d1, y, mat, closed=True):
    a = offset_poly(pts, d0, closed); b = offset_poly(pts, d1, closed)
    n = len(pts)
    verts = [(p[0], y, p[1]) for p in a] + [(p[0], y, p[1]) for p in b]
    faces = []
    rng = n if closed else n - 1
    for i in range(rng):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    ob = mesh_obj(name, verts, faces, mat)
    _force_up(ob)
    return ob

def ellipse_block(name, cx, cz, rx0, rz0, rx1, rz1, y0, y1, mat, n=48):
    verts = []
    for (rx, rz, yy) in ((rx0, rz0, y0), (rx1, rz1, y1)):
        for i in range(n):
            a = 2 * math.pi * i / n
            verts.append((cx + rx * math.cos(a), yy, cz + rz * math.sin(a)))
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    faces.append(tuple(range(n, 2 * n)))
    faces.append(tuple(range(n - 1, -1, -1)))
    ob = mesh_obj(name, verts, faces, mat)
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data); bm.free()
    return ob

def bridge(name, pa, pb, width, yc, thick, mat, rail_h=0.72, npost=6):
    dx, dz = pb[0] - pa[0], pb[1] - pa[1]
    L = math.hypot(dx, dz); ux, uz = dx / L, dz / L; nx, nz = -uz, ux
    beam(name + "_deck", pa[0], pa[1], pb[0], pb[1], yc, thick, width, mat)
    for s in (-1, 1):
        off = s * (width / 2 - 0.10)
        ax, az = pa[0] + nx * off, pa[1] + nz * off
        bx, bz = pb[0] + nx * off, pb[1] + nz * off
        tag = "a" if s < 0 else "b"
        beam(name + "_rail_" + tag, ax, az, bx, bz, yc + thick / 2 + rail_h, 0.10, 0.12, mat)
        for i in range(npost + 1):
            t = i / npost
            px, pz = ax + (bx - ax) * t, az + (bz - az) * t
            cyls(name + "_post_%s_%d" % (tag, i), [(px, pz, yc, yc + thick / 2 + rail_h, 0.075)], mat, 6)

# 花生形湖岸控制点（x 东, z 南）：北宽盆 + 西侧束腰 + 南宽盆 + 东侧岛湾
# v5（2026-12-30 第二轮）：按图7 实拍俯视（与验收图同角度）从参考图提取的真实水岸轮廓重建
#   - 水岸轮廓数据 blender/lake_ref_polys.json（由 work/build_lake_ref_data.py 从图7 边缘分割得到）
#   - 参考图相机朝北俯视：图内 px→校园坐标 x = 133.4 + 0.142*(px-180)，z = 135 + 0.174*(py-300)
#   - 水体：主湖盆 + 西侧下伸水湾 + 东侧下绕水道；南岸两条绿楔半岛伸入湖中；圆形湖心岛居中偏左
#   - 岸线外：白石驳岸 0..1.0m、橙黄花带 1.0..2.25m（按参考图花带位置）、暗红步道 2.25..4.65m、浅色镶边
#   - 环湖整片公园草坪（不再用底模的湖滨椭圆绿地，避免草地压到北侧道路），岛/半岛/岸带按实拍散布树木
import json as _json
_ref = _json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "lake_ref_polys.json")))
L_OUT = chaikin([(p[0], p[1]) for p in _ref["water"]], 1)
IXC, IZC, IRX, IRZ = _ref["island"]

# ---- 公园绿地（圆角矩形，只铺到北侧道路以南）----
def _round_rect(x0, x1, z0, z1, r, n=7):
    pts = []
    for (cx, cz, a0) in ((x1 - r, z0 + r, -math.pi / 2), (x1 - r, z1 - r, 0.0), (x0 + r, z1 - r, math.pi / 2), (x0 + r, z0 + r, math.pi)):
        for i in range(n + 1):
            a = a0 + (math.pi / 2) * i / n
            pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    return pts
poly_face_up("lake2_park_lawn", _round_rect(126.2, 312.2, 110.0, 288.2, 15.0), -1.52, lakeGrass)

flowerOrange = make_mat("lm_flower_o", 0xd9742a, rough=0.85)
flowerYellow = make_mat("lm_flower_y", 0xe6b93a, rough=0.85)
# ---- 水岸分层（自下而上）：草坪 -1.52 → 步道 -1.47 → 岸石 -1.445 → 花带 -1.435 → 水面 -1.42
#      各层用「湖岸掩膜膨胀后填充」的多边形，避免窄湾/凹角处折线偏移自交出的毛刺 ----
for _i, _pts in enumerate(_ref["path_fill"]):
    poly_face_up("lake2_path_%d" % _i, [tuple(q) for q in _pts], -1.47, lakePath)
for _i, _pts in enumerate(_ref["rim_fill"]):
    poly_face_up("lake2_rim_%d" % _i, [tuple(q) for q in _pts], -1.445, lakeStone)
for _i, _pts in enumerate(_ref["flowers_fill"]):
    poly_face_up("lake2_flowerbed_%d" % _i, [tuple(q) for q in _pts], -1.435, flowerOrange if _i % 2 == 0 else flowerYellow)
_wx0 = min(q[0] for q in _ref["water"]); _wx1 = max(q[0] for q in _ref["water"])
_wz0 = min(q[1] for q in _ref["water"]); _wz1 = max(q[1] for q in _ref["water"])
_wuv = [((q[0] - _wx0) / (_wx1 - _wx0 + 1.0), (q[1] - _wz0) / (_wz1 - _wz0 + 1.0)) for q in L_OUT]
poly_face_up("lake2_water", L_OUT, -1.42, lakeWater, uvs=[_wuv])
_rng = random.Random(1229)
_rock_line = offset_poly(L_OUT, 0.90)
for k, i in enumerate(range(0, len(_rock_line), 4)):
    if _rng.random() < 0.30:
        continue
    p = _rock_line[i]
    rr = _rng.uniform(0.36, 0.68)
    px = p[0] + _rng.uniform(-0.3, 0.3); pz = p[1] + _rng.uniform(-0.3, 0.3)
    sphere("lake2_rock_%d" % k, px, pz, -1.30 + rr * 0.2, rr, lakeStone, 6, 4)

# ---- 环湖 / 半岛 / 岸带树群（参考图树掩膜采样 300 棵）+ 造景石 ----
lakeTreeA = make_mat("lm_laketree_a", 0x456f33, rough=0.92)
lakeTreeB = make_mat("lm_laketree_b", 0x35592a, rough=0.92)
def _tree_mesh(name, trees, mat):
    bm = bmesh.new()
    for (x, z, h, r) in trees:
        ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=6, radius1=r * 0.14, radius2=r * 0.08, depth=h * 0.55)
        bmesh.ops.translate(bm, verts=ret["verts"], vec=(x, -z, -1.52 + h * 0.275))
        for (dx, dz, dr, yr) in ((0.0, 0.0, 1.0, 0.72), (0.42 * r, -0.22 * r, 0.72, 0.56), (-0.36 * r, 0.30 * r, 0.68, 0.50)):
            ret = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r * dr)
            bmesh.ops.translate(bm, verts=ret["verts"], vec=(x + dx, -(z + dz), -1.52 + h * yr))
    return new_obj(name, bm, [mat])
_tr = _ref["trees"]
_tree_mesh("lake2_trees_a", [t for i, t in enumerate(_tr) if i % 2 == 0], lakeTreeA)
_tree_mesh("lake2_trees_b", [t for i, t in enumerate(_tr) if i % 2 == 1], lakeTreeB)

# ---- 东北岸木平台（图7 右上的棕色观景平台）----
box("lake2_deck", 272.6, 281.2, -1.36, -1.26, 152.4, 176.0, bridgeWood)

# ---- 圆形湖心岛（v6：用户要求岛改小至少一倍：半径 12.4×14.1 → 6.0×6.8；六角亭等比缩到 0.52 倍）----
IXC, IZC = float(_ref["island"][0]), float(_ref["island"][1])
IRX, IRZ = 6.0, 6.8
ellipse_block("lake2_island_rim", IXC, IZC, IRX + 0.60, IRZ + 0.60, IRX + 0.32, IRZ + 0.32, -1.58, -1.30, lakeStone, 48)
ellipse_block("lake2_island_mound", IXC, IZC, IRX - 0.30, IRZ - 0.30, IRX - 1.30, IRZ - 1.30, -1.30, -0.86, lakeGrass, 48)
ellipse_block("lake2_island_top", IXC, IZC, IRX - 1.30, IRZ - 1.30, IRX - 1.45, IRZ - 1.45, -0.86, -0.82, lakeGrass, 48)
for _i, (_dx, _dz, _rr) in enumerate([(-7.4, -3.8, 0.78), (7.2, -4.5, 0.74), (-7.0, 4.9, 0.72), (6.8, 5.4, 0.76), (0.4, -8.2, 0.62)]):
    sphere("lake2_bush_%d" % _i, IXC + _dx, IZC + _dz, -0.82 + _rr * 0.55, _rr, shrubMat, 8, 5)
# 岛南端灰色栈桥接南岸半岛
bridge("lake2_bridge_s", (IXC - 0.1, IZC + IRZ - 0.3), (219.4, 204.8), 1.8, -1.02, 0.22, bridgeGrey, 0.55, 6)

# ---- 湖心岛中央的六角亭（等比缩放 0.52） ----
pavRed = make_mat("lm_pav_red", 0x9c2a1e, rough=0.55, metal=0.05)
pavRoof = make_mat("lm_pav_roof", 0x3d5450, rough=0.55, metal=0.12)
pavTrim = make_mat("lm_pav_trim", 0xd9cdb2, rough=0.7)
PYY = -0.84
PS = 0.52
cone("lake2_pav_base1", IXC, IZC, PYY, PYY + 0.34 * PS, 4.6 * PS, 4.6 * PS, lakeStone, 6)
cone("lake2_pav_base2", IXC, IZC, PYY + 0.34 * PS, PYY + 0.54 * PS, 4.0 * PS, 4.0 * PS, lakeStone, 6)
_pav_cols = []
_pav_r = 3.15 * PS
for k in range(6):
    a = math.pi / 6 + k * math.pi / 3
    _pav_cols.append((IXC + _pav_r * math.cos(a), IZC + _pav_r * math.sin(a)))
cyls("lake2_pav_cols", [(x, z, PYY + 0.54 * PS, PYY + 3.72 * PS, 0.18 * PS) for (x, z) in _pav_cols], pavRed, 10)
for k in range(6):
    pa = _pav_cols[k]; pb = _pav_cols[(k + 1) % 6]
    beam("lake2_pav_ring_%d" % k, pa[0], pa[1], pb[0], pb[1], PYY + 3.62 * PS, 0.30 * PS, 0.24 * PS, pavRed)
    beam("lake2_pav_rail_%d" % k, pa[0], pa[1], pb[0], pb[1], PYY + 1.25 * PS, 0.10 * PS, 0.12 * PS, pavRed)
    beam("lake2_pav_rail2_%d" % k, pa[0], pa[1], pb[0], pb[1], PYY + 0.72 * PS, 0.08 * PS, 0.10 * PS, pavRed)
# 两层攒尖六角屋顶（深青灰）+ 宝顶
cone("lake2_pav_eave", IXC, IZC, PYY + 3.78 * PS, PYY + 4.28 * PS, 5.35 * PS, 3.15 * PS, pavRoof, 6)
cone("lake2_pav_eave_trim", IXC, IZC, PYY + 3.72 * PS, PYY + 3.82 * PS, 5.45 * PS, 5.42 * PS, pavTrim, 6)
cone("lake2_pav_roof", IXC, IZC, PYY + 4.28 * PS, PYY + 6.15 * PS, 3.35 * PS, 0.22 * PS, pavRoof, 6)
sphere("lake2_pav_finial", IXC, IZC, PYY + 6.32 * PS, 0.34 * PS, pavTrim, 10, 7)
cyls("lake2_pav_spire", [(IXC, IZC, PYY + 6.15 * PS, PYY + 6.9 * PS, 0.07 * PS)], pavTrim, 8)

# 荷花形喷泉（6 处，均位于水面内）
def flower(name, cx, cz, scale=1.0, n=8, y=-1.40):
    bm = bmesh.new()
    ret = bmesh.ops.create_circle(bm, cap_ends=True, cap_tris=False, segments=24, radius=0.95 * scale)
    bmesh.ops.translate(bm, verts=ret["verts"], vec=(cx, -cz, y))
    for k in range(n):
        a = 2 * math.pi * k / n + 0.18
        ret = bmesh.ops.create_circle(bm, cap_ends=True, cap_tris=False, segments=16, radius=1.0)
        for v in ret["verts"]:
            lx = v.co.x * 1.68 * scale
            ly = v.co.y * 0.64 * scale
            wx = cx + 2.05 * scale * math.cos(a) + lx * math.cos(a) - ly * math.sin(a)
            wy = -(cz + 2.05 * scale * math.sin(a) + lx * math.sin(a) + ly * math.cos(a))
            v.co.x, v.co.y, v.co.z = wx, wy, y
    return new_obj(name, bm, [fountain])

def foam(name, cx, cz, y, r):
    sphere(name + "_a", cx, cz, y, r, fountain, 10, 7)
    sphere(name + "_b", cx + r * 0.75, cz + r * 0.35, y - r * 0.15, r * 0.62, fountain, 10, 6)
    sphere(name + "_c", cx - r * 0.7, cz - r * 0.3, y - r * 0.2, r * 0.55, fountain, 10, 6)

# v4：按新俯视航拍（图3）湖面没有喷泉白花，去掉湖中喷泉

# ============================================================
# 5. 田径场：草坪贴图 + 五色阶梯看台（截图 01:25 / 宿舍楼背景）
# ============================================================
P_X0, P_X1, P_Z0, P_Z1 = -37.8, 35.2, 108.7, 266.1
P_CX, P_CZ = -1.3, 187.4

def draw_pitch(arr, w, h):
    stripes = 16
    arr[:, :, :3] = np.array(hex_srgb(0x5a9a3f), dtype=np.float32)
    for i in range(stripes):
        y0 = int(round(i * h / stripes)); y1 = int(round((i + 1) * h / stripes))
        arr[y0:y1, :, :3] = hex_srgb(0x8cc24c) if i % 2 == 0 else hex_srgb(0x5f9f40)
    xs = P_X0 + (np.arange(w)[None, :] + 0.5) / w * (P_X1 - P_X0)
    zs = P_Z0 + (np.arange(h)[:, None] + 0.5) / h * (P_Z1 - P_Z0)
    ax = np.abs(xs - P_CX); az = np.abs(zs - P_CZ)
    t = 0.18
    HL, HW = 58.0, 36.0     # v3：画线放大到 72×116m，球门几乎贴近弯道（按截图 01:25）
    m = ((np.abs(ax - HW) < t) & (az < HL)) | ((np.abs(az - HL) < t) & (ax < HW)) | ((az < t) & (ax < HW))
    m = m | (np.abs(np.hypot(xs - P_CX, zs - P_CZ) - 9.15) < t)
    m = m | ((np.abs(ax - 20.5) < t) & (az > HL - 16.5) & (az < HL)) | ((np.abs(az - (HL - 16.5)) < t) & (ax < 20.5))
    m = m | ((np.abs(ax - 9.2) < t) & (az > HL - 6.0) & (az < HL)) | ((np.abs(az - (HL - 6.0)) < t) & (ax < 9.2))
    m = m | (np.hypot(ax, az - (HL - 11.0)) < 0.32)
    # 球门（白框，略突出底线外）
    m = m | ((az > HL) & (az < HL + 1.8) & (ax < 3.7) & ((np.abs(ax - 3.7) < 0.28) | (np.abs(az - (HL + 1.8)) < 0.28)))
    arr[m, :3] = hex_srgb(0xf2f1ea)

IMG_PITCH = make_image("lm_pitch", 1024, 2048, draw_pitch)
stadGrass = make_mat("lm_stad_grass", rough=0.95, img=IMG_PITCH)

_pv = [(P_X0, -1.385, P_Z0), (P_X0, -1.385, P_Z1), (P_X1, -1.385, P_Z1), (P_X1, -1.385, P_Z0)]
_pu = [(0, 0), (0, 1), (1, 1), (1, 0)]
_ob = mesh_obj("stad_pitch", _pv, [(0, 1, 2, 3)], stadGrass, uvs=[_pu])
_force_up(_ob)

# ---- 看台 ----
STD_XF = -58.8
STD_ROWS = 14
STD_RISE = 0.40
STD_TREAD = 0.80
STD_BASE = 2.6
STD_Z0, STD_Z1 = 121.9, 252.7

def stand_steps(key, za, zb, mat):
    items = []
    for r in range(STD_ROWS):
        xf = STD_XF - r * STD_TREAD
        xb = xf - STD_TREAD
        items.append((xb, xf, STD_BASE, STD_BASE + (r + 1) * STD_RISE, za, zb))
    boxes("stad_steps_" + key, items, mat)

for key, za, zb, mat in [("y1", 122.6, 146.6, stadYellow), ("b1", 149.0, 173.0, stadBlue),
                         ("r1", 175.4, 199.4, stadRed), ("b2", 201.8, 225.8, stadBlue),
                         ("y2", 228.2, 252.2, stadYellow)]:
    stand_steps(key, za, zb, mat)
for i, (za, zb) in enumerate([(146.6, 149.0), (173.0, 175.4), (199.4, 201.8), (225.8, 228.2)]):
    stand_steps("aisle%d" % i, za, zb, stadWhite)

box("stad_front_wall", -59.0, -57.1, GY, STD_BASE, STD_Z0, STD_Z1, stadConcrete)
box("stad_front_cap", -59.55, -57.0, STD_BASE - 0.06, STD_BASE + 0.28, STD_Z0 - 0.2, STD_Z1 + 0.2, stadWhite)
doors = []; pil = []
for i in range(13):
    zc = 128.0 + 9.8 * i
    doors.append((-57.12, -57.02, GY + 0.15, GY + 2.05, zc - 0.95, zc + 0.95))
    pil.append((-57.16, -57.02, GY, STD_BASE - 0.1, zc + 4.15, zc + 4.85))
boxes("stad_front_doors", doors, stadDoor)
boxes("stad_front_pilasters", pil, stadWhite)

box("stad_back_wall", -72.5, -70.0, GY, 9.6, STD_Z0, STD_Z1, stadWhite)
box("stad_back_cap", -72.72, -69.85, 9.6, 9.9, STD_Z0 - 0.2, STD_Z1 + 0.2, stadWhite)

def prism(name, prof, z0, z1, mat):
    n = len(prof); verts = []
    for zz in (z0, z1):
        for (x, y) in prof:
            verts.append((x, y, zz))
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    ob = mesh_obj(name, verts, faces, mat)
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data); bm.free()
    return ob

_prof = [(STD_XF, GY), (STD_XF, STD_BASE + 0.32), (-70.0, STD_BASE + STD_ROWS * STD_RISE + 0.34),
         (-72.5, 9.74), (-72.5, GY)]
prism("stad_cheek_n", _prof, STD_Z0 - 0.02, STD_Z0 + 0.46, stadWhite)
prism("stad_cheek_s", _prof, STD_Z1 - 0.46, STD_Z1 + 0.02, stadWhite)

col("col_stand_2026", -72.6, -57.0, STD_Z0 - 0.1, STD_Z1 + 0.1, 9.95)

# ============================================================
# 6. 8、9号宿舍楼 dorm_*（截图 01:41）：x[-182,-88] z[176,284] 六层白色 U 形围合
#    v3：西南塔 + 东南塔（各 6 层大格窗）+ 前部 2 层门廊连廊（中央 12m 门洞）+ 北侧后方楼 + 西塔北长翼
# ============================================================
DX0, DX1, DZ0, DZ1 = -182.0, -88.0, 176.0, 284.0
DTOP = GY + 22.0            # 六层，屋顶标高 20.4
WT_X1 = -140.0              # 西塔（西南楼）x[-182,-140] z[236,284]
ET_X0 = -116.0              # 东塔（东南楼）x[-116,-88] z[240,284]
ET_Z0 = 240.0
WW_X1, WW_Z1 = -150.0, 236.0  # 西塔后方向北延伸的长翼 x[-182,-150] z[176,236]
BN_X0, BN_X1, BN_Z0, BN_Z1 = -148.0, -106.0, 196.0, 238.0  # 北侧后方 6 层楼
PX0, PX1, PZ0, PZ1 = -142.0, -116.0, 260.0, 284.0        # 前部 2 层门廊连廊裙房
PTOP = GY + 9.6

# ---- 主体体量 ----
box("dorm_w", DX0, WT_X1, GY, DTOP, 236.0, DZ1, dormWall)
box("dorm_wwing", DX0, WW_X1, GY, DTOP, DZ0, 236.0, dormWall)
box("dorm_e", ET_X0, DX1, GY, DTOP, ET_Z0, DZ1, dormWall)
box("dorm_n", BN_X0, BN_X1, GY, DTOP, BN_Z0, BN_Z1, dormWall)

# ---- 裙房：后部实体 + 前框架（左门廊 / 中 12m 大穿行门洞 / 右门廊） ----
box("dorm_pod_core", PX0, PX1, GY, PTOP, PZ0, 274.0, dormWall)
box("dorm_pod_upper", PX0, PX1, GY + 5.6, PTOP, 274.0, PZ1, dormWall)
box("dorm_pod_lint_l", PX0, -136.6, GY + 4.5, GY + 5.6, 274.0, PZ1, dormWall)
box("dorm_pod_lint_r", -121.4, PX1, GY + 4.5, GY + 5.6, 274.0, PZ1, dormWall)
_piers = [(PX0, -140.4), (-136.6, -135.1), (-122.9, -121.4), (-117.6, PX1)]
for _i, (_xa, _xb) in enumerate(_piers):
    box("dorm_pod_pier%d" % _i, _xa, _xb, GY, GY + 5.6, 274.0, PZ1, dormWall)
# 门廊凹口内的玻璃门厅 + 门
box("dorm_porch_l_glass", -140.4, -136.6, GY + 0.2, GY + 4.35, 273.86, 274.02, glassDark, 2.0, 2.4)
box("dorm_porch_r_glass", -121.4, -117.6, GY + 0.2, GY + 4.35, 273.86, 274.02, glassDark, 2.0, 2.4)
box("dorm_lobby_glass", -135.1, -122.9, GY + 0.2, GY + 5.4, 273.86, 274.02, glassDark, 2.0, 2.4)
box("dorm_lobby_door", -131.2, -126.8, GY + 0.18, GY + 3.4, 274.02, 274.14, dark)
box("dorm_lobby_mull", -129.06, -128.94, GY + 0.2, GY + 5.4, 274.02, 274.12, dormTrim)
box("dorm_porch_ceil_l", -140.4, -136.6, GY + 4.36, GY + 4.5, 274.0, PZ1, dormTrim)
box("dorm_porch_ceil_r", -121.4, -117.6, GY + 4.36, GY + 4.5, 274.0, PZ1, dormTrim)
box("dorm_portal_ceil", -135.1, -122.9, GY + 5.46, GY + 5.6, 274.0, PZ1, dormTrim)
box("dorm_porch_floor", PX0, PX1, GY, GY + 0.08, 274.0, PZ1 + 0.3, dormPave)

# ---- 大格窗：白色粗框 + 深色玻璃 + 十字窗棂 ----
WG = {k: [] for k in 'SNEW'}
WM = {k: [] for k in 'SNEW'}

def add_win(o, plane, c, yc, w=3.45, h=2.65):
    fw = 0.17; mw = 0.13
    x0, x1, y0, y1 = c - w / 2, c + w / 2, yc - h / 2, yc + h / 2
    if o == 'S':
        WG[o].append((x0, x1, y0, y1, plane - 0.02, plane + 0.10))
        z0, z1 = plane + 0.10, plane + 0.19
        WM[o] += [(x0 - fw, x1 + fw, y1, y1 + fw, z0, z1), (x0 - fw, x1 + fw, y0 - fw, y0, z0, z1),
                  (x0 - fw, x0, y0, y1, z0, z1), (x1, x1 + fw, y0, y1, z0, z1),
                  (c - mw / 2, c + mw / 2, y0, y1, z0, z1), (x0, x1, yc - mw / 2, yc + mw / 2, z0, z1)]
    elif o == 'N':
        WG[o].append((x0, x1, y0, y1, plane - 0.10, plane + 0.02))
        z0, z1 = plane - 0.19, plane - 0.10
        WM[o] += [(x0 - fw, x1 + fw, y1, y1 + fw, z0, z1), (x0 - fw, x1 + fw, y0 - fw, y0, z0, z1),
                  (x0 - fw, x0, y0, y1, z0, z1), (x1, x1 + fw, y0, y1, z0, z1),
                  (c - mw / 2, c + mw / 2, y0, y1, z0, z1), (x0, x1, yc - mw / 2, yc + mw / 2, z0, z1)]
    elif o == 'E':
        z0, z1 = c - w / 2, c + w / 2
        WG[o].append((plane - 0.02, plane + 0.10, y0, y1, z0, z1))
        xa, xb = plane + 0.10, plane + 0.19
        WM[o] += [(xa, xb, y1, y1 + fw, z0 - fw, z1 + fw), (xa, xb, y0 - fw, y0, z0 - fw, z1 + fw),
                  (xa, xb, y0, y1, z0 - fw, z0), (xa, xb, y0, y1, z1, z1 + fw),
                  (xa, xb, y0, y1, c - mw / 2, c + mw / 2), (xa, xb, yc - mw / 2, yc + mw / 2, z0, z1)]
    else:  # 'W'
        z0, z1 = c - w / 2, c + w / 2
        WG[o].append((plane - 0.10, plane + 0.02, y0, y1, z0, z1))
        xa, xb = plane - 0.19, plane - 0.10
        WM[o] += [(xa, xb, y1, y1 + fw, z0 - fw, z1 + fw), (xa, xb, y0 - fw, y0, z0 - fw, z1 + fw),
                  (xa, xb, y0, y1, z0 - fw, z0), (xa, xb, y0, y1, z1, z1 + fw),
                  (xa, xb, y0, y1, c - mw / 2, c + mw / 2), (xa, xb, yc - mw / 2, yc + mw / 2, z0, z1)]

UROWS = [GY + 6.25, GY + 9.55, GY + 12.85, GY + 16.15, GY + 19.45]
# 西塔南立面：左实墙 + 通高深色玻璃条（x -171..-166.6）+ 5 列×5 行大格窗 + 右白角
WCOLS = [-163.5, -159.0, -154.5, -150.0, -145.5]
for c in WCOLS:
    for yc in UROWS:
        add_win('S', DZ1, c, yc)
# 东塔南立面：3 列×5 行大格窗 + 深色玻璃条（x -101.3..-97.1）+ 右整面白墙
ECOLS = [-112.9, -108.45, -104.0]
for c in ECOLS:
    for yc in UROWS:
        add_win('S', DZ1, c, yc)
# 西塔后方向北长翼：东立面（朝院）与北立面
for zc in (185.0, 191.5, 198.0, 204.5, 211.0, 217.5, 224.0, 230.5):
    for yc in UROWS:
        add_win('E', WW_X1, zc, yc, w=2.6, h=2.4)
for xc in (-175.0, -168.0, -161.0, -154.0):
    for yc in UROWS:
        add_win('N', DZ0, xc, yc, w=2.6, h=2.4)
# 东塔西立面（朝院）
for zc in (245.0, 250.5, 256.0, 261.5, 267.0, 272.5, 278.0):
    for yc in UROWS:
        add_win('W', ET_X0, zc, yc, w=2.4, h=2.4)
# 北侧后方楼：南立面 4 组双联窄高窗 × 6 行；北立面 4 列×5 行
BROWS = [GY + 1.9 + 3.3 * i for i in range(6)]
for bay in (-140.5, -131.2, -121.9, -112.6):
    for off in (-1.25, 1.25):
        for yc in BROWS:
            add_win('S', BN_Z1, bay + off, yc, w=1.5, h=2.55)
for xc in (-140.5, -131.2, -121.9, -112.6):
    for yc in UROWS:
        add_win('N', BN_Z0, xc, yc, w=3.2, h=2.5)

for _o in 'SNEW':
    if WG[_o]:
        boxes("dorm_glass_" + _o, WG[_o], glassDark, 2.4, 2.2)
        boxes("dorm_mull_" + _o, WM[_o], dormTrim)

# 西塔 / 东塔南立面的通高深色玻璃条（带白框）
for nm, xa, xb in [("dorm_w_strip", -171.0, -166.6), ("dorm_e_strip", -101.3, -97.1)]:
    box(nm, xa, xb, GY + 4.5, GY + 20.6, DZ1 - 0.02, DZ1 + 0.12, glassDark, 2.0, 3.0)
    box(nm + "_fr_l", xa - 0.16, xa, GY + 4.4, GY + 20.75, DZ1 - 0.02, DZ1 + 0.18, dormTrim)
    box(nm + "_fr_r", xb, xb + 0.16, GY + 4.4, GY + 20.75, DZ1 - 0.02, DZ1 + 0.18, dormTrim)
    box(nm + "_fr_t", xa - 0.16, xb + 0.16, GY + 20.6, GY + 20.75, DZ1 - 0.02, DZ1 + 0.18, dormTrim)

# 首层：两塔窗下玻璃门厅 + 白色壁柱 + 窗上白色腰线
box("dorm_w_ground", -165.6, -144.0, GY + 0.25, GY + 3.5, DZ1 - 0.02, DZ1 + 0.10, glassDark, 2.2, 2.4)
box("dorm_w_fascia", -166.2, -143.4, GY + 3.5, GY + 4.6, DZ1 - 0.01, DZ1 + 0.16, dormTrim)
box("dorm_e_ground", -114.8, -102.2, GY + 0.25, GY + 3.5, DZ1 - 0.02, DZ1 + 0.10, glassDark, 2.2, 2.4)
box("dorm_e_fascia", -115.4, -101.6, GY + 3.5, GY + 4.6, DZ1 - 0.01, DZ1 + 0.16, dormTrim)
wpil = []
for c in [-166.0, -161.2, -156.2, -151.2, -146.2, -142.4]:
    wpil.append((c - 0.22, c + 0.22, GY, GY + 3.55, DZ1, DZ1 + 0.22))
for c in [-114.8, -110.7, -106.2, -101.8]:
    wpil.append((c - 0.22, c + 0.22, GY, GY + 3.55, DZ1, DZ1 + 0.22))
boxes("dorm_ground_piers", wpil, dormTrim)

# ---- 屋顶：白色屋面板 + 女儿墙 + 机房/设备 ----
box("dorm_roof_w", DX0 + 0.4, WT_X1 - 0.4, DTOP, DTOP + 0.16, 236.4, DZ1 - 0.4, dormRoof)
box("dorm_roof_ww", DX0 + 0.4, WW_X1 - 0.4, DTOP, DTOP + 0.16, DZ0 + 0.4, 235.6, dormRoof)
box("dorm_roof_e", ET_X0 + 0.4, DX1 - 0.4, DTOP, DTOP + 0.16, ET_Z0 + 0.4, DZ1 - 0.4, dormRoof)
box("dorm_roof_n", BN_X0 + 0.4, BN_X1 - 0.4, DTOP, DTOP + 0.16, BN_Z0 + 0.4, BN_Z1 - 0.4, dormRoof)
box("dorm_roof_pod", PX0 + 0.3, PX1 - 0.3, PTOP, PTOP + 0.16, PZ0 + 0.3, PZ1 - 0.3, dormRoof)

def roof_parapet(name, x0, x1, z0, z1, y0, top, mat=None, t=0.38):
    mat = mat or dormTrim
    boxes(name, [
        (x0, x1, y0, top, z0, z0 + t),
        (x0, x1, y0, top, z1 - t, z1),
        (x0, x0 + t, y0, top, z0, z1),
        (x1 - t, x1, y0, top, z0, z1)], mat)

roof_parapet("dorm_para_w", DX0, WT_X1, 236.0, DZ1, DTOP, DTOP + 0.72)
roof_parapet("dorm_para_ww", DX0, WW_X1, DZ0, 236.0, DTOP, DTOP + 0.72)
roof_parapet("dorm_para_e", ET_X0, DX1, ET_Z0, DZ1, DTOP, DTOP + 0.72)
roof_parapet("dorm_para_n", BN_X0, BN_X1, BN_Z0, BN_Z1, DTOP, DTOP + 0.72)
roof_parapet("dorm_para_pod", PX0, PX1, PZ0, PZ1, PTOP, PTOP + 0.62)

# 屋面设备房 / 空调箱（截图：每栋屋顶 1 个白色机房舱 + 小箱）
eq = [
    (-163.5, -152.5, DTOP + 0.16, DTOP + 2.8, 257.0, 268.0),
    (-148.5, -143.5, DTOP + 0.16, DTOP + 1.5, 247.0, 252.0),
    (-109.5, -98.5, DTOP + 0.16, DTOP + 2.8, 257.0, 268.0),
    (-112.0, -107.0, DTOP + 0.16, DTOP + 1.4, 247.0, 252.0),
    (-134.0, -124.0, DTOP + 0.16, DTOP + 2.5, 208.0, 218.0),
    (-170.0, -164.0, DTOP + 0.16, DTOP + 1.3, 214.0, 220.0),
    (-160.0, -154.0, DTOP + 0.16, DTOP + 1.2, 196.0, 202.0),
]
boxes("dorm_roof_equip", eq, dormTrim)
box("dorm_roof_pod_eq", -132.0, -126.0, PTOP + 0.16, PTOP + 1.5, 262.0, 267.5, dormTrim)

# ---- 台阶、广场、庭院 ----
box("dorm_plaza", DX0 - 2.0, DX1 + 2.0, GY, GY + 0.10, DZ1, DZ1 + 9.5, dormPave)
box("dorm_step_p1", -135.6, -122.4, GY, GY + 0.28, DZ1 + 0.2, DZ1 + 2.8, dormPave)
box("dorm_step_p2", -136.2, -121.8, GY, GY + 0.14, DZ1 + 2.8, DZ1 + 4.4, dormPave)
box("dorm_step_l", -140.9, -136.1, GY, GY + 0.16, DZ1 + 0.2, DZ1 + 1.8, dormPave)
box("dorm_step_r", -121.9, -117.1, GY, GY + 0.16, DZ1 + 0.2, DZ1 + 1.8, dormPave)
box("dorm_court_pave", -150.0, -106.0, GY, GY + 0.10, BN_Z1, PZ0, dormPave)
_lawn_pts = [(-128.0 + 10.5 * math.cos(2 * math.pi * i / 40), 249.0 + 6.2 * math.sin(2 * math.pi * i / 40)) for i in range(40)]
poly_face_up("dorm_court_lawn", _lawn_pts, GY + 0.14, lawnMat)
# 裙房屋顶平台上的弧形草坪（截图中的绿色弧边）
_p_lawn = [(-138.6 + 5.2 * math.cos(2 * math.pi * i / 36), 265.5 + 3.4 * math.sin(2 * math.pi * i / 36)) for i in range(36)]
_p_lawn = [p for p in _p_lawn if p[0] >= PX0 + 0.5 and p[1] >= PZ0 + 0.5]
if len(_p_lawn) >= 3:
    poly_face_up("dorm_pod_lawn", _p_lawn, PTOP + 0.20, lawnMat)

# ---- 碰撞盒 ----
col("col_dorm_w", DX0, WT_X1, 236.0, DZ1, DTOP + 1.0)
col("col_dorm_ww", DX0, WW_X1, DZ0, 236.0, DTOP + 1.0)
col("col_dorm_e", ET_X0, DX1, ET_Z0, DZ1, DTOP + 1.0)
col("col_dorm_n", BN_X0, BN_X1, BN_Z0, BN_Z1, DTOP + 1.0)
col("col_dorm_pod_back", PX0, PX1, PZ0, 274.0, PTOP + 0.8)
for _i, (_xa, _xb) in enumerate(_piers):
    col("col_dorm_pod_pier%d" % _i, _xa, _xb, 274.0, PZ1, PTOP + 0.8)

# ============================================================
# v8 行政办公楼（按用户航拍图三重做：深色弧形玻璃圆厅 + 白柱竖排"行政办公楼" + 东翼白色长楼）
# ============================================================
admConcrete = make_mat("lm_adm_concrete", 0xb9bdbd, rough=0.86)
admGlass = make_mat("lm_adm_glass", 0x1b2b38, rough=0.08, metal=0.72)
admFrame = make_mat("lm_adm_frame", 0x2a3138, rough=0.5, metal=0.3)
admBlack = make_mat("lm_adm_black", 0x121416, rough=0.55)
admRoof = make_mat("lm_adm_roof", 0x3a3f43, rough=0.9)
admWhite = make_mat("lm_adm_white", 0xeceeea, rough=0.72)
admWin = make_mat("lm_adm_win", 0x3d5a78, rough=0.22, metal=0.35)
admAC = make_mat("lm_adm_ac", 0xe8e9e6, rough=0.6, metal=0.1)

def text_s(name, body, size, x, y, z, mat, extrude=0.03):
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
    ob.matrix_world = Matrix(((1, 0, 0, x), (0, 0, -1, -z), (0, 1, 0, y), (0, 0, 0, 1)))
    return ob

ARX, ARZ, AR = 151.3, -246.2, 9.3
ATOP = 21.2
cone("admin_plinth", ARX, ARZ, GY, GY + 0.55, AR + 0.55, AR + 0.45, admWhite, 36)
cone("admin_ground_glass", ARX, ARZ, GY + 0.55, 4.3, AR - 1.5, AR - 1.5, admGlass, 36)
_arc_cols = []
for _k in range(16):
    _a = 2 * math.pi * _k / 16.0
    _arc_cols.append((ARX + (AR - 0.15) * math.cos(_a), ARZ + (AR - 0.15) * math.sin(_a), GY + 0.55, 4.3, 0.34))
cyls("admin_arcade_cols", _arc_cols, admConcrete, 10)
cone("admin_rot_glass", ARX, ARZ, 4.3, 20.5, AR, AR, admGlass, 40)
for _yy in (8.5, 12.5, 16.5):
    cone("admin_band_%d" % int(_yy * 10), ARX, ARZ, _yy, _yy + 0.22, AR + 0.06, AR + 0.06, admFrame, 40)
for _k in range(20):
    _a = 2 * math.pi * (_k + 0.5) / 20.0
    _mx = ARX + (AR + 0.03) * math.cos(_a)
    _mz = ARZ + (AR + 0.03) * math.sin(_a)
    box("admin_mullion_%02d" % _k, _mx - 0.09, _mx + 0.09, 4.3, 20.5, _mz - 0.09, _mz + 0.09, admFrame)
cone("admin_top_fascia", ARX, ARZ, 20.5, ATOP, AR + 0.55, AR + 0.5, admWhite, 40)
cone("admin_roof_slab", ARX, ARZ, ATOP, ATOP + 0.14, AR + 0.35, AR + 0.35, admRoof, 40)
box("admin_roof_ph", ARX - 3.2, ARX + 4.4, ATOP + 0.14, ATOP + 2.0, ARZ - 2.6, ARZ + 3.0, roofBox)
box("admin_roof_eq", ARX - 1.0, ARX + 1.8, ATOP + 0.14, ATOP + 1.1, ARZ - 5.8, ARZ - 3.8, roofBox)

ACX0, ACX1, ACZ0, ACZ1 = 139.5, 143.3, -236.8, -233.4
box("admin_name_col", ACX0, ACX1, GY, ATOP + 0.6, ACZ0, ACZ1, admWhite, pu=4.0, pv=4.0)
for _i, _ch in enumerate("行政办公楼"):
    text_s("admin_txt_%d" % _i, _ch, 1.8, (ACX0 + ACX1) / 2.0, 17.4 - _i * 2.42, ACZ1 + 0.07, admBlack, extrude=0.05)

AWX0, AWX1, AWZ0, AWZ1 = 114.3, 142.0, -251.2, -233.8
box("admin_wing", AWX0, AWX1, GY, ATOP, AWZ0, AWZ1, admWhite, pu=5.0, pv=5.0)
box("admin_wing_base", AWX0 - 0.08, AWX1 + 0.08, GY, GY + 0.7, AWZ0 - 0.08, AWZ1 + 0.08, admConcrete)
box("admin_wing_roof", AWX0 - 0.25, AWX1 + 0.25, ATOP, ATOP + 0.35, AWZ0 - 0.25, AWZ1 + 0.25, admConcrete)
box("admin_wing_ph", AWX0 + 4.0, AWX1 - 7.0, ATOP + 0.35, ATOP + 1.9, AWZ0 + 2.5, AWZ0 + 9.0, roofBox)
box("admin_wing_eq", AWX1 - 5.5, AWX1 - 3.2, ATOP + 0.35, ATOP + 1.4, AWZ0 + 10.5, AWZ0 + 12.8, roofBox)
for _r in range(6):
    _yc = GY + 2.1 + _r * 3.62
    for _c in range(10):
        _xc = AWX0 + 2.0 + _c * 2.42
        box("admin_win_s_%d_%d" % (_r, _c), _xc - 0.72, _xc + 0.72, _yc, _yc + 2.15, AWZ1 - 0.02, AWZ1 + 0.12, admWin)
        box("admin_sill_s_%d_%d" % (_r, _c), _xc - 0.82, _xc + 0.82, _yc - 0.16, _yc, AWZ1, AWZ1 + 0.22, admWhite)
    if _r < 5:
        for _cc in (1, 4, 7):
            _xc = AWX0 + 2.0 + _cc * 2.42 + 1.15
            box("admin_ac_s_%d_%d" % (_r, _cc), _xc - 0.42, _xc + 0.42, _yc - 0.35, _yc + 0.40, AWZ1, AWZ1 + 0.38, admAC)
for _r in range(5):
    _yc = GY + 3.2 + _r * 3.62
    for _c in range(4):
        _zc = AWZ0 + 3.4 + _c * 3.4
        box("admin_win_w_%d_%d" % (_r, _c), AWX0 - 0.12, AWX0 + 0.02, _yc, _yc + 2.0, _zc - 0.8, _zc + 0.8, admWin)
# 北立面窗格（6 层 × 10 列）
for _r in range(6):
    _yc = GY + 2.1 + _r * 3.62
    for _c in range(10):
        _xc = AWX0 + 2.0 + _c * 2.42
        box("admin_win_n_%d_%d" % (_r, _c), _xc - 0.72, _xc + 0.72, _yc, _yc + 2.15, AWZ0 - 0.12, AWZ0 + 0.02, admWin)
        box("admin_sill_n_%d_%d" % (_r, _c), _xc - 0.82, _xc + 0.82, _yc - 0.16, _yc, AWZ0 - 0.22, AWZ0, admWhite)
# 东立面窗格（6 层 × 4 列）
for _r in range(6):
    _yc = GY + 2.1 + _r * 3.62
    for _c in range(4):
        _zc = AWZ1 - 2.8 - _c * 4.0
        box("admin_win_e_%d_%d" % (_r, _c), AWX1 - 0.02, AWX1 + 0.12, _yc, _yc + 2.15, _zc - 0.85, _zc + 0.85, admWin)
lx0, lx1, lz = 103.0, 113.0, -232.2
box("admin_led_screen", lx0, lx1, 0.1, 5.3, lz - 0.25, lz - 0.05, admBlack)
box("admin_led_frame_t", lx0 - 0.25, lx1 + 0.25, 5.3, 5.6, lz - 0.3, lz, admWhite)
box("admin_led_frame_b", lx0 - 0.25, lx1 + 0.25, -0.2, 0.1, lz - 0.3, lz, admWhite)
box("admin_led_frame_l", lx0 - 0.25, lx0, -0.2, 5.6, lz - 0.3, lz, admWhite)
box("admin_led_frame_r", lx1, lx1 + 0.25, -0.2, 5.6, lz - 0.3, lz, admWhite)
for _px in (lx0 + 1.2, lx1 - 1.2):
    box("admin_led_post_%d" % int(_px), _px - 0.18, _px + 0.18, GY, 3.0, lz - 0.22, lz - 0.05, admWhite)

col("col_admin_rot", ARX - 8.2, ARX + 8.2, ARZ - 8.2, ARZ + 8.2, ATOP + 0.4)
col("col_admin_col", ACX0, ACX1, ACZ0, ACZ1, ATOP + 0.6)
col("col_admin_wing", AWX0, AWX1, AWZ0, AWZ1, ATOP + 0.4)
col("col_admin_led", lx0 - 0.25, lx1 + 0.25, lz - 0.3, lz, 5.6)

# ============================================================
# v8 教学楼A ↔ 化工医药实训楼 之间架空连廊门洞（按用户实拍图二）
# ============================================================
wgConcrete = make_mat("lm_wg_concrete", 0xb4b8b6, rough=0.88)
wgSoffit = make_mat("lm_wg_soffit", 0x8f9493, rough=0.9)
wgWin = make_mat("lm_wg_win", 0x2f4a63, rough=0.2, metal=0.4)
wgAC = make_mat("lm_wg_ac", 0xeeeeea, rough=0.6)

WGX0, WGX1, WGZ0, WGZ1 = 258.0, 273.0, -126.4, -107.6
WGY0, WGY1 = 7.9, 21.6
box("wg_body", WGX0, WGX1, WGY0, WGY1, WGZ0, WGZ1, admWhite, pu=3.2, pv=3.2)
box("wg_body_band_b", WGX0 - 0.06, WGX1 + 0.06, WGY0 - 0.55, WGY0 + 0.02, WGZ0 - 0.06, WGZ1 + 0.06, wgConcrete)
box("wg_body_roof", WGX0 - 0.3, WGX1 + 0.3, WGY1, WGY1 + 0.42, WGZ0 - 0.3, WGZ1 + 0.3, wgConcrete)
box("wg_body_roof_eq", WGX0 + 6.0, WGX0 + 13.5, WGY1 + 0.42, WGY1 + 1.7, WGZ0 + 7.0, WGZ0 + 14.0, roofBox)
box("wg_soffit", WGX0 - 0.04, WGX1 + 0.04, WGY0 - 0.42, WGY0 - 0.02, WGZ0 + 0.02, WGZ1 - 0.02, wgSoffit)
_wgp = [(WGX0 + 1.0, WGX0 + 3.1, WGZ0 + 1.2, WGZ0 + 3.2), (WGX1 - 3.1, WGX1 - 1.0, WGZ0 + 1.2, WGZ0 + 3.2),
        (WGX0 + 1.0, WGX0 + 3.1, WGZ1 - 3.2, WGZ1 - 1.2), (WGX1 - 3.1, WGX1 - 1.0, WGZ1 - 3.2, WGZ1 - 1.2)]
for _i, (_a, _b, _c, _d) in enumerate(_wgp):
    box("wg_pier_%d" % _i, _a, _b, GY, WGY0 - 0.4, _c, _d, wgConcrete, pu=2.4, pv=2.4)
    box("wg_pier_cap_%d" % _i, _a - 0.18, _b + 0.18, WGY0 - 0.85, WGY0 - 0.4, _c - 0.18, _d + 0.18, wgConcrete)
    box("wg_pier_base_%d" % _i, _a - 0.12, _b + 0.12, GY, GY + 0.5, _c - 0.12, _d + 0.12, wgConcrete)
for _face, _fx in (("w", WGX0 - 0.02), ("e", WGX1 - 0.1)):
    for _r in range(3):
        _yc = WGY0 + 1.05 + _r * 4.35
        for _c in range(5):
            _zc = WGZ0 + 4.0 + _c * 5.35
            box("wg_win_%s_%d_%d" % (_face, _r, _c), _fx, _fx + 0.12, _yc, _yc + 2.45, _zc - 1.05, _zc + 1.05, wgWin)
            box("wg_wsill_%s_%d_%d" % (_face, _r, _c), _fx, _fx + 0.26, _yc - 0.14, _yc, _zc - 1.15, _zc + 1.15, admWhite)
        if _r < 2:
            for _cc in (0, 2, 4):
                _zc = WGZ0 + 4.0 + _cc * 5.35 + 1.75
                if _face == "w":
                    box("wg_ac_w_%d_%d" % (_r, _cc), _fx - 0.42, _fx, _yc - 0.35, _yc + 0.4, _zc - 0.48, _zc + 0.48, wgAC)
                else:
                    box("wg_ac_e_%d_%d" % (_r, _cc), _fx + 0.02, _fx + 0.44, _yc - 0.35, _yc + 0.4, _zc - 0.48, _zc + 0.48, wgAC)
for _face, _fz in (("s", WGZ1 - 0.1), ("n", WGZ0 - 0.02)):
    for _r in range(3):
        _yc = WGY0 + 1.05 + _r * 4.35
        for _c in range(6):
            _xc = WGX0 + 3.2 + _c * 4.6
            box("wg_win_%s_%d_%d" % (_face, _r, _c), _xc - 0.95, _xc + 0.95, _yc, _yc + 2.3, _fz, _fz + 0.12, wgWin)
for _i, (_a, _b, _c, _d) in enumerate(_wgp):
    col("col_wg_pier_%d" % _i, _a - 0.12, _b + 0.12, _c - 0.12, _d + 0.12, WGY0)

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