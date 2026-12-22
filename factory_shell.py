# SPDX-License-Identifier: GPL-3.0-or-later
"""Single-box industrial building generator. All construction distances are metres."""
bl_info = {
    "name": "厂房生成器 | Factory Shell",
    "author": "Studio Tools",
    "version": (0, 1, 0),
    "blender": (4, 3, 0),
    "location": "3D View > Sidebar > 厂房",
    "description": "按单个长方体的外廓创建可换款的工业厂房白模",
    "category": "Add Mesh",
}

import math
import random
from itertools import product

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, PointerProperty
from mathutils import Vector

FACES = ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
         (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))


class Geometry:
    def __init__(self):
        self.verts = []
        self.faces = []
        self.side = 0

    def add(self, points, faces):
        base = len(self.verts)
        for x, y, z in points:
            if self.side == 1:
                x, y = -y, x
            elif self.side == 2:
                x, y = -x, -y
            elif self.side == 3:
                x, y = y, -x
            self.verts.append((x, y, z))
        self.faces.extend(tuple(base + i for i in f) for f in faces)

    def box(self, x, y, z, w, d, h, tilt=0.0, yaw=0.0):
        if min(w, d, h) < 1e-6:
            return
        a, b, c = w / 2, d / 2, h / 2
        co, si = math.cos(tilt), math.sin(tilt)
        u, v = math.cos(yaw), math.sin(yaw)
        pts = []
        for i, j, k in ((-a,-b,-c), (a,-b,-c), (a,b,-c), (-a,b,-c),
                        (-a,-b,c), (a,-b,c), (a,b,c), (-a,b,c)):
            q = j*co - k*si
            pts.append((x + i*u - q*v, y + i*v + q*u, z + j*si + k*co))
        self.add(pts, FACES)

    def ring(self, x, y, z, outer, inner, height, count=32):
        pts, faces = [], []
        for radius, level in ((outer,z),(outer,z+height),(inner,z+height),(inner,z)):
            for i in range(count):
                a = i*math.tau/count
                pts.append((x+radius*math.cos(a), y+radius*math.sin(a), level))
        for j in range(4):
            for i in range(count):
                a, b = j*count, (j+1)%4*count
                n = (i+1)%count
                faces.append((a+i, a+n, b+n, b+i))
        self.add(pts, faces)


def centred(n, step):
    return [(i-(n-1)/2)*step for i in range(n)]


