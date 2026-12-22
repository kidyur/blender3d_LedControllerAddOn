bl_info = {
    'name': 'LED Simulator', 'author': 'LED Simulator',
    'version': (0, 5, 0), 'blender': (4, 2, 0),
    'location': 'View3D > Sidebar > LED', 'category': 'Object',
}

import bpy
from array import array
import math
from bpy.app.handlers import persistent
from mathutils import Matrix
from mathutils import Vector
from bpy.props import (BoolProperty, EnumProperty, FloatProperty,
                       PointerProperty, StringProperty)

TAG = 'led_simulator_generated'
INDEX = 'led_simulator_index'
MAX_LEDS = 10000
COLOR_ATTRIBUTE = "led_color"
BATCH = "led_simulator_batch"
SPHERE_SEGMENTS = 12
SPHERE_RINGS = 8
LED_RADIUS = 0.005
WIRE_RADIUS = 0.001
DEFAULT_DENSITY = 10
RGB_MAX = 255
from .animation import (AnimationCache, fill_colors, rainbow, chase,
                        blink, CHANNELS)

_custom_cache = AnimationCache()
_strips = {}
_sources = {}



class LedStrip:
    def __init__(self, mesh):
        self.mesh = mesh
        self.colors = array('f', [0, 0, 0, 1]) * len(mesh.vertices)

    @property
    def length(self):
        return len(self.mesh.vertices)

    def flush(self):
        self.mesh.color_attributes[COLOR_ATTRIBUTE].data.foreach_set(
            'color', self.colors)
        self.mesh.update()


def sample_path(points, spacing):
    lengths = [0.0]
    for a, b in zip(points, points[1:]):
        lengths.append(lengths[-1] + (b - a).length)
    total = lengths[-1]
    if total <= 0:
        raise ValueError('Curve has zero length')
    count = math.floor(total / spacing) + 1
    if count > MAX_LEDS:
        raise ValueError(f'Limit: {MAX_LEDS} LEDs')
    result = []
    j = 0
    for i in range(count):
        d = i * spacing
        while j < len(points) - 2 and lengths[j + 1] <= d:
            j += 1
        segment = lengths[j + 1] - lengths[j]
        t = (d - lengths[j]) / segment if segment else 0
        result.append(points[j].lerp(points[j + 1], t))
    return result


def curve_points(source):
    if len(source.data.splines) != 1:
        raise ValueError('Use one open spline per curve')
    spline = source.data.splines[0]
    if spline.use_cyclic_u:
        raise ValueError('Use an open spline (not cyclic)')
    if spline.type == 'POLY':
        local = [Vector(p.co[:3]) for p in spline.points]
    elif spline.type == 'BEZIER':
        from mathutils.geometry import interpolate_bezier
        local = []
        resolution = max(2, source.data.resolution_u + 1)
        for a, b in zip(spline.bezier_points,
                        list(spline.bezier_points)[1:]):
            segment = interpolate_bezier(
                a.co, a.handle_right, b.handle_left, b.co, resolution)
            local.extend(segment if not local else segment[1:])
    else:
        raise ValueError('Use Bezier or Poly curves')
    if len(local) < 2:
        raise ValueError('Curve needs at least two points')
    return [source.matrix_world @ p for p in local]


def generated(source):
    return [o for o in source.children if o.get(TAG)]


def remove_generated(source):
    _sources.pop(source.as_pointer(), None)
    for obj in generated(source):
        data = obj.data
        if data:
            _strips.pop(data.as_pointer(), None)
        groups = [m.node_group for m in obj.modifiers
                  if m.type == 'NODES' and m.node_group]
        mats = list(data.materials) if data else []
        bpy.data.objects.remove(obj, do_unlink=True)
        for group in groups:
            if not group.users and group.get(TAG):
                bpy.data.node_groups.remove(group)
        if data and not data.users:
            bpy.data.meshes.remove(data)
        for mat in mats:
            if mat and not mat.users:
                bpy.data.materials.remove(mat)


def algorithm_for(settings):
    if settings.algorithm != 'CUSTOM':
        return {'RAINBOW': rainbow, 'CHASE': chase,
                'BLINK': blink}[settings.algorithm]
    path = bpy.path.abspath(settings.script)
    return _custom_cache.get(path)


def update_source(scene, source):
    settings = source.ledsim_strip
    fps = scene.render.fps / scene.render.fps_base
    ms = int((scene.frame_current_final - scene.frame_start) / fps * 1000)
    for obj in generated(source):
        if not obj.get(BATCH):
            continue
        key = obj.data.as_pointer()
        strip = _strips.get(key)
        if (strip is None or strip.mesh != obj.data
                or len(strip.colors) != CHANNELS * len(obj.data.vertices)):
            strip = LedStrip(obj.data)
            _strips[key] = strip
        try:
            fn = algorithm_for(settings)
            fill_colors(strip.colors, strip.length, ms, fn)
            strip.flush()
        except Exception:
            import traceback
            traceback.print_exc()


