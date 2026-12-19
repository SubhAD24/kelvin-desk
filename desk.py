"""Offline replay. No mailbox credentials or delivery code."""
import json
import hashlib
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).parent
IST = timezone(timedelta(hours=5, minutes=30))
REF = re.compile(r'\bsr[ -]*(\d+)\b', re.I)
# First match wins. Keep routing instructions separate from customer text.
RULES = [
    ('burn|smoke|shock|fire|spark|safe to use', 'Safety', 'Page the safety lead now. Use the approved incident procedure.'),
    ('aadhaar|aadhar|pan card|attachment|attached|\\d{4}[ -]?\\d{4}[ -]?\\d{4}', 'Privacy', 'Restrict access. Verify document requirements and retention with the privacy lead.'),
    ('cash|rude|behavio|bribe', 'Conduct', 'Escalate the reported cash request or conduct concern to an independent supervisor.'),
    ('consumer forum|leaking|third visit', 'Repeat repair', 'Review repair history and contact the customer about reopening the case.'),
    ('cancel|reschedule', 'Change request', 'Verify ownership and check dispatch before changing the booking.'),
    ('refund|money back', 'Refund', 'Check the return and payment ledger before quoting a refund date.'),
    ('payment reminder|arrange payment', 'Accounts', 'Route to accounts payable for independent invoice verification.'),
    ('partnership|show you how', 'Sales', 'Move to sales enquiries. Suppress support replies.'),
    ('installation', 'Installation', 'Check booking policy and retailer eligibility.'),
    ('disappointed|third mail', 'Dispatch', 'Call dispatch for a live update. Acknowledge repeated contact.'),
]


def classify(message, index, snapshot):
    text = message['subject'] + ' ' + message['body']
    refs = sorted({'SR-' + n for n in REF.findall(text)})
    key = refs[0] if len(refs) == 1 and len(refs[0]) == 8 else None
    matches = index.get(key, [])
    ticket = matches[0] if len(matches) == 1 else None
    row = dict(id=message['id'], received=message['received'], ticket=key,
               evidence=ticket, draft=None, priority='Review')

    def hold(topic, action):
        row.update(topic=topic, action=action)
        return row

    flags = [(topic, action) for pattern, topic, action in RULES if re.search(pattern, text, re.I)]
    if flags:
        if flags[0][0] in ('Safety', 'Privacy', 'Conduct', 'Repeat repair', 'Dispatch'):
            row['priority'] = 'Urgent'
        return hold(flags[0][0], ' '.join(action for _, action in flags))
    if not key:
        return hold('Check reference', 'Request one complete service ID. Never guess a partial match.')
    if not ticket:
        return hold('Check export', 'No unique record. Look up the exact ID in the live system.')
    if not re.search(r'\b(status|when|where|update|scheduled|confirmed|kab|date|tomorrow)\b', text, re.I):
        return hold('Unclear request', 'Read the original and verify intent.')
    received = datetime.fromisoformat(message['received']).astimezone(IST)
    if snapshot.date() != received.date() or snapshot > received:
        return hold('Refresh', 'Get a same-day record available at receipt.')
    hindi = bool(re.search(r'\b(kab|hoga|aayega)\b', text, re.I))
    stamp = snapshot.strftime('%d %b %Y, %H:%M IST')
    status = ticket['status']
    if status == 'scheduled':
        try:
            start, end = ticket['slot'].split('-')
            day = ticket['visit_date']
            a, b = [datetime.strptime(day+' '+t, '%Y-%m-%d %H:%M').replace(tzinfo=IST)
                    for t in (start, end)]
            if b <= a:
                raise ValueError
        except (ValueError, TypeError, AttributeError, KeyError):
            return hold('Check slot', 'Verify the missing or invalid visit window.')
        if a.date() <= received.date():
            return hold('Dispatch', 'Check live dispatch. A booking window cannot establish arrival time.')
        date = a.strftime('%d %b %Y')
        reply = (f'{stamp} ke record ke mutabik, {key} ki visit {date} ko {start} se {end} IST ke beech scheduled hai.'
                 if hindi else f'Our records as of {stamp} show your visit for {key} scheduled for {date}, between {start} and {end} IST.')
    elif status == 'unassigned':
        reply = (f'Intezaar ke liye maaf kijiye. {stamp} tak {key} ke liye technician assign nahi hua tha. Visit ka time abhi confirm nahi hai.'
                 if hindi else f'As of {stamp}, no technician was assigned to {key}. There is no confirmed visit time yet.')
    elif status == 'awaiting_part':
        reply = f'As of {stamp}, your service request {key} was waiting for a part. No visit date was listed.'
    else:
        return hold('Check status', 'Review this ticket state with a supervisor.')
    row.update(priority='Draft', draft=reply)
    return hold('Visit status', 'Verify sender, intent and current record before using this draft.')


