"""Original-frame downloads requested over Bluetooth, against a simulated frame."""
import sys,types,unittest
from unittest.mock import AsyncMock,patch
from test_controller import manager,FrameError
from test_original_ble import OriginalFrame
from test_art_delivery import picture

class Lost(Exception):"""Stands in for a Bluetooth library error, which is not a RuntimeError."""

class Device:
 """A frame that answers like firmware 1.4 and only downloads when asked over BLE."""
 def __init__(self,stored=(92,206),script=(1,1,2)):
  self.stored=list(stored);self.script=list(script);self.state=0;self.pending=None;self.shown=None
  self.commands=[];self.drop_after=None;self.connections=0
 def connection(self):
  device=self
  class Frame(OriginalFrame):
   async def __aenter__(self):device.connections+=1;return self
   async def __aexit__(self,*args):pass
   async def info(self):return (await self.command('02')).hex()
   async def mode_info(self):return bytes([1,0,device.shown or 0,0,0,0]).hex()
   async def command(self,data):return device.command(data)
  return Frame()
 def command(self,data):
  self.commands.append(data)
  if self.drop_after==data:self.drop_after=None;raise Lost()
  if data=='02':return bytes([1,28,10,1,0,self.shown or 0,len(self.stored)]+self.stored+[0]*(10-len(self.stored)))
  if data=='0f7b00':
   if self.pending and self.script:
    self.state=self.script.pop(0)
    if self.state==2:self.stored.append(self.pending);self.pending=None
   return bytes([1,53,49,self.state,1]+[0]*10+[40])
  if data.startswith('0f7a0101'):self.pending=int(data[8:],16)
  if data.startswith('0f7a02'):self.shown=int(data[6:],16)
  return b'\x01'
 def requests(self):return [c for c in self.commands if c.startswith('0f7a0101')]

