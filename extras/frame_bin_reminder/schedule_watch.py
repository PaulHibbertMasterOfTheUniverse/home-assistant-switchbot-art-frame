"""Validate dated council collections and Christmas notice without double shifting."""
from collections import Counter
from datetime import date, timedelta
from html.parser import HTMLParser
import re

SERVICES={'recycling-collection-service':'blue','domestic-waste-collection-service':'black'}
WEEKDAYS=('Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday')
class Text(HTMLParser):
    def __init__(self):super().__init__();self.parts=[]
    def handle_data(self,data):self.parts.append(data)

def season_year(day):
    if day.month==12:return day.year
    if day.month==1 and day.day<=7:return day.year-1
    return None

def holiday_changes(html,year):
    parser=Text();parser.feed(html)
    text=' '.join(' '.join(parser.parts).split())
    if not re.search(r'Christmas.{0,80}\b'+str(year)+r'\b',text,re.I):
        raise ValueError('Council Christmas notice is missing or belongs to another year')
    day=r'(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\s+(\d{1,2})\s+(December|January)'
    pattern=day+r'\s*(?:'+str(year)+r'|'+str(year+1)+r')?\s+will be collected on\s+'+day
    changes={}
    for match in re.finditer(pattern,text,re.I):
        a,an,am,b,bn,bm=match.groups()
        old=date(year+(am.lower()=='january'),12 if am.lower()=='december' else 1,int(an))
        new=date(year+(bm.lower()=='january'),12 if bm.lower()=='december' else 1,int(bn))
        if WEEKDAYS[old.weekday()].lower()!=a.lower() or WEEKDAYS[new.weekday()].lower()!=b.lower():
            raise ValueError('Council holiday notice date and weekday disagree')
        if old in changes and changes[old]!=new:raise ValueError('Conflicting holiday changes')
        if abs((old-new).days)>7:raise ValueError('Unexpected holiday date change')
        changes[old]=new
    if not changes:raise ValueError('Council holiday notice format changed; manual check required')
    return changes

def collection_plan(payload,target,notice=None):
    if not isinstance(payload,list):raise ValueError('Unreadable council response')
    calendars=[]
    for item in payload:
        if not isinstance(item,dict) or item.get('command')!='settings':continue
        settings=item.get('settings') or {}
        if 'collection_dates' in settings:calendars.append(settings['collection_dates'])
    if len(calendars)!=1 or not isinstance(calendars[0],dict):raise ValueError('Council calendar missing or ambiguous')
    calendar=calendars[0]
    if f'{target.month}_{target.year}' not in calendar:raise ValueError('Council has not published the target month')
    bins={}
    for events in calendar.values():
        if not isinstance(events,list):raise ValueError('Council calendar format changed')
        for event in events:
            if not isinstance(event,dict):raise ValueError('Unreadable calendar event')
            day=date.fromisoformat(event['date']);kind=SERVICES.get(event.get('service-identifier'))
            if kind:bins.setdefault(day,set()).add(kind)
    if any(len(kinds)!=1 for kinds in bins.values()):raise ValueError('Conflicting blue and black collections')
    upcoming=sorted(day for day in bins if target<=day<=target+timedelta(days=15))
    if not upcoming:raise ValueError('No upcoming bin collection within 15 days; schedule needs checking')
    season=season_year(target)
    if season is not None:
        if notice is None:raise ValueError('Christmas collection notice could not be verified')
        changes=holiday_changes(notice,season)
        normal=Counter(day.weekday() for day in bins if season_year(day) is None)
        if not normal:raise ValueError('Cannot establish ordinary collection weekday')
        ordinary,count=normal.most_common(1)[0]
        if count*5<sum(normal.values())*4:raise ValueError('Ordinary bin weekday is ambiguous')
        for old,new in changes.items():
            if old.weekday()!=ordinary:continue
            # Feed already contains actual dates. Never shift a revised date twice.
            if old in bins or new not in bins:
                raise ValueError('Council dated calendar disagrees with Christmas notice; check collection manually')
    kind=next(iter(bins[target])) if target in bins else 'none'
    if kind=='none':
        if not any(target-timedelta(days=15)<=day<target for day in bins):
            raise ValueError('Cannot verify an empty collection day from the available calendar')
    nxt=upcoming[0]
    return {'collection':kind,'collection_date':target.isoformat(),
            'next_collection_date':nxt.isoformat(),'next_collection':next(iter(bins[nxt])),
            'holiday_notice_verified':season is not None}
