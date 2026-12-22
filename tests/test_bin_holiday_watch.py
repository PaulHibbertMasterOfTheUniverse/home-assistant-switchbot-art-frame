import asyncio,ast,copy,importlib.util,types,unittest
from datetime import datetime,date,timedelta,timezone
from pathlib import Path
from unittest.mock import AsyncMock
import sys
sys.path.insert(0,str(Path(__file__).parents[1]))
from extras.frame_bin_reminder import schedule_watch as w
NOTICE='''<h1>Christmas and New Year 2026- Bin Collections</h1>
<p>Bins usually collected on Wednesday 23 December will be collected on Tuesday 22 December</p>
<p>Bins usually collected on Friday 1 January will be collected on Saturday 2 January</p>'''
def payload(moved=True):
 events=[{'date':d,'service-identifier':s} for d,s in [('2026-11-25','recycling-collection-service'),('2026-12-09','recycling-collection-service'),('2026-12-16','domestic-waste-collection-service'),('2026-12-22' if moved else '2026-12-23','recycling-collection-service'),('2026-12-30','domestic-waste-collection-service'),('2027-01-06','recycling-collection-service')]]
 return [{'command':'settings','settings':{'collection_dates':{'11_2026':events[:1],'12_2026':events[1:-1],'1_2027':events[-1:]}}},{'command':'insert','settings':None}]
class PlanTests(unittest.TestCase):
 def test_shifted_blue_date_used_without_double_shift(self):self.assertEqual(w.collection_plan(payload(),date(2026,12,22),NOTICE)['collection'],'blue')
 def test_original_date_empty_verified_from_notice(self):
  p=w.collection_plan(payload(),date(2026,12,23),NOTICE);self.assertEqual(p['collection'],'none');self.assertEqual(p['next_collection_date'],'2026-12-30')
 def test_stale_unadjusted_feed_is_rejected(self):
  with self.assertRaisesRegex(ValueError,'disagrees'):w.collection_plan(payload(False),date(2026,12,22),NOTICE)
 def test_missing_notice_is_not_no_collection(self):
  with self.assertRaisesRegex(ValueError,'notice'):w.collection_plan(payload(),date(2026,12,23))
 def test_wrong_year_and_bad_weekday_notice_rejected(self):
  for n in [NOTICE.replace('2026','2025'),NOTICE.replace('Tuesday 22','Monday 22')]:
   with self.assertRaises(ValueError):w.collection_plan(payload(),date(2026,12,23),n)
 def test_network_error_page_not_valid_notice(self):
  with self.assertRaises(ValueError):w.collection_plan(payload(),date(2026,12,23),'<h1>Service unavailable</h1>')
 def test_conflicting_bin_types_rejected(self):
  p=payload();p[0]['settings']['collection_dates']['12_2026'].append({'date':'2026-12-22','service-identifier':'domestic-waste-collection-service'})
  with self.assertRaisesRegex(ValueError,'Conflicting'):w.collection_plan(p,date(2026,12,22),NOTICE)
 def test_unknown_target_month_rejected(self):
  with self.assertRaises(ValueError):w.collection_plan(payload(),date(2027,2,1))
 def test_empty_future_rejected(self):
  with self.assertRaises(ValueError):w.collection_plan(payload(),date(2027,1,25))
 def test_cross_year_dates(self):
  changes=w.holiday_changes(NOTICE,2026);self.assertEqual(changes[date(2027,1,1)],date(2027,1,2))