class Tests(unittest.IsolatedAsyncioTestCase):
 def setUp(self):
  self.now=0
  async def sleep(seconds):self.now+=seconds
  clock=types.SimpleNamespace(monotonic=lambda:self.now,time=lambda:1000+self.now)
  scope=type(manager()).upload.__globals__
  for patcher in (patch('asyncio.sleep',new=sleep),patch.dict(scope,{'time':clock})):patcher.start();self.addCleanup(patcher.stop)
 def setup(self,device,mode='hybrid'):
  m=manager();m.config['model']='frame1';m.data['connection_mode']=mode;m.local_key={'key':'private'}
  m.cloud_art=AsyncMock(return_value=75);m.client.download=AsyncMock();m.client.select_downloaded=AsyncMock(return_value=False)
  m.local_connection=AsyncMock(side_effect=lambda:device.connection());return m
 async def test_wakes_wifi_then_downloads_and_selects_without_cloud_request(self):
  d=Device();m=self.setup(d);result=await m.upload(picture())
  self.assertTrue(result['sent']);self.assertTrue(result['local_storage_verified']);self.assertEqual(d.shown,75)
  self.assertLess(d.commands.index('0f7a00'),d.commands.index('0f7a01014b'));self.assertEqual(len(d.requests()),1)
  m.client.download.assert_not_awaited();self.assertEqual(m.status,'art_selected')
 async def test_picture_already_stored_is_selected_without_downloading_again(self):
  d=Device([92,75]);m=self.setup(d);await m.upload(picture())
  self.assertEqual(d.requests(),[]);self.assertEqual(d.shown,75);m.client.download.assert_not_awaited()
 async def test_wifi_only_mode_never_uses_bluetooth(self):
  m=self.setup(Device(),'wifi');m.local_connection=AsyncMock(side_effect=AssertionError('Bluetooth forbidden'))
  await m.upload(picture());m.client.download.assert_awaited_once_with(75,'frame1')
 async def test_unreachable_frame_falls_back_to_cloud_request(self):
  m=self.setup(Device());m.local_connection=AsyncMock(side_effect=Lost())
  self.assertFalse(await m.bluetooth_download(75))
  m.local_connection=AsyncMock(side_effect=FrameError('not reachable'));await m.upload(picture())
  m.client.download.assert_awaited_once_with(75,'frame1')
 async def test_connection_lost_while_downloading_is_not_requested_twice(self):
  d=Device(script=(1,1,1,2));m=self.setup(d);original=d.command;polls=0
  def drop(data):
   nonlocal polls
   if data=='0f7b00':
    polls+=1
    if polls==3:raise Lost()
   return original(data)
  d.command=drop
  await m.upload(picture());self.assertEqual(len(d.requests()),1);self.assertGreater(d.connections,1);self.assertEqual(d.shown,75)
 async def test_lost_reply_to_the_request_does_not_send_a_cloud_request(self):
  d=Device();d.drop_after='0f7a01014b';m=self.setup(d);await m.upload(picture())
  self.assertEqual(d.shown,75);self.assertEqual(len(d.requests()),2);m.client.download.assert_not_awaited()
 async def test_download_that_never_starts_is_retried_once_then_reported(self):
  d=Device(script=());m=self.setup(d)
  with self.assertRaisesRegex(FrameError,'did not finish downloading'):await m.upload(picture())
  self.assertEqual(len(d.requests()),2);self.assertIsNone(d.shown);m.client.download.assert_not_awaited();self.assertEqual(m.status,'error')
 async def test_failure_after_starting_is_not_restarted(self):
  d=Device(script=(1,3));m=self.setup(d)
  with self.assertRaisesRegex(FrameError,'state 3'):await m.upload(picture())
  self.assertEqual(len(d.requests()),1)
 async def test_stale_failed_state_does_not_fail_a_new_request(self):
  d=Device(script=(3,3,1,2));d.state=3;m=self.setup(d);await m.upload(picture())
  self.assertEqual(len(d.requests()),1);self.assertEqual(d.shown,75)
 async def test_full_frame_is_reported_and_nothing_is_requested(self):
  d=Device(range(1,11));m=self.setup(d)
  with self.assertRaisesRegex(FrameError,'ten stored pictures'):await m.upload(picture())
  self.assertEqual(d.requests(),[]);self.assertEqual(len(d.stored),10)
 async def test_permanent_silence_after_request_is_bounded(self):
  d=Device(script=());m=self.setup(d);original=d.command
  def silent(data):
   if d.requests():raise Lost()
   return original(data)
  d.command=silent
  with self.assertRaisesRegex(FrameError,'Lost Bluetooth contact'):await m.upload(picture())
  self.assertLess(self.now,260);m.client.download.assert_not_awaited()
 async def test_notification_picture_uses_the_same_download(self):
  d=Device();m=self.setup(d);m.data['manual_baby']=True
  m.read_local_baby=AsyncMock(return_value=picture())
  import hashlib;m.data['cloud_art_uploads']={hashlib.sha256(picture()).hexdigest():75}
  await m.reconcile();self.assertEqual(m.data['baby_indices'],[75]);self.assertEqual(d.shown,75);self.assertEqual(m.status,'baby_selected')
 def remembered(self,album):
  import hashlib
  m=manager();m.config['model']='frame1';m.data['connection_mode']='hybrid'
  m.data['cloud_art_uploads']={hashlib.sha256(picture()).hexdigest():75}
  m.client.catalogue=AsyncMock(return_value=[{'imageIndex':i} for i in album]);m.client.reported_state=AsyncMock(return_value={})
  m.client.upload_assets=AsyncMock(return_value=['main.jpg','thumb.jpg','data.bin']);m.client.register_image=AsyncMock(return_value=76)
  m.local_connection=AsyncMock(side_effect=FrameError('not reachable'))
  return m
 async def test_picture_deleted_from_the_album_is_registered_again(self):
  m=self.remembered([7,8])
  package=types.ModuleType('frame_test');package.__path__=[]
  native=types.ModuleType('frame_test.native_image');native.cloud_assets=lambda *args:(b'',b'',b'')
  scope=type(m).cloud_art.__globals__
  with patch.dict(sys.modules,{'frame_test':package,'frame_test.native_image':native}),patch.dict(scope,{'__name__':'frame_test','__package__':'frame_test'}):
   self.assertEqual(await m.cloud_art(picture()),76)
  m.client.register_image.assert_awaited_once();self.assertEqual(list(m.data['cloud_art_uploads'].values()),[76])
 async def test_picture_still_in_the_album_is_not_registered_again(self):
  m=self.remembered([7,75]);self.assertEqual(await m.cloud_art(picture()),75);m.client.upload_assets.assert_not_awaited()
 async def test_repeated_or_empty_catalogue_entries_are_not_extra_pictures(self):
  frame=Device([92,206,206,0]).connection()
  self.assertEqual(await frame.indices(),[92,206]);self.assertEqual(len(await frame.listed()),4)

if __name__=='__main__':unittest.main()
