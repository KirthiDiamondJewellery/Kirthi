import bpy, json, sys, math, numpy as np, bmesh
from mathutils import Vector
D = '/tmp/claude-0/s/555815758528/scratchpad/bl/'
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
W, H, SPP = int(argv[0]), int(argv[1]), int(argv[2]); SHOTS = argv[3].split(',') if len(argv) > 3 else None
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; meta = json.load(open(D + 'meta.json'))
def P(x, y, z): return (x / 100, -y / 100, z / 100)          # plan cm (x, y, height) -> Blender metres
def mat_base(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']; return m, nt, b
def make_mat(i, m):
    if m['map'] and m['transparent']: return None
    if m['map']:
        mt, nt, b = mat_base('tex%d' % i); t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(D + m['map']); nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
        big = m['n'] > 300; b.inputs['Roughness'].default_value = 0.28 if big else min(m['rough'], 0.6)
        if big:
            bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.08; nt.links.new(t.outputs['Color'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], b.inputs['Normal']); b.inputs['Coat Weight'].default_value = 0.25; b.inputs['Coat Roughness'].default_value = 0.15
        return mt
    if m['transparent']:
        mt = bpy.data.materials.new('glass%d' % i); mt.use_nodes = True; nt = mt.node_tree; nt.nodes.clear(); o = nt.nodes.new('ShaderNodeOutputMaterial'); mx = nt.nodes.new('ShaderNodeMixShader'); tr = nt.nodes.new('ShaderNodeBsdfTransparent'); gl = nt.nodes.new('ShaderNodeBsdfGlossy'); gl.inputs['Roughness'].default_value = 0.02
        fr = nt.nodes.new('ShaderNodeFresnel'); fr.inputs['IOR'].default_value = 1.5; tr.inputs['Color'].default_value = (0.97, 0.99, 0.98, 1); mx.inputs[0].default_value = 0.05; nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(gl.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], o.inputs['Surface']); return mt
    kind = 'glow' if m['type'] == 'MeshBasicMaterial' else ('metal' if m['metal'] > 0.5 else 'solid'); mt, nt, b = mat_base(kind); a = nt.nodes.new('ShaderNodeAttribute'); a.attribute_name = 'Col'
    if kind == 'glow':
        nt.nodes.remove(b); e = nt.nodes.new('ShaderNodeEmission'); e.inputs['Strength'].default_value = 5; nt.links.new(a.outputs['Color'], e.inputs['Color']); nt.links.new(e.outputs[0], nt.nodes['Material Output'].inputs['Surface'])
    else:
        nt.links.new(a.outputs['Color'], b.inputs['Base Color'])
        if kind == 'metal': b.inputs['Metallic'].default_value = 1; b.inputs['Roughness'].default_value = 0.2
        else:
            b.inputs['Roughness'].default_value = 0.62; n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 60; n.inputs['Detail'].default_value = 6; bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.035; nt.links.new(n.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
            b.inputs['Sheen Weight'].default_value = 0.25; b.inputs['Sheen Roughness'].default_value = 0.4
    return mt
for i, m in enumerate(meta['meshes']):
    mt = make_mat(i, m)
    if mt is None: continue
    pos = np.fromfile(D + m['pos'], dtype=np.float32).reshape(-1, 3); n = len(pos); co = np.stack([pos[:, 0] / 100, -pos[:, 2] / 100, pos[:, 1] / 100], 1).astype(np.float32)
    me = bpy.data.meshes.new('m%d' % i); me.vertices.add(n); me.vertices.foreach_set('co', co.ravel()); me.loops.add(n); me.loops.foreach_set('vertex_index', np.arange(n, dtype=np.int32)); me.polygons.add(n // 3); me.polygons.foreach_set('loop_start', np.arange(0, n, 3, dtype=np.int32)); me.polygons.foreach_set('loop_total', np.full(n // 3, 3, dtype=np.int32))
    if m['uv']: uv = np.fromfile(D + m['uv'], dtype=np.float32); l = me.uv_layers.new(name='UVMap'); l.data.foreach_set('uv', uv)
    if m['col']:
        c = np.fromfile(D + m['col'], dtype=np.float32).reshape(-1, m['colSize']); rgba = np.ones((n, 4), np.float32); rgba[:, :3] = c[:, :3]; ca = me.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER'); ca.data.foreach_set('color', rgba.ravel())
    me.update(); me.validate()
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0004); bm.to_mesh(me); bm.free()
    me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), dtype=bool)); me.set_sharp_from_angle(angle=math.radians(38)); me.materials.append(mt)
    ob = bpy.data.objects.new('m%d' % i, me); sc.collection.objects.link(ob)
    if mt.name.startswith('glass'): ob.visible_shadow = False
