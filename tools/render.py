"""Blender 5, run headless. Read the real GLTF buffers from the scenery project.
No stock buildings, artistic repainting or baked window lights in this preview.
"""

import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1 :]
resolution = int(args[0])
quality = int(args[1])
out = Path(args[2]).resolve()
out.mkdir(parents=True, exist_ok=True)


def shader(shader_name, source, albedo, emit=None, orm=None, factor=None):
    mat = bpy.data.materials.new(shader_name)
    mat.use_nodes = True
    tree = mat.node_tree
    node = tree.nodes.get("Principled BSDF")

    def tex(file, kind="sRGB"):
        t = tree.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str((source / file).resolve()), check_existing=True)
        t.image.colorspace_settings.name = kind
        t.extension = "EXTEND"
        return t.outputs["Color"]

    tree.links.new(tex(albedo), node.inputs["Base Color"])
    node.inputs["Roughness"].default_value = 0.8
    if emit:
        mix = tree.nodes.new("ShaderNodeMixRGB")
        mix.name = "Building tint"
        mix.blend_type = "MULTIPLY"
        mix.inputs[0].default_value = 1.0
        tree.links.new(tex(emit), mix.inputs[1])
        mix.inputs[2].default_value = (*factor, 1.0)
        tree.links.new(mix.outputs[0], node.inputs["Emission Color"])
        separate = tree.nodes.new("ShaderNodeSeparateColor")
        tree.links.new(tex(orm, "Non-Color"), separate.inputs[0])
        tree.links.new(separate.outputs[1], node.inputs["Roughness"])
        tree.links.new(separate.outputs[2], node.inputs["Metallic"])
    return mat, node


def load_mesh(path, name, lod, materials):
    folder = path / name
    d = json.loads((folder / f"{name}_LOD{lod:02}.gltf").read_text())
    b = (folder / d["buffers"][0]["uri"]).read_bytes()
    factor = tuple(d["materials"][0]["emissiveFactor"])
    if factor not in materials:
        imgs = [i["uri"] for i in d["images"]]
        materials[factor] = shader("Shanghai", folder, *imgs, factor=factor)
    verts = np.frombuffer(b, dtype="<f4", count=d["accessors"][0]["count"] * 8).reshape(-1, 8)
    tris = np.frombuffer(
        b, dtype="<u2", count=d["accessors"][3]["count"], offset=d["bufferViews"][1]["byteOffset"]
    ).reshape(-1, 3)
    mesh = bpy.data.meshes.new(name + "_" + str(lod))
    xyz = verts[:, [0, 2, 1]] * [1, -1, 1]
    mesh.from_pydata(xyz.tolist(), [], tris.tolist())
    mesh.update()
    uv = mesh.uv_layers.new(name="Facades")
    coords = verts[tris.ravel(), 6:8].copy()
    coords[:, 1] = 1 - coords[:, 1]
    uv.data.foreach_set("uv", coords.ravel())
    mesh.materials.append(materials[factor][0])
    return mesh


def addobj(name, data, location):
    ob = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = location
    return ob


def trees(src):
    if not (src / "canopy.npy").exists():
        return
    positions = np.load(src / "canopy.npy")
    rng = np.random.default_rng(3034)
    mats = []
    for c in [
        (0.047, 0.106, 0.049, 1),
        (0.098, 0.161, 0.053, 1),
        (0.073, 0.113, 0.034, 1),
        (0.052, 0.087, 0.045, 1),
        (0.085, 0.129, 0.053, 1),
    ]:
        mat = bpy.data.materials.new("Preview canopy")
        mat.use_nodes = True
        bs = mat.node_tree.nodes.get("Principled BSDF")
        bs.inputs["Roughness"].default_value = 0.95
        bs.inputs["Specular IOR Level"].default_value = 0.14
        noise = mat.node_tree.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 0.48
        noise.inputs["Detail"].default_value = 5.0
        links = mat.node_tree.links
        links.new(
            mat.node_tree.nodes.new("ShaderNodeNewGeometry").outputs["Position"], noise.inputs["Vector"]
        )
        color = mat.node_tree.nodes.new("ShaderNodeValToRGB")
        color.color_ramp.elements[0].position = 0.31
        color.color_ramp.elements[1].position = 0.71
        color.color_ramp.elements[0].color = (*[v * 0.35 for v in c[:3]], 1)
        color.color_ramp.elements[1].color = (*[v * 1.65 for v in c[:3]], 1)
        links.new(noise.outputs["Fac"], color.inputs[0])
        links.new(color.outputs["Color"], bs.inputs["Base Color"])
        mats.append(mat)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2)
    sphere = bpy.context.object
    xyz = np.array([tuple(v.co) for v in sphere.data.vertices])
    faces = np.array([tuple(p.vertices) for p in sphere.data.polygons])
    bpy.data.objects.remove(sphere, do_unlink=True)
    for i, mat in enumerate(mats):
        batch = positions[i :: len(mats)]
        if not len(batch):
            continue
        dims = rng.uniform(2.4, 4.4, len(batch))
        trees = (
            xyz[None, :, :]
            * rng.uniform(0.69, 1.31, (len(batch), len(xyz), 1))
            * dims[:, None, None]
            * [1, 0.96, 1.18]
        )
        trees += np.column_stack([batch, dims * 1.19 + rng.uniform(0, 1.75, len(batch))])[:, None, :]
        ix = faces[None, :, :] + (np.arange(len(batch))[:, None, None] * len(xyz))
        mesh = bpy.data.meshes.new("Vegetation context")
        mesh.from_pydata(trees.reshape(-1, 3).tolist(), [], ix.reshape(-1, 3).tolist())
        mesh.update()
        mesh.materials.append(mat)
        for poly in mesh.polygons:
            poly.use_smooth = True
        addobj("Vegetation context", mesh, (0, 0, 0))