def facade(g, width, depth, height, opts, front):
    # Local distance from the outer face increases towards the inside.
    def slab(l, r, out, back, bottom, top):
        g.box((l+r)/2, (out+back-depth)/2, (bottom+top)/2,
              r-l, back-out, top-bottom)

    limit = width/2 - .15
    bays = max(1, round((width-.8)/opts.pitch))
    if front and opts.door == 'PAIR':
        bays = max(2, bays)
    pitch = (width-.8)/bays
    clear = pitch-.45
    doors = set()
    if front and opts.door != 'NONE':
        doors = {'CENTER': {bays//2}, 'LEFT': {0}, 'RIGHT': {bays-1},
                 'PAIR': {bays//4, bays-1-bays//4}}[opts.door]
    sill = .62*height if opts.windows == 'HIGH' else .44*height
    head = min(height-.45, sill+min(1.5, height*.21))
    openings = []
    for i, mid in enumerate(centred(bays, pitch)):
        if i in doors:
            w = min(4.6, clear, height*.79)
            openings.append((mid-w/2, mid+w/2, 0, min(4.8, height*.73), True))
        elif opts.windows != 'NONE':
            w = clear*(.7 if opts.windows == 'SPLIT' else .97)
            openings.append((mid-w/2, mid+w/2, sill, head, False))
    # Merge window spans across adjacent bays where no structural post intervenes.
    if not opts.frame and opts.windows in {'STRIP', 'HIGH'}:
        joined = []
        for op in openings:
            if joined and not op[4] and not joined[-1][4]:
                joined[-1] = (joined[-1][0], *op[1:])
            else:
                joined.append(op)
        openings = joined

    def wall(l, r, lo, hi):
        slab(l,r,.15,.35,lo,hi)
        if lo == 0:
            slab(l,r,.08,.159,0,min(.32,hi))

    last = -limit
    for l, r, lo, hi, door in openings:
        wall(last,l,0,height)
        if lo > 0:
            wall(l,r,0,lo)
        wall(l,r,hi,height)
        last = r
        if door:
            # Recessed roller shutter with guides, hood and horizontal slats.
            slab(l,r,.285,.36,0,hi)
            for edge in (l,r):
                slab(edge-.084,edge+.084,.036,.278,0,hi+.09)
            slab(l-.115,r+.115,.006,.27,hi-.018,hi+.205)
            n = max(4,round(hi/.19))
            for j in range(n):
                z = j*hi/n
                slab(l+.076,r-.076,.244,.29,z+.006,z+hi/n-.006)
            slab(l+.07,r-.07,.2,.25,0,.072)
        else:
            # Window backing is inset. The frame and reveals read in solid shading.
            slab(l,r,.302,.349,lo,hi)
            for z in (lo,hi):
                slab(l-.07,r+.07,.064,.29,z-.058,z+.058)
            n = max(1, round((r-l)/1.55))
            for j in range(n+1):
                x = l+(r-l)*j/n
                thick = .05 if j in (0,n) else .024
                slab(x-thick,x+thick,.11 if thick>.03 else .22,.31,lo+.03,hi-.03)
            slab(l-.095,r+.095,.025,.16,lo-.08,lo-.041)
    wall(last,limit,0,height)
    if opts.wall == 'RIB':
        n = round((width-.70)/.255)
        for x in centred(n,(width-.70)/n):
            bottom = .32
            for l,r,lo,hi,_ in openings:
                if l-.095 <= x <= r+.095:
                    slab(x-.022,x+.022,.106,.151,bottom,lo-.05)
                    bottom = hi+.055
                    break
            slab(x-.022,x+.022,.106,.151,bottom,height-.06)
    if opts.frame:
        for j in range(1,bays):
            x = -.5*width+.4+j*pitch
            slab(x-.092,x+.092,.027,.157,0,height)
            slab(x-.13,x+.13,.008,.12,0,.43)
        slab(-limit,limit,.025,.157,height-.28,height-.08)


def solar(g,w,d,deck):
    # Rows of tilted framed modules, split into serviceable banks.
    cols = max(1, int((w-1.2)/1.14))
    rows = max(1, int((d-1.25)/2.36))
    banks = max(1,math.ceil(cols/10))
    nx = max(1,int((w-1.05-(banks-1)*.58)/(1.15*banks)))
    span = nx*1.15
    tilt = math.radians(9)
    for y in centred(rows,2.36):
        for xc in centred(banks,span+.58):
            for dy in (-.72,.72):
                high = .226 + dy*math.tan(tilt)
                g.box(xc,y+dy,deck+high,span-.07,.075,.08)
                for j in centred(max(2,math.ceil(span/2.8)),max(0,span-.5)/max(1,math.ceil(span/2.8)-1)):
                    g.box(xc+j,y+dy,deck+high/2,.062,.063,high)
            for offset in centred(nx,1.15):
                x = xc+offset
                g.box(x,y,deck+.29,1.113,2.04,.065,tilt)
                for side in (-1,1):
                    g.box(x+side*.541,y,deck+.326,.028,2.039,.022,tilt)
                    g.box(x,y+side*.988,deck+.326+side*.988*math.tan(tilt),1.06,.028,.023,tilt)
                g.box(x,y,deck+.325,1.06,.018,.018,tilt)


def ventilation(g,w,d,deck):
    nx, ny = max(1,round(w/8)), max(1,round(d/9))
    for x in centred(nx,w/nx):
        for y in centred(ny,d/ny):
            g.box(x,y,deck+.09,2.62,1.52,.18)
            g.box(x,y,deck+.52,2.43,1.32,.74)
            for s in (-1,1):
                for j in range(7):
                    g.box(x,y+s*.691,deck+.265+j*.085,2.25,.092,.037,s*.24)
            g.box(x,y,deck+.91,2.50,1.40,.075)
            for xc in (x-.59,x+.59):
                g.ring(xc,y,deck+.944,.521,.468,.112)
                for j in range(5):
                    g.box(xc,y,deck+1,.9,.068,.03,0,j*math.pi/5)
                g.ring(xc,y,deck+1,.125,.003,.053,16)


def generate(w,d,h,opts):
    g = Geometry()
    roof = opts.roof
    delta = {'BARE':.235,'SOLAR':.326+1.0195*math.sin(math.radians(9))+.011*math.cos(math.radians(9)),'VENT':1.056}[roof]
    deck = h-delta
    g.box(0,0,.042,w-.65,d-.65,.084)
    g.box(0,0,deck-.095,w-.22,d-.22,.19)
    for side in range(4):
        g.side = side
        a,b = (d,w) if side%2 else (w,d)
        facade(g,a,b,deck-.122,opts,int(opts.front)==side)
        g.box(0,-b/2+.126,deck-.015,a-.008,.21,.173)
        g.box(0,-b/2+.11,deck+.104,a-(.22 if side%2 else 0),.166,.206)
        g.box(0,-b/2+.1125,deck+.213,a-(.45 if side%2 else 0),.225,.044)
    g.side=0
    for sx,sy in product((-1,1),repeat=2):
        if opts.posts:
            g.box(sx*(w/2-.148),sy*(d/2-.148),(deck-.083)/2,.277,.277,deck-.083)
            g.box(sx*(w/2-.169),sy*(d/2-.169),.224,.338,.338,.448)
        else:
            g.box(sx*(w/2-.219),sy*(d/2-.219),.16,.25,.25,.32)
    if roof=='SOLAR':
        solar(g,w,d,deck)
    elif roof=='VENT':
        ventilation(g,w,d,deck)
    return g


class FS_Settings(bpy.types.PropertyGroup):
    source: PointerProperty(type=bpy.types.Mesh, options={'HIDDEN'})
    wall: EnumProperty(name="墙面", items=[
        ('RIB','竖向栅格','竖向压型板'), ('PLAIN','普通','平整墙面')])
    roof: EnumProperty(name="屋顶", items=[
        ('BARE','无装饰','平屋顶'), ('SOLAR','太阳能板','倾斜光伏阵列'),
        ('VENT','通风设备','带双风扇的屋顶机组')], default='SOLAR')
    windows: EnumProperty(name="窗户", items=[
        ('STRIP','横向带窗','连续窗带'),('SPLIT','分段窗','按开间分组'),
        ('HIGH','高窗','提高窗台'),('NONE','无窗','封闭墙面')])
    door: EnumProperty(name="卷帘门", items=[
        ('CENTER','中部','靠近中间的开间'),('LEFT','左侧','左端开间'),
        ('RIGHT','右侧','右端开间'),('PAIR','双门','两处卷帘门'),('NONE','无门','无卷帘门')])
    front: EnumProperty(name="正面", items=[
        ('0','−Y','局部负 Y'),('1','+X','局部正 X'),('2','+Y','局部正 Y'),('3','−X','局部负 X')])
    pitch: FloatProperty(name="开间参考值 (m)", description="按每面墙的可用长度等分开间",
                         min=3,max=12,default=5.5,precision=1)
    frame: BoolProperty(name="加强框架", default=False)
    posts: BoolProperty(name="边缘立柱",default=True)


def bounds(obj, scene):
    if obj is None or obj.type != 'MESH' or obj.mode != 'OBJECT':
        raise ValueError('请在物体模式选择一个长方体')
    if not obj.is_editable or obj.library or obj.override_library:
        raise ValueError('请选择本地可编辑的 Cube')
    settings = obj.factory_shell
    src = settings.source or obj.data
    if obj.modifiers or obj.data.shape_keys or src.shape_keys:
        raise ValueError('请选择没有修改器或形态键的基础 Cube')
    if len(src.vertices)!=8 or len(src.polygons)!=6 or any(len(p.vertices)!=4 for p in src.polygons):
        raise ValueError('需要一个 8 顶点、6 个四边面的基础 Cube')
    pts=[v.co[:] for v in src.vertices]
    lo,hi=Vector(tuple(map(min,zip(*pts)))),Vector(tuple(map(max,zip(*pts))))
    if set(pts)!=set(product(*zip(lo,hi))) or min(hi-lo) <= 0:
        raise ValueError('基础网格需要沿局部坐标轴对齐，请在物体模式旋转')
    m=obj.matrix_world.to_3x3()
    scale=Vector([v.length * scene.unit_settings.scale_length for v in m.col])
    if min(scale)<1e-8 or any(abs(m.col[i].normalized().dot(m.col[j].normalized()))>1e-5
                             for i,j in ((0,1),(1,2),(2,0))):
        raise ValueError('请先移除零缩放或剪切变换')
    dims=tuple((hi[i]-lo[i])*scale[i] for i in range(3))
    if not (all(3.99999<=v<=200.0001 for v in dims[:2]) and 3.49999<=dims[2]<=60.0001):
        raise ValueError('示例范围：长宽各 4–200 m，高 3.5–60 m')
    return src,scale,Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z)),dims


def change_style(settings):
    rng=random.SystemRandom()
    settings.roof=rng.choice([x for x in ('SOLAR','VENT','BARE') if x!=settings.roof])
    settings.wall=rng.choice(('RIB','PLAIN'))
    settings.door=rng.choice(('LEFT','RIGHT','CENTER','PAIR'))
    settings.windows=rng.choice(('HIGH','SPLIT','STRIP'))
    settings.frame=rng.choice((True,False))
    settings.posts=rng.choice((True,False))
    settings.pitch=rng.choice((4.5,5,5.5,6,6.5,7))


def swap_mesh(obj,mesh,src):
    # Preserve the source ID so restoring the box survives a save and reload.
    previous=obj.data
    settings=obj.factory_shell
    if mesh!=src:
        settings.source=src
    obj.data=mesh
    if mesh==src:
        settings.source=None
    if previous!=src and previous.users==0 and previous.get('fs_generated'):
        bpy.data.meshes.remove(previous)


class FS_OT_build(bpy.types.Operator):
    bl_idname="factory_shell.build"
    bl_label="生成 / 更新厂房"
    bl_description="按当前 Cube 的尺寸和选项生成，更新将重新创建白模"
    bl_options={'REGISTER','UNDO'}
    shuffle: BoolProperty(name="随机换款",default=False,options={'SKIP_SAVE','HIDDEN'})

    def execute(self,context):
        obj=context.active_object
        try:
            if len(context.selected_objects)!=1 or obj not in context.selected_objects:
                raise ValueError('一次只选择一个 Cube')
            src,scale,base,dims=bounds(obj,context.scene)
        except ValueError as exc:
            self.report({'WARNING'},str(exc))
            return {'CANCELLED'}
        settings=obj.factory_shell
        if self.shuffle:
            change_style(settings)
        g=generate(*dims,settings)
        coords=[(x/scale.x+base.x,y/scale.y+base.y,z/scale.z+base.z) for x,y,z in g.verts]
        mesh=bpy.data.meshes.new("Factory_"+obj.name)
        try:
            mesh.from_pydata(coords,[],g.faces)
            mesh.update()
            mesh['fs_generated']=True
        except Exception:
            bpy.data.meshes.remove(mesh)
            raise
        swap_mesh(obj,mesh,src)
        return {'FINISHED'}


class FS_OT_restore(bpy.types.Operator):
    bl_idname="factory_shell.restore"
    bl_label="还原 Cube"
    bl_description="还原初始长方体，保留物体变换和厂房选项"
    bl_options={'REGISTER','UNDO'}

    def execute(self,context):
        obj=context.active_object
        if not obj or obj.mode!='OBJECT' or not obj.factory_shell.source or len(context.selected_objects)!=1:
            return {'CANCELLED'}
        swap_mesh(obj,obj.factory_shell.source,obj.factory_shell.source)
        return {'FINISHED'}


class FS_PT_panel(bpy.types.Panel):
    bl_label="厂房生成器"
    bl_idname="FS_PT_factory_shell"
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category="厂房"

    def draw(self,context):
        ui=self.layout
        obj=context.active_object
        if not obj or obj.type!='MESH' or obj.mode!='OBJECT' or len(context.selected_objects)!=1 or not obj.select_get():
            ui.label(text="物体模式下选择一个 Cube",icon='INFO')
            return
        settings=obj.factory_shell
        try:
            dims=bounds(obj,context.scene)[-1]
            ui.label(text="%.2f × %.2f × %.2f m" % dims,icon='CUBE')
        except ValueError as exc:
            ui.label(text=str(exc),icon='INFO')
            ui.label(text="按 N → 项目 → 尺寸 调整")
            if settings.source:
                ui.operator("factory_shell.restore",icon='LOOP_BACK')
            return
        col=ui.column(align=True)
        col.use_property_split=True
        col.use_property_decorate=False
        for field in ('wall','roof','windows','door','front','pitch'):
            col.prop(settings,field)
        row=ui.row()
        row.prop(settings,'frame')
        row.prop(settings,'posts')
        ui.separator()
        row=ui.row()
        row.scale_y=1.45
        row.operator('factory_shell.build',text="更新厂房" if settings.source else "生成厂房",icon='MESH_CUBE').shuffle=False
        ui.operator('factory_shell.build',text="随机换一款",icon='FILE_REFRESH').shuffle=True
        if settings.source:
            ui.operator('factory_shell.restore',icon='LOOP_BACK')
            ui.label(text="更新会覆盖白模的手工编辑",icon='INFO')


classes=(FS_Settings,FS_OT_build,FS_OT_restore,FS_PT_panel)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Object.factory_shell=PointerProperty(type=FS_Settings)


def unregister():
    del bpy.types.Object.factory_shell
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)


if __name__=='__main__':
    register()