def rebuild_registry():
    _sources.clear()
    _strips.clear()
    for obj in bpy.data.objects:
        if obj.get(BATCH) and obj.parent and obj.parent.type == 'CURVE':
            _sources[obj.parent.as_pointer()] = obj.parent


@persistent
def update_frame(scene, depsgraph=None):
    for key, source in tuple(_sources.items()):
        try:
            if scene.objects.get(source.name) == source:
                if generated(source):
                    update_source(scene, source)
                else:
                    _sources.pop(key, None)
        except ReferenceError:
            _sources.pop(key, None)
            _strips.clear()


@persistent
def on_load(dummy):
    _custom_cache.clear()
    rebuild_registry()


def settings_changed(self, context):
    if context and context.scene:
        update_source(context.scene, self.id_data)


def script_changed(self, context):
    settings_changed(self, context)


def emission_changed(self, context):
    for obj in generated(self.id_data):
        for mat in obj.data.materials:
            shader = mat.node_tree.nodes.get('Principled BSDF')
            shader.inputs['Emission Strength'].default_value = self.emission


def material(name, strength=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    shader = nodes.get('Principled BSDF')
    if strength is None:
        shader.inputs['Base Color'].default_value = (.025, .04, .025, 1)
    else:
        info = nodes.new('ShaderNodeAttribute')
        info.attribute_name = COLOR_ATTRIBUTE
        info.attribute_type = 'INSTANCER'
        mat.node_tree.links.new(info.outputs['Color'],
                                shader.inputs['Emission Color'])
        shader.inputs['Emission Strength'].default_value = strength
        shader.inputs['Base Color'].default_value = (0, 0, 0, 1)
    return mat


def build_nodes(obj, mat, radius):
    group = bpy.data.node_groups.new('LED Instances', 'GeometryNodeTree')
    group[TAG] = True
    group.interface.new_socket(name='Geometry', in_out='INPUT',
                               socket_type='NodeSocketGeometry')
    group.interface.new_socket(name='Geometry', in_out='OUTPUT',
                               socket_type='NodeSocketGeometry')
    nodes = group.nodes
    links = group.links
    inp = nodes.new('NodeGroupInput')
    out = nodes.new('NodeGroupOutput')
    sphere = nodes.new('GeometryNodeMeshUVSphere')
    sphere.inputs['Segments'].default_value = SPHERE_SEGMENTS
    sphere.inputs['Rings'].default_value = SPHERE_RINGS
    sphere.inputs['Radius'].default_value = radius
    set_mat = nodes.new('GeometryNodeSetMaterial')
    set_mat.inputs['Material'].default_value = mat
    instance = nodes.new('GeometryNodeInstanceOnPoints')
    links.new(sphere.outputs['Mesh'], set_mat.inputs['Geometry'])
    links.new(set_mat.outputs['Geometry'], instance.inputs['Instance'])
    links.new(inp.outputs['Geometry'], instance.inputs['Points'])
    links.new(instance.outputs['Instances'], out.inputs['Geometry'])
    for node, x, y in ((inp, 0, 200), (sphere, 0, -100),
                       (set_mat, 220, -100), (instance, 440, 200),
                       (out, 660, 200)):
        node.location = (x, y)
    modifier = obj.modifiers.new('LED Geometry', 'NODES')
    modifier.node_group = group


class LEDSelection(bpy.types.PropertyGroup):
    curve: PointerProperty(type=bpy.types.Object,
                           poll=lambda self, obj: obj.type == 'CURVE'
                           and not obj.get(TAG))


class LEDSettings(bpy.types.PropertyGroup):
    original_data: PointerProperty(type=bpy.types.Curve)
    wire_material: PointerProperty(type=bpy.types.Material)

    density: FloatProperty(name='LEDs / m', default=DEFAULT_DENSITY,
                           min=1, max=500)
    emission: FloatProperty(name='Emission', default=5, min=0, max=100,
                            update=emission_changed)
    reverse: BoolProperty(name='Reverse direction')
    algorithm: EnumProperty(name='Algorithm', items=[
        ('RAINBOW', 'Rainbow', ''), ('CHASE', 'Chase', ''),
        ('BLINK', 'Blink', ''), ('CUSTOM', 'Custom Python', '')],
        update=settings_changed)
    script: StringProperty(name='Python file', subtype='FILE_PATH',
                           update=script_changed)


class LEDGenerate(bpy.types.Operator):
    bl_idname = 'ledsim.generate'
    bl_label = 'Generate LED Strip'

    def execute(self, context):
        source = context.scene.ledsim.curve
        if not source or context.mode != 'OBJECT':
            self.report({'ERROR'}, 'Select a curve in Object Mode')
            return {'CANCELLED'}
        s = source.ledsim_strip
        scale = context.scene.unit_settings.scale_length
        try:
            points = curve_points(source)
            if s.reverse:
                points.reverse()
            positions = sample_path(points, 1 / (s.density * scale))
        except ValueError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        remove_generated(source)
        if 'ledsim_original_bevel' not in source:
            if source.data.users > 1:
                s.original_data = source.data
                source.data = source.data.copy()
            source['ledsim_original_bevel'] = source.data.bevel_depth
        source.data.bevel_depth = WIRE_RADIUS / scale
        if not source.data.materials:
            s.wire_material = material('LED Wire Material')
            source.data.materials.append(s.wire_material)
        mesh = bpy.data.meshes.new('LED Points')
        mesh.from_pydata(positions, [], [])
        mesh.color_attributes.new(name=COLOR_ATTRIBUTE,
                                  type='FLOAT_COLOR', domain='POINT')
        mat = material('LED Emission', s.emission)
        mesh.materials.append(mat)
        obj = bpy.data.objects.new('LED Strip Instances', mesh)
        context.collection.objects.link(obj)
        obj.parent = source
        obj.matrix_parent_inverse = source.matrix_world.inverted_safe()
        obj.matrix_basis = Matrix.Identity(4)
        obj[TAG] = True
        obj[BATCH] = True
        build_nodes(obj, mat, LED_RADIUS / scale)
        context.scene.render.use_lock_interface = True
        _sources[source.as_pointer()] = source
        update_source(context.scene, source)
        self.report({'INFO'}, f'Generated {len(positions)} LEDs')
        return {'FINISHED'}


class LEDRemove(bpy.types.Operator):
    bl_idname = 'ledsim.remove'
    bl_label = 'Remove Generated Strip'

    def execute(self, context):
        source = context.scene.ledsim.curve
        if not source:
            return {'CANCELLED'}
        remove_generated(source)
        s = source.ledsim_strip
        wire = s.wire_material
        if 'ledsim_original_bevel' in source:
            if s.original_data:
                copy = source.data
                source.data = s.original_data
                s.original_data = None
                if not copy.users:
                    bpy.data.curves.remove(copy)
            else:
                source.data.bevel_depth = source['ledsim_original_bevel']
                if wire:
                    for i in reversed(range(len(source.data.materials))):
                        if source.data.materials[i] == wire:
                            source.data.materials.pop(index=i)
            del source['ledsim_original_bevel']
        s.wire_material = None
        if wire and not wire.users:
            bpy.data.materials.remove(wire)
        return {'FINISHED'}


class LEDPanel(bpy.types.Panel):
    bl_label = 'LED Simulator'
    bl_idname = 'VIEW3D_PT_ledsim'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'LED'

    def draw(self, context):
        selection = context.scene.ledsim
        layout = self.layout
        layout.prop(selection, 'curve')
        if not selection.curve:
            return
        s = selection.curve.ledsim_strip
        for name in ('density', 'emission', 'reverse'):
            layout.prop(s, name)
        layout.operator('ledsim.generate')
        layout.prop(s, 'algorithm')
        if s.algorithm == 'CUSTOM':
            layout.prop(s, 'script')
            error = _custom_cache.errors.get(bpy.path.abspath(s.script))
            if error:
                layout.label(text=error[:100], icon='ERROR')
        layout.label(text='Playback: Blender Timeline')
        layout.operator('ledsim.remove')


CLASSES = (LEDSelection, LEDSettings, LEDGenerate, LEDRemove, LEDPanel)


def initialize_registry():
    rebuild_registry()
    return None


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.ledsim = PointerProperty(type=LEDSelection)
    bpy.types.Object.ledsim_strip = PointerProperty(type=LEDSettings)
    bpy.app.handlers.frame_change_pre.append(update_frame)
    bpy.app.handlers.load_post.append(on_load)
    bpy.app.handlers.undo_post.append(on_load)
    bpy.app.handlers.redo_post.append(on_load)
    bpy.app.timers.register(initialize_registry)


def unregister():
    if bpy.app.timers.is_registered(initialize_registry):
        bpy.app.timers.unregister(initialize_registry)
    bpy.app.handlers.frame_change_pre.remove(update_frame)
    bpy.app.handlers.load_post.remove(on_load)
    bpy.app.handlers.undo_post.remove(on_load)
    bpy.app.handlers.redo_post.remove(on_load)
    _sources.clear()
    _strips.clear()
    _custom_cache.clear()
    del bpy.types.Object.ledsim_strip
    del bpy.types.Scene.ledsim
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