def render(shot, lighting):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = quality
    sc.cycles.max_bounces = 2
    sc.cycles.diffuse_bounces = 1
    sc.cycles.glossy_bounces = 1
    sc.cycles.use_denoising = True
    sc.render.resolution_x = resolution
    sc.render.resolution_y = round(resolution * 9 / 16)
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    src = Path("cache/views") / shot
    desc = json.loads((src / "view.json").read_text())
    cam = addobj("Camera", bpy.data.cameras.new("Flight"), desc["camera"])
    cam.data.lens = desc["lens"]
    cam.data.clip_end = 16000
    cam.rotation_euler = (Vector(desc["target"]) - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    sun = addobj("Sun", bpy.data.lights.new("Sun", "SUN"), (0, 0, 800))
    sun.rotation_euler = (math.radians(54), 0, math.radians(32))
    sun.data.angle = math.radians(4)
    sun.data.color = (1, 0.87, 0.705)
    world = bpy.data.worlds.new("Dome")
    sc.world = world
    world.use_nodes = True
    sky = world.node_tree.nodes.get("Background")
    lib = Path(desc["lib"])
    cache = {}
    materials = {}
    for name, lod, x, y, angle, scale in desc["buildings"]:
        if (name, lod) not in cache:
            cache[(name, lod)] = load_mesh(lib, name, lod, materials)
        ob = addobj(name, cache[(name, lod)], (x, y, 0))
        ob.scale = (scale, scale, scale)
        ob.rotation_euler[2] = angle
    bpy.ops.mesh.primitive_plane_add(size=desc["width"])
    floor, fnode = shader("OSM reference ground", src, "ground.png")
    bpy.context.object.data.materials.append(floor)
    # Ground tint variation is part of the Blender reference view only.
    nodes = floor.node_tree.nodes
    links = floor.node_tree.links
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = desc["width"] * 0.051
    noise.inputs["Detail"].default_value = 7.0
    slot = fnode.inputs["Base Color"]
    current = slot.links[0].from_socket
    mix = nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 0.80
    links.new(current, mix.inputs[1])
    links.new(noise.outputs["Fac"], mix.inputs[2])
    links.new(mix.outputs[0], slot)
    trees(src)
    for light in lighting.split("+"):
        if light not in ("night", "uniform", "day"):
            raise ValueError("Expected a day, night or uniform lighting pass")
        night = light != "day"
        sky.inputs["Color"].default_value = (0.21, 0.32, 0.56, 1) if night else (0.66, 0.79, 1, 1)
        sky.inputs["Strength"].default_value = 0.186 if night else 0.76
        sun.data.energy = 0.063 if night else 5.0
        sc.view_settings.exposure = 0.05 if night else -0.35
        for factor, (material, node) in materials.items():
            color = (desc["mean_emission"],) * 3 if light == "uniform" else factor
            material.node_tree.nodes["Building tint"].inputs[2].default_value = (*color, 1)
            node.inputs["Emission Strength"].default_value = 2.65 if night else 0.0
        sc.render.filepath = str(out / f"{shot}-{light}.png")
        bpy.ops.render.render(write_still=True)


for arg in args[3:]:
    render(*arg.split(":"))
