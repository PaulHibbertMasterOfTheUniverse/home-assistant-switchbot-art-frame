"""Experimental 7.1-inch routing, crop and generation restrictions.

These tests establish software behavior, not physical display compatibility.
"""
import ast
import io
from pathlib import Path
from types import SimpleNamespace
import unittest
from PIL import Image
from test_controller import native, FrameError
from test_fully_local import picture
from test_multiframe import environment

ROOT = Path(__file__).parent.parent / 'custom_components/switchbot_frame_control'


class Tests(unittest.TestCase):
    def test_setup_accepts_small_frame2_but_rejects_original_size(self):
        tree = ast.parse((ROOT / 'config_flow.py').read_text())
        scope = {'FrameError': FrameError}
        nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                 and node.name == 'validate_details']
        exec(compile(ast.Module(body=nodes, type_ignores=[]), 'config_flow', 'exec'), scope)
        details = {'panel_size': '7.1', 'connection_mode': 'wifi', 'keep_cloud_login': True}
        self.assertEqual(scope['validate_details'](details, 'frame2'), details)
        for model, size in [('frame1', '7.1'), ('frame2', '7.3'), ('frame2', '31.5')]:
            with self.assertRaises(FrameError):
                scope['validate_details']({**details, 'panel_size': size}, model)

    def test_yaml_registry_exposes_correct_dimensions_and_preserves_default(self):
        env = environment()
        small = env['frame_configs']({'device_id': 'SYNTHETIC', 'panel_size': '7.1'})[0]
        self.assertEqual(small['panel_size'], '7.1')
        self.assertEqual(env['frame_configs']({'device_id': 'SYNTHETIC'})[0]['panel_size'], '13.3')
        manager = SimpleNamespace(frame_id='small', name='Small', entity_id='sensor.small',
                                  local_key={}, config=small, data={})
        description = env['FrameRegistry'](None, {'small': manager}).descriptions()[0]
        self.assertEqual((description['width'], description['height']), (1600, 1200))
        with self.assertRaises(FrameError):
            env['frame_configs']({'device_id': 'SYNTHETIC', 'model': 'frame1', 'panel_size': '7.1'})

    def test_experimental_cloud_buffer_matches_existing_encoder(self):
        small = native['cloud_assets'](picture(), 'frame2', '7.1')
        existing = native['cloud_assets'](picture(), 'frame2', '13.3')
        self.assertEqual(small, existing)
        self.assertEqual(len(small[2]), 960000)
        with Image.open(io.BytesIO(small[0])) as image:
            self.assertEqual(image.size, (1600, 1200))
        with self.assertRaises(ValueError):
            native['cloud_assets'](picture(), 'frame1', '7.1')

    def test_gallery_portrait_and_flip_use_same_transport_as_13inch(self):
        tree = ast.parse((ROOT / 'gallery.py').read_text())
        scope = {'io': io, 'Image': Image, 'ImageOps': __import__('PIL.ImageOps', fromlist=['ImageOps'])}
        nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                 and node.name == 'prepare_transport']
        exec(compile(ast.Module(body=nodes, type_ignores=[]), 'gallery', 'exec'), scope)
        for orientation in ('portrait', 'landscape'):
            for flipped in (False, True):
                layout = {'orientation': orientation, 'flipped': flipped}
                self.assertEqual(scope['prepare_transport'](picture(), layout, '7.1'),
                                 scope['prepare_transport'](picture(), layout, '13.3'))