class HAError(Exception):pass
ns={'dt_util':types.SimpleNamespace(parse_datetime=lambda value:datetime.fromisoformat(value) if value else None),'timedelta':timedelta,'HomeAssistantError':HAError}
tree=ast.parse((Path(__file__).parents[1]/'extras/frame_bin_reminder/__init__.py').read_text())
node=next(n for n in next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Reminder').body if getattr(n,'name',None)=='tick')
exec(compile(ast.Module(body=[node],type_ignores=[]),'actual_tick','exec'),ns)
class TickTests(unittest.IsolatedAsyncioTestCase):
 def make(self,now,kind='blue'):
  data={'enabled':True};calls=[]
  async def run(op):
   calls.append(op)
   if op=='refresh':data.update(checked_at=now.isoformat(),collection_date=(now.date()+timedelta(days=1)).isoformat(),collection=kind,schedule_error=None)
  return types.SimpleNamespace(lock=types.SimpleNamespace(locked=lambda:False),data=data,config={},run=run),calls
 async def test_exact_missed_monday_now_checks_and_shows(self):
  now=datetime(2026,12,21,16,tzinfo=timezone.utc);s,c=self.make(now);await ns['tick'](s,now);self.assertEqual(c,['refresh','show'])
 async def test_daily_morning_check_does_not_send_to_frame(self):
  now=datetime(2026,12,21,8,tzinfo=timezone.utc);s,c=self.make(now);await ns['tick'](s,now);self.assertEqual(c,['refresh'])
 async def test_nondue_monday_does_not_show_no_collection(self):
  now=datetime(2026,12,21,16,tzinfo=timezone.utc);s,c=self.make(now,'none');await ns['tick'](s,now);self.assertEqual(c,['refresh'])
 async def test_failures_warn_without_frame_send_and_backoff(self):
  now=datetime(2026,12,21,16,tzinfo=timezone.utc);s,c=self.make(now)
  async def fail(op):c.append(op);raise HAError('unavailable')
  s.run=fail;await ns['tick'](s,now);await ns['tick'](s,now+timedelta(minutes=1));self.assertEqual(c,['refresh'])
 async def test_disabled_schedule_remains_disabled(self):
  now=datetime(2026,12,21,16,tzinfo=timezone.utc);s,c=self.make(now);s.data['enabled']=False;await ns['tick'](s,now);self.assertEqual(c,[])
 async def test_overdue_restoration_has_priority_even_disabled(self):
  now=datetime(2026,12,21,20,tzinfo=timezone.utc);s,c=self.make(now);s.data.update(enabled=False,snapshot={'deadline':now.isoformat()});await ns['tick'](s,now);self.assertEqual(c,['restore'])
 async def test_completed_daily_window_not_repeated(self):
  now=datetime(2026,12,21,16,tzinfo=timezone.utc);s,c=self.make(now);s.data['last_display_window']=now.date().isoformat();await ns['tick'](s,now);self.assertEqual(c,['refresh'])

class PublicRefreshTests(unittest.IsolatedAsyncioTestCase):
 async def test_calendar_source_retains_its_dates_and_clears_warning(self):
  from extras.frame_bin_reminder import Reminder
  from unittest.mock import Mock,patch
  now=datetime(2026,12,21,16,tzinfo=timezone.utc)
  obj=object.__new__(Reminder);obj.data={};obj.config={'source':'calendar','calendar_entity':'calendar.collections'}
  obj.save=AsyncMock();obj.publish=Mock()
  obj.hass=types.SimpleNamespace(states=types.SimpleNamespace(get=lambda _:types.SimpleNamespace(state='on')),services=types.SimpleNamespace(async_call=AsyncMock(return_value={'calendar.collections':{'events':[{'summary':'Blue recycling'}]}})))
  notify=types.SimpleNamespace(async_create=Mock(),async_dismiss=Mock())
  with patch('extras.frame_bin_reminder.dt_util.now',return_value=now),patch.dict(sys.modules,{'homeassistant.components.persistent_notification':notify}):
   self.assertEqual(await obj.refresh(),'blue')
  self.assertEqual(obj.data['collection_date'],'2026-12-22');self.assertIsNone(obj.data['schedule_error']);notify.async_dismiss.assert_called_once()
 async def test_calendar_unavailable_warns_and_does_not_record_none(self):
  from extras.frame_bin_reminder import Reminder
  from homeassistant.exceptions import HomeAssistantError
  from unittest.mock import Mock,patch
  obj=object.__new__(Reminder);obj.data={};obj.config={'source':'calendar','calendar_entity':'calendar.collections'};obj.save=AsyncMock();obj.publish=Mock()
  obj.hass=types.SimpleNamespace(states=types.SimpleNamespace(get=lambda _:types.SimpleNamespace(state='unavailable')))
  notify=types.SimpleNamespace(async_create=Mock(),async_dismiss=Mock())
  with patch.dict(sys.modules,{'homeassistant.components.persistent_notification':notify}):
   with self.assertRaises(HomeAssistantError):await obj.refresh()
  self.assertIn('schedule_error',obj.data);self.assertNotIn('collection',obj.data);notify.async_create.assert_called_once();notify.async_dismiss.assert_not_called()

class PublicTickTests(unittest.IsolatedAsyncioTestCase):
 make=TickTests.make
 async def test_custom_no_collection_weekday_preserved(self):
  now=datetime(2026,12,21,16,tzinfo=timezone.utc);s,c=self.make(now,'none');s.config={'reminder_weekday':0};await ns['tick'](s,now);self.assertEqual(c,['refresh','show'])
 async def test_fresh_morning_check_is_refreshed_at_display_time(self):
  now=datetime(2026,12,21,16,tzinfo=timezone.utc);s,c=self.make(now);s.data.update(checked_at=now.replace(hour=15).isoformat(),collection_date='2026-12-22',collection='blue');await ns['tick'](s,now);self.assertEqual(c,['refresh','show'])

if __name__=='__main__':unittest.main()
