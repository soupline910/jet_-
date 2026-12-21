"""Render existing verified physical/cutaway .blend files; never resave them.

Root queue example:
blender --background --factory-startup --python .../render_preview.py -- --index .../visual_export_manifest.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time

import bpy


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--index', required=True, type=Path)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    base = args.index.resolve().parent
    out = args.out.resolve() if args.out else base / 'renders'
    out.mkdir(parents=True, exist_ok=True)
    index = json.loads(args.index.read_text())
    results = {}
    start = time.monotonic()
    for role, filename in [('physical_full360', 'physical.png'), ('presentation_cutaway', 'cutaway.png')]:
        source = base / index['roles'][role]['blend']
        before = sha256(source)
        bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False)
        scene = bpy.context.scene
        if scene.get('master_sha256') != index['master_sha256'] or scene.get('model_role') != role:
            raise ValueError(f'{role}: saved source provenance differs')
        if scene.camera is None:
            raise ValueError(f'{role}: saved scene has no camera')
        scene.render.engine = 'CYCLES'
        scene.cycles.device = 'CPU'
        scene.cycles.samples = 24
        scene.cycles.use_denoising = False
        scene.cycles.max_bounces = 4
        scene.cycles.diffuse_bounces = 2
        scene.cycles.glossy_bounces = 2
        scene.cycles.transmission_bounces = 0
        scene.cycles.transparent_max_bounces = 0
        scene.render.threads_mode = 'FIXED'
        scene.render.threads = min(4, os.cpu_count() or 1)
        scene.render.resolution_x = 1400
        scene.render.resolution_y = 800
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = 'PNG'
        scene.render.image_settings.color_mode = 'RGB'
        scene.render.film_transparent = False
        scene.view_settings.view_transform = 'AgX'
        scene.view_settings.exposure = -1.0
        target = out / filename
        scene.render.filepath = str(target)
        role_start = time.monotonic()
        bpy.ops.render.render(write_still=True)
        after = sha256(source)
        if before != after:
            raise ValueError(f'{role}: source .blend changed during render')
        results[role] = {'source_blend': str(source.relative_to(base)),
                          'source_sha256_before': before, 'source_sha256_after': after,
                          'source_resaved': False, 'render': str(target),
                          'render_sha256': sha256(target), 'engine': 'CYCLES_CPU',
                          'samples': 24, 'denoising': False, 'resolution_px': [1400, 800],
                          'view_transform': scene.view_settings.view_transform,
                          'exposure_stops': scene.view_settings.exposure,
                          'elapsed_seconds': time.monotonic() - role_start,
                          'scope': 'Visual review from saved nominal geometry; not dimensional or physical performance evidence'}
        print('C7_PREVIEW_RENDERED', role, target, flush=True)
    report = {'schema': 'c7_saved_model_render_preview_v1', 'master_sha256': index['master_sha256'],
              'blender_version': bpy.app.version_string, 'roles': results,
              'elapsed_seconds': time.monotonic() - start,
              'source_files_unchanged': all(row['source_sha256_before'] == row['source_sha256_after'] for row in results.values())}
    (out / 'render_report.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
