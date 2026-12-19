"""Read-only gateway, correction replay and weekly evaluation. Never sends mail."""
import argparse
import json
import os
import re
from datetime import datetime, timedelta
from urllib.request import Request, HTTPRedirectHandler, build_opener
from urllib.parse import urlsplit

from desk import ROOT, IST, replay

PRIVATE = ROOT / 'private'
LEVELS = ('Draft', 'Review', 'Urgent')


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url):
    parts = urlsplit(url)
    demo = parts.hostname == '127.0.0.1' and parts.scheme == 'http'
    if not demo and (parts.scheme != 'https' or not parts.hostname or parts.username):
        raise ValueError('Use an HTTPS gateway or the loopback demo.')
    headers = {} if demo else {'Authorization': 'Bearer ' + os.environ['KELVIN_TOKEN']}
    with build_opener(NoRedirect).open(Request(url, headers=headers), timeout=10) as res:
        return json.loads(res.read(8_000_001))


def apply_feedback(result, reviews):
    # Only adopt a stricter route. No feedback can grant access or create a draft.
    rules = {}
    for event in reviews:
        if event['actual'] in ('Review','Urgent'):
            key = event['pattern']
            if rules.get(key) != 'Urgent':
                rules[key] = event['actual']
    for row in result['messages']:
        key = row['pattern']
        target = rules.get(key)
        if target and LEVELS.index(target) > LEVELS.index(row['priority']):
            row.update(priority=target, draft=None, topic='Agent correction',
                       action='Prior review raised the priority for this wording. Check the original.')


def load_reviews(paths):
    latest = {}
    for path in paths:
        with open(path, encoding='utf8') as f:
            for event in json.load(f)['reviews']:
                if event['actual'] not in LEVELS or event['predicted'] not in LEVELS:
                    raise ValueError('Unknown route')
                latest[(event['source'], event['id'])] = event
    return list(latest.values())


def report(events, start):
    days = [(start + timedelta(days=i)).isoformat() for i in range(7)]
    week = [e for e in events if e['day'] in days]
    timed = [e for e in week if all(type(e.get(k)) in (float,int) and e[k] >= 0
                                   for k in ('baseline','assisted'))]
    return dict(daily_reviews={d: sum(e['day']==d for e in week) for d in days},
                reviewed=len(week),
                route_agreement_pct=round(100*sum(e['actual']==e['predicted'] for e in week)/len(week),1) if week else None,
                missed_urgent=[e['id'] for e in week if e['actual']=='Urgent' and e['predicted']!='Urgent'],
                timed_pairs=len(timed),
                seconds_saved=sum(e['baseline']-e['assisted'] for e in timed) if timed else None)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--url')
    parser.add_argument('--reviews', nargs='+', default=[])
    parser.add_argument('--week', help='First date in IST, YYYY-MM-DD')
    args = parser.parse_args()
    events = load_reviews(args.reviews)
    if args.week:
        start = datetime.strptime(args.week,'%Y-%m-%d').date()
        for source in sorted({e['source'] for e in events} or {'No data'}):
            print(source, json.dumps(report([e for e in events if e['source']==source],start),indent=2))
        return
    data = fetch(args.url) if args.url else json.loads((ROOT/'client-inbox.json').read_text(encoding='utf8'))
    ids = [m['id'] for m in data['inbox']]
    if not ids or len(set(ids)) != len(ids) or not all(re.fullmatch(r'[a-zA-Z0-9_-]{1,80}',i) for i in ids):
        raise ValueError('Expected unique opaque message IDs')
    source = ('Demo' if urlsplit(args.url).scheme=='http' else 'Gateway') if args.url else 'Sample'
    result = replay(data,connected=bool(args.url),now=datetime.now(IST))
    result['source'] = source
    apply_feedback(result,[e for e in events if e['source']==source])
    PRIVATE.mkdir(exist_ok=True)
    payload = json.dumps(result,ensure_ascii=False).replace('<',r'\u003c')
    path = PRIVATE / (source+'-review.html')
    path.write_text((ROOT/'template.html').read_text(encoding='utf8').replace('__DATA__',payload),encoding='utf8')
    print('Open',path,'|',len(ids),'messages | 0 sent')


if __name__ == '__main__':
    main()