# ceiling over the whole floor, white, with a recessed warm cove glow handled by the model's own emitters
def plane(name, x0, y0, x1, y1, z, col, flip=False, emit=0):
    me = bpy.data.meshes.new(name); v = [P(x0, y0, z), P(x1, y0, z), P(x1, y1, z), P(x0, y1, z)]; me.from_pydata(v, [], [(0, 1, 2, 3)] if flip else [(3, 2, 1, 0)]); mt, nt, b = mat_base(name); b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = 0.9
    if emit: b.inputs['Emission Color'].default_value = (1, 0.86, 0.68, 1); b.inputs['Emission Strength'].default_value = emit
    me.materials.append(mt); ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob); return ob
plane('ceiling', -100, 0, 2000, 1900, 512, (0.86, 0.83, 0.78))
def vwall(name, x0, y0, x1, y1, z0, z1, col=(0.87, 0.82, 0.74)):
    me = bpy.data.meshes.new(name); me.from_pydata([P(x0, y0, z0), P(x1, y1, z0), P(x1, y1, z1), P(x0, y0, z1)], [], [(0, 1, 2, 3)]); mt, nt, b = mat_base(name); b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = 0.85; me.materials.append(mt); sc.collection.objects.link(bpy.data.objects.new(name, me))
vwall('upper_rear', 396, 777, 1595, 777, 255, 512); vwall('upper_north', 395, 778, 395, 1700, 255, 512)
# recessed downlights: a regular grid over the sales floor, warm white
def spot(x, y, z, watts, size=0.12, blend=0.5, ang=95, col=(1, 0.9, 0.8)):
    l = bpy.data.lights.new('dl', 'SPOT'); l.energy = watts; l.spot_size = math.radians(ang); l.spot_blend = blend; l.shadow_soft_size = size; l.color = col; o = bpy.data.objects.new('dl', l); o.location = P(x, y, z); sc.collection.objects.link(o)
for x in range(480, 1800, 165):
    for y in range(860, 1680, 165):
        if 1408 < y and 828 < x < 1068: continue
        spot(x, y, 505, 330)
for lx, ly, lz, pw, dist in meta['lamps']: l = bpy.data.lights.new('pl', 'POINT'); l.energy = 260 * pw; l.shadow_soft_size = 0.25; l.color = (1, 0.82, 0.62); o = bpy.data.objects.new('pl', l); o.location = P(lx, ly, lz); sc.collection.objects.link(o)
for x, y in [(215, 1440), (215, 1040), (1000, 600), (1335, 700), (200, 1720)]: spot(x, y, 240, 300, ang=140)
# daylight through the shop front
sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 3.2; sun.angle = math.radians(3); sun.color = (1, 0.93, 0.82); so = bpy.data.objects.new('sun', sun); so.rotation_euler = (math.radians(58), 0, math.radians(18)); sc.collection.objects.link(so)
w = bpy.data.worlds.new('w'); w.use_nodes = True; bg = w.node_tree.nodes['Background']; bg.inputs[0].default_value = (0.95, 0.97, 1, 1); bg.inputs[1].default_value = 1.2; sc.world = w
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'; cy.samples = SPP; cy.use_denoising = True; cy.max_bounces = 7; cy.diffuse_bounces = 4; cy.glossy_bounces = 4; cy.transmission_bounces = 6; cy.transparent_max_bounces = 12; cy.sample_clamp_indirect = 6; cy.caustics_reflective = False; cy.caustics_refractive = False; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.03
sc.render.resolution_x = W; sc.render.resolution_y = H; sc.render.threads_mode = 'AUTO'; sc.view_settings.view_transform = 'AgX'; sc.view_settings.exposure = float(argv[4]) if len(argv) > 4 else 0
try: sc.view_settings.look = 'AgX - Medium High Contrast'
except Exception as e: print('look', e)
SH = {'entrance': ([1040, 1398, 172], [930, 1000, 140], 20), 'salon': ([1600, 1540, 165], [1050, 1000, 105], 20), 'bar': ([1200, 1380, 150], [900, 1080, 95], 24), 'tables': ([1130, 1560, 155], [1500, 1250, 90], 22), 'niches': ([1420, 1330, 150], [1790, 1180, 135], 24),
      'detail': ([1150, 1010, 125], [1290, 962, 96], 50), 'welcome': ([930, 1420, 150], [600, 1250, 100], 22), 'bust': ([948, 1010, 150], [948, 1150, 138], 60)}
for name, (c, t, lens) in SH.items():
    if SHOTS and name not in SHOTS: continue
    cam = bpy.data.cameras.new(name); cam.lens = lens; cam.sensor_width = 36; cam.clip_start = 0.05; co = bpy.data.objects.new(name, cam); co.location = P(*c); d = Vector(P(*t)) - Vector(P(*c)); co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(co)
    if lens >= 50: cam.dof.use_dof = True; cam.dof.focus_distance = d.length; cam.dof.aperture_fstop = 2.8
    sc.camera = co; sc.render.filepath = '/tmp/claude-0/s/555815758528/scratchpad/bl/r_%s.png' % name; bpy.ops.render.render(write_still=True); print('RENDERED', name, flush=True)
bpy.ops.wm.save_as_mainfile(filepath=D + 'showroom.blend')
