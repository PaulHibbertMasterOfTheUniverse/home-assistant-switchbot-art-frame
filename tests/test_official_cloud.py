"""Regression checks for single-request OpenAPI delivery and bounded payloads."""
import importlib
import io
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
from PIL import Image

ROOT = Path(__file__).parent.parent / 'custom_components/switchbot_frame_control'
pkg = types.ModuleType('official_test_package')
pkg.__path__ = [str(ROOT)]
sys.modules[pkg.__name__] = pkg
module = importlib.import_module(pkg.__name__ + '.official_cloud')


class Tests(unittest.IsolatedAsyncioTestCase):
    def test_url_identity_excludes_signature_and_keeps_path(self):
        self.assertEqual(module.image_identity('https://example.invalid/a.jpg?sig=1'),
                         module.image_identity('https://example.invalid/a.jpg?sig=2'))
        self.assertNotEqual(module.image_identity('https://example.invalid/b.jpg'),
                            module.image_identity('https://example.invalid/a.jpg'))

    def test_jpeg_budget_and_no_private_metadata(self):
        out = io.BytesIO()
        Image.effect_noise((2400, 3200), 100).convert('RGB').save(out, 'JPEG')
        prepared = module.prepare_jpeg(out.getvalue())
        self.assertLessEqual(len(prepared), 450000)
        with Image.open(io.BytesIO(prepared)) as image:
            self.assertLessEqual(max(image.size), 1600)
            self.assertFalse(image.getexif())

    def manager(self):
        return types.SimpleNamespace(
            config={'model': 'frame2'}, connection_mode=lambda: 'wifi', data={},
            client=types.SimpleNamespace(device='AABBCCDDEE01'),
            hass=types.SimpleNamespace(async_add_executor_job=AsyncMock(return_value=b'jpeg')),
            save=AsyncMock(), publish=lambda *args: None)

    async def test_uncertain_post_is_never_repeated(self):
        manager = self.manager()
        cloud = module.OfficialCloud(manager)
        cloud.request = AsyncMock(side_effect=[{'imageUrl': 'https://example.invalid/old.jpg'},
                                              module.FrameError('Timeout')])
        cloud.queue = lambda: None
        result = await cloud.submit(b'source')
        self.assertTrue(result['pending'])
        self.assertEqual(manager.data['last_official_delivery']['stage'], 'uncertain')
        with self.assertRaises(module.FrameError):
            await cloud.submit(b'source')
        self.assertEqual(cloud.request.await_count, 2)

    async def test_reported_change_is_not_display_verification(self):
        manager = self.manager()
        manager.data['last_official_delivery'] = {
            'stage': 'accepted', 'deadline': 10**12,
            'baseline_image_hash': module.image_identity('https://example.invalid/old.jpg')}
        cloud = module.OfficialCloud(manager)
        cloud.request = AsyncMock(return_value={'imageUrl': 'https://example.invalid/new.jpg'})
        with patch.object(module.asyncio, 'sleep', new=AsyncMock()):
            await cloud.monitor()
        delivery = manager.data['last_official_delivery']
        self.assertEqual(delivery['stage'], 'cloud_image_changed')
        self.assertNotIn('display_verified', delivery)
        self.assertEqual(cloud.request.await_count, 1)

    async def test_expired_monitor_does_not_resubmit(self):
        manager = self.manager()
        manager.data['last_official_delivery'] = {'stage': 'requesting', 'deadline': 0}
        cloud = module.OfficialCloud(manager)
        cloud.request = AsyncMock()
        await cloud.monitor()
        cloud.request.assert_not_awaited()
        self.assertEqual(manager.data['last_official_delivery']['stage'], 'unconfirmed')