def valid(value):
    return isinstance(value, str) and bool(value.strip())


def check(message, export, snapshot, now):
    # Never use a customer identifier parsed from the body to authorize a lookup.
    received = datetime.fromisoformat(message['received'])
    if received.tzinfo is None:
        raise ValueError('Missing timestamp offset')
    row = classify(message, {}, snapshot)
    key = row['ticket']
    hits = [t for t in export['tickets'] if key and t['ticket'] == key]
    uid, thread = message.get('verified_customer_id'), message.get('thread_id')
    verified = (len(hits) == 1 and valid(uid) and uid == hits[0].get('customer_id')
                and message.get('sender_verified') is True)
    fresh = received <= snapshot <= now <= snapshot + timedelta(minutes=5)
    if not (verified and fresh and valid(thread)):
        row['gate'] = 'Blocked · refresh snapshot' if not fresh else 'Blocked · verify identity, ticket and thread'
        if row['topic'] == 'Check export':
            row.update(topic='Verification', action='Check the original request in the helpdesk.')
        return row
    item = {k: hits[0].get(k) for k in ('status','visit_date','slot')}
    # Evaluate the appointment at lookup time, including mail received yesterday.
    row = classify(dict(message, received=snapshot.isoformat()), {key:[item]}, snapshot)
    row.update(received=message['received'], gate='Owner matched · fresh at lookup',
               _group=(uid, thread, key))
    return row


def pattern(message):
    text = REF.sub(' SR ', message['subject']+' '+message['body'])
    return hashlib.sha256(' '.join(text.lower().split()).encode()).hexdigest()


def replay(data, connected=False, now=None):
    export = data['open_tickets_export']
    snapshot = datetime.fromisoformat(export['exported_at']).astimezone(IST)
    index = defaultdict(list)
    for ticket in export['tickets']:
        index[ticket['ticket']].append({k: ticket.get(k) for k in ('status', 'visit_date', 'slot')})
    rows, groups = [], defaultdict(list)
    for message in sorted(data['inbox'], key=lambda m: datetime.fromisoformat(m['received'])):
        if connected:
            row = check(message, export, snapshot, now)
        else:
            row = classify(message, index, snapshot)
        row['pattern'] = pattern(message)
        rows.append(row)
        groups[row.pop('_group', None) or (row['id'] if connected else row['ticket'] or row['id'])].append(row)
    # Same reference is a review hint only. Never infer shared identity.
    for group in groups.values():
        if len(group) < 2:
            continue
        mixed = any(r["priority"] != "Draft" for r in group)
        for row in group:
            row['related'] = [r['id'] for r in group if r != row]
            if row['priority'] == 'Draft' and (row != group[-1] or mixed):
                row.update(priority='Review', topic='Related mail', draft=None,
                           action='Compare related messages and verify senders before responding.')
    return dict(snapshot=export['exported_at'], messages=rows)


if __name__ == '__main__':
    result = replay(json.loads((ROOT/'client-inbox.json').read_text(encoding='utf8')))
    payload = json.dumps(result, indent=2, ensure_ascii=False)
    (ROOT/'results.json').write_text(payload+'\n', encoding='utf8')
    page = (ROOT/'template.html').read_text(encoding='utf8').replace('__DATA__', payload.replace('<', r'\u003c'))
    (ROOT/'index.html').write_text(page, encoding='utf8')
    rows = result['messages']
    print(f"{len(rows)} messages | {sum(bool(r['draft']) for r in rows)} drafts | 0 sent | Open index.html")
