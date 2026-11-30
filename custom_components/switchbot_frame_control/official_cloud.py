"""Explicit Frame 2 OpenAPI uploads with durable, read-only follow-up."""
import asyncio
import base64
import hashlib
import hmac
import io
import json
import time
import uuid
from urllib.parse import urlsplit

from PIL import Image, ImageOps
from .protocol import FrameError

ACTIVE = {'requesting', 'accepted', 'uncertain'}


def image_identity(url):
    """Exclude expiring access signatures without exposing private URLs."""
    if not isinstance(url, str) or not url:
        return None
    return hashlib.sha256(urlsplit(url).path.encode()).hexdigest()


def prepare_jpeg(content):
    # A conservative tested request budget, not a claimed vendor size limit.
    with Image.open(io.BytesIO(content)) as source:
        image = ImageOps.exif_transpose(source).convert('RGB')
        for bound in (1600, 1280, 1024):
            image.thumbnail((bound, bound), Image.Resampling.LANCZOS)
            for quality in (90, 80, 70, 60, 50):
                output = io.BytesIO()
                image.save(output, 'JPEG', quality=quality, optimize=True)
                if output.tell() <= 450_000:
                    return output.getvalue()
    raise FrameError('Could not prepare a JPEG within the official upload request budget')


class OfficialCloud:
    def __init__(self, manager):
        self.manager = manager
        self.credentials = manager.config.get('_official_cloud', {})

    async def request(self, path, payload=None):
        token = self.credentials.get('token', '')
        secret = self.credentials.get('secret', '')
        if not token or not secret:
            raise FrameError('Configure the SwitchBot OpenAPI token and secret in integration options')
        timestamp = str(int(time.time() * 1000))
        nonce = str(uuid.uuid4())
        signature = base64.b64encode(hmac.new(
            secret.encode(), (token + timestamp + nonce).encode(), hashlib.sha256
        ).digest()).decode()
        headers = {'Authorization': token, 'sign': signature, 't': timestamp,
                   'nonce': nonce, 'Content-Type': 'application/json'}
        try:
            async with self.manager.client.http.request(
                'POST' if payload is not None else 'GET',
                'https://api.switch-bot.com/v1.1/' + path,
                headers=headers, json=payload, timeout=30,
            ) as response:
                if response.status != 200:
                    error = FrameError(f'SwitchBot OpenAPI HTTP {response.status}')
                    error.definite_rejection = response.status in (400, 401, 403, 404, 413, 429)
                    raise error
                result = await response.json()
        except (asyncio.TimeoutError, OSError, ValueError) as error:
            raise FrameError('SwitchBot OpenAPI response unavailable; upload outcome may be uncertain') from None
        if not isinstance(result, dict):
            raise FrameError('SwitchBot OpenAPI returned an unreadable response; outcome uncertain')
        if result.get('statusCode') != 100:
            error = FrameError('SwitchBot OpenAPI rejected the request; code ' + str(result.get('statusCode')))
            error.definite_rejection = True
            raise error
        body = result.get('body', {})
        if body is None:
            return {}
        if not isinstance(body, dict):
            raise FrameError('SwitchBot OpenAPI returned an unreadable body; outcome uncertain')
        return body

    def device_path(self):
        device = self.manager.client.device.replace(':', '')
        if len(device) != 12 or any(c not in '0123456789abcdefABCDEF' for c in device):
            raise FrameError('Official upload requires the configured Frame 2 Bluetooth device identity')
        return 'devices/' + device

    async def submit(self, content):
        manager = self.manager
        if manager.config.get('model') != 'frame2' or manager.connection_mode() != 'wifi':
            raise FrameError('Official uploads currently require Frame 2 in Wi-Fi mode')
        previous = manager.data.get('last_official_delivery', {})
        if previous.get('stage') in ACTIVE:
            raise FrameError('An official delivery is awaiting status; inspect it before sending another picture')
        status = await self.request(self.device_path() + '/status')
        baseline = image_identity(status.get('imageUrl'))
        if baseline is None:
            raise FrameError('The official API did not provide a baseline image identity; nothing uploaded')
        jpeg = await manager.hass.async_add_executor_job(prepare_jpeg, content)
        delivery = {'operation_id': str(uuid.uuid4()), 'stage': 'requesting',
                    'started_at': time.time(), 'deadline': time.time() + 300,
                    'baseline_image_hash': baseline,
                    'source_hash': hashlib.sha256(content).hexdigest(), 'jpeg_bytes': len(jpeg)}
        manager.data['last_official_delivery'] = delivery
        await manager.save()  # A restart must never repeat an uncertain POST.
        try:
            await self.request(self.device_path() + '/commands', {
                'commandType': 'command', 'command': 'uploadImage',
                'parameter': {'imageBase64': 'data:image/jpeg;base64,' + base64.b64encode(jpeg).decode()},
            })
        except FrameError as error:
            delivery['stage'] = 'rejected' if getattr(error, 'definite_rejection', False) else 'uncertain'
            await manager.save()
            if delivery['stage'] == 'rejected':
                raise
        else:
            delivery.update(stage='accepted', accepted_at=time.time())
            await manager.save()
        manager.last_transport = 'SwitchBot OpenAPI / Wi-Fi'
        manager.last_storage_verified = False
        manager.last_action = 'Official upload submitted; checking cloud-reported image changes'
        manager.publish('official_delivery_waiting')
        self.queue()
        return {'sent': False, 'accepted': delivery['stage'] == 'accepted',
                'pending': True, 'cloud_upload': True, 'display_verified': False,
                'transport': manager.last_transport, 'cloud_delivery': dict(delivery)}

    def queue(self):
        manager = self.manager
        if manager.data.get('last_official_delivery', {}).get('stage') not in ACTIVE:
            return
        if getattr(manager, '_official_monitor', None) and not manager._official_monitor.done():
            return
        task = manager.hass.async_create_task(self.monitor())
        manager._official_monitor = task
        manager.tasks.add(task)
        task.add_done_callback(manager.tasks.discard)

    async def monitor(self):
        manager = self.manager
        delivery = manager.data['last_official_delivery']
        while delivery.get('stage') in ACTIVE:
            if time.time() >= delivery['deadline']:
                delivery['stage'] = 'unconfirmed'
                manager.last_action = 'Official delivery unconfirmed after five minutes. Check the frame before sending again.'
                await manager.save()
                manager.publish('official_delivery_unconfirmed')
                return
            await asyncio.sleep(10)
            if manager.data.get('last_official_delivery') is not delivery:
                return
            try:
                status = await self.request(self.device_path() + '/status')
            except FrameError:
                delivery['status_read_errors'] = delivery.get('status_read_errors', 0) + 1
                await manager.save()
                continue
            identity = image_identity(status.get('imageUrl'))
            delivery['last_checked_at'] = time.time()
            if identity and identity != delivery['baseline_image_hash']:
                # Concurrent phone/app activity can change this too. Never claim
                # exact target matching or visually verified screen completion.
                delivery.update(stage='cloud_image_changed', observed_image_hash=identity,
                                reported_at=time.time())
                manager.last_action = 'SwitchBot cloud reports a changed image after upload; check the physical screen'
                await manager.save()
                manager.publish('official_cloud_image_changed')
                return
            await manager.save()
