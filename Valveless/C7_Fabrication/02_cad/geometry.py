"""Exact analytic nominal B-rep construction. All geometric lengths are mm."""
from __future__ import annotations

import math

import cadquery as cq
import numpy as np

from parameters import analytic_main_gas_volumes, drawing_features, part_specs


def solid_volume(shape: cq.Shape) -> float:
    """Adaptive exact-surface integration for trimmed intersection boundaries.

    CQ's default overload uses non-adaptive integration. R0 retained evidence
    shows a 0.616988 mm³ error on the complete service-connected gas domain.
    This is an integration epsilon, not a relaxed dimensional/volume gate.
    """
    return shape.Volume(1e-12)


def tube_solid(radii: list[float], length: float, axis: list[float]) -> cq.Shape:
    if abs(radii[0] - radii[1]) < 1e-12:
        return cq.Solid.makeCylinder(radii[0], length, cq.Vector(), cq.Vector(*axis))
    return cq.Solid.makeCone(radii[0], radii[1], length, cq.Vector(), cq.Vector(*axis))


def half_torus(major: float, minor: float) -> cq.Shape:
    torus = cq.Solid.makeTorus(major, minor)
    extent = major + minor + 1  # computational clipping margin, not a physical dimension
    half_space = cq.Solid.makeBox(extent, 2 * extent, 2 * extent,
                                 cq.Vector(-extent, -extent, -extent))
    return torus.intersect(half_space).clean()


def raw_part(spec: dict) -> cq.Shape:
    if spec['kind'] == 'torus_return':
        return half_torus(spec['centerline_radius_mm'], spec['outer_radii_mm'][0]).cut(
            half_torus(spec['centerline_radius_mm'], spec['inner_radii_mm'][0])).clean()
    outer = tube_solid(spec['outer_radii_mm'], spec['length_mm'], spec['axis'])
    if spec.get('solid_cap'):
        return outer
    inner = tube_solid(spec['inner_radii_mm'], spec['length_mm'], spec['axis'])
    return outer.cut(inner).clean()


def bore_part(spec: dict) -> cq.Shape:
    if spec['kind'] == 'torus_return':
        return half_torus(spec['centerline_radius_mm'], spec['inner_radii_mm'][0])
    return tube_solid(spec['inner_radii_mm'], spec['length_mm'], spec['axis'])


def circular_patch_height_integral(cylinder_radius: float, patch_radius: float) -> float:
    """Integral sqrt(R²-y²) over a circular vertical hole footprint.

    y=r*sin(theta) makes the Gauss-Legendre integrand smooth at both circular
    footprint endpoints. This independent quadrature verifies Boolean volume.
    """
    nodes, weights = np.polynomial.legendre.leggauss(64)
    theta = nodes * math.pi / 2
    heights = np.sqrt(cylinder_radius**2 - (patch_radius * np.sin(theta))**2)
    return float(np.sum(weights * 2 * patch_radius**2 * np.cos(theta)**2 * heights) * math.pi / 2)


def service_analytic_corrections(master: dict) -> dict:
    s = master['service_interface']
    if not s['enabled']:
        return {'chamber_hole_removed_mm3': 0, 'fluid_delta_mm3': 0}
    g = master['gaspath']['chamber']
    inner = g['inner_diameter_mm'] / 2
    outer = inner + master['fabrication']['wall_nominal_mm']
    radius = s['outer_diameter_mm'] / 2
    lumen = s['inner_diameter_mm'] / 2
    inner_integral = circular_patch_height_integral(inner, radius)
    outer_integral = circular_patch_height_integral(outer, radius)
    displaced_main_gas = inner_integral - math.pi * radius**2 * (s['tip_z_mm'] - g['z_mm'])
    lumen_volume = math.pi * lumen**2 * (s['end_z_mm'] - s['tip_z_mm'])
    return {
        'chamber_hole_removed_mm3': outer_integral - inner_integral,
        'stub_outer_intrusion_displaces_main_gas_mm3': displaced_main_gas,
        'complete_stub_lumen_volume_mm3': lumen_volume,
        'fluid_delta_mm3': lumen_volume - displaced_main_gas,
        'quadrature': '64 point Gauss-Legendre after y=r*sin(theta); analytic primitive integrand',
    }


def bounds(shape: cq.Shape) -> dict:
    box = shape.BoundingBox()
    return {'min_mm': [box.xmin, box.ymin, box.zmin], 'max_mm': [box.xmax, box.ymax, box.zmax],
            'size_mm': [box.xlen, box.ylen, box.zlen]}


def shape_properties(shape: cq.Shape) -> dict:
    return {'valid_brep': shape.isValid(), 'solid_count': len(shape.Solids()),
            'shell_count': len(shape.Shells()), 'face_count': len(shape.Faces()),
            'volume_mm3': solid_volume(shape) if shape.Solids() else 0,
            'area_mm2': shape.Area(), 'bounds': bounds(shape)}


def build_geometry(master: dict) -> dict:
    specs = {s['part_id']: s for s in part_specs(master)}
    local = {pid: raw_part(spec) for pid, spec in specs.items()}
    raw_volumes = {pid: solid_volume(shape) for pid, shape in local.items()}
    s = master['service_interface']
    chamber_id = master['gaspath']['chamber']['part_id']
    if s['enabled']:
        chamber = specs[chamber_id]
        hole_origin = cq.Vector(s['axis_x_mm'] - chamber['origin_mm'][0],
                                s['axis_y_mm'] - chamber['origin_mm'][1],
                                s['tip_z_mm'] - chamber['origin_mm'][2])
        hole = cq.Solid.makeCylinder(s['nominal_chamber_hole_diameter_mm'] / 2,
                                     s['end_z_mm'] - s['tip_z_mm'], hole_origin,
                                     cq.Vector(0, 0, 1))
        local[chamber_id] = local[chamber_id].cut(hole).clean()
    world = {pid: shape.translate(cq.Vector(*specs[pid]['origin_mm'])) for pid, shape in local.items()}
    main_ids = [entry['part_id'] for entry in master['gaspath'].values()]
    bores = [bore_part(specs[pid]).translate(cq.Vector(*specs[pid]['origin_mm'])) for pid in main_ids]
    main_bore = bores[0].fuse(*bores[1:]).clean()
    fluid = main_bore
    if s['enabled']:
        lumen = cq.Solid.makeCylinder(s['inner_diameter_mm'] / 2,
                                      s['end_z_mm'] - s['tip_z_mm'],
                                      cq.Vector(s['axis_x_mm'], s['axis_y_mm'], s['tip_z_mm']),
                                      cq.Vector(0, 0, 1))
        fluid = fluid.fuse(lumen).cut(world[s['stub_part_id']]).clean()
    mouths = drawing_features(master)['mouths']
    mouth_faces = {}
    wall_faces = []
    for face in fluid.Faces():
        selected = False
        if face.geomType() == 'PLANE':
            center = face.Center()
            for mouth in mouths.values():
                position = mouth['center_mm']
                if all(abs(center.toTuple()[j] - position[j]) < 1e-6 for j in range(3)) and abs(face.Area() - mouth['area_mm2']) < 1e-5:
                    mouth_faces[mouth['id']] = face
                    selected = True
                    break
        if not selected:
            wall_faces.append(face)
    if len(mouth_faces) != 2:
        raise ValueError(f'Expected 2 mathematical mouth caps, found {list(mouth_faces)}')
    wall_shell = cq.Shell.makeShell(wall_faces)
    # Cutaway is presentation only. Preserve the cold service feature above cut.
    box = cq.Compound.makeCompound(list(world.values())).BoundingBox()
    margin = 1  # non-physical clipping margin
    cut_z = master['gaspath']['chamber']['z_mm']
    lower_half = cq.Solid.makeBox(box.xlen + 2 * margin, box.ylen + 2 * margin,
                                  cut_z - box.zmin + margin,
                                  cq.Vector(box.xmin - margin, box.ymin - margin, box.zmin - margin))
    cutaway = {pid: shape.intersect(lower_half).clean() if pid in main_ids else shape
               for pid, shape in world.items()}
    correction = service_analytic_corrections(master)
    return {'specs': specs, 'local': local, 'world': world, 'raw_volumes_mm3': raw_volumes,
            'main_bore': main_bore, 'fluid': fluid, 'wall_shell': wall_shell,
            'mouth_faces': mouth_faces, 'cutaway': cutaway,
            'service_analytic_corrections': correction,
            'fluid_volume_mm3': solid_volume(fluid),
            'volume_integration': {'method': 'OCCT adaptive Gauss exact-surface integration',
                                   'relative_integration_epsilon': 1e-12,
                                   'acceptance_gates_unchanged': True},
            'analytic_fluid_volume_mm3': sum(analytic_main_gas_volumes(master).values()) + correction['fluid_delta_mm3']}
