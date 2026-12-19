from datetime import datetime, timedelta
import unittest
from desk import IST, replay
from mock_gateway import fixture
from pilot import apply_feedback, report


class Pilot(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026,12,11,12,tzinfo=IST)
        self.data = fixture(self.now)

    def test_ownership_and_thread(self):
        rows = replay(self.data, True, self.now)['messages']
        for i in (1,2,3):
            self.assertIsNone(rows[i]['draft'])
            self.assertIsNone(rows[i]['evidence'])
        self.assertEqual(rows[4]['priority'],'Urgent')
        self.assertEqual(rows[5]['related'],['test-0'])
        self.assertTrue(rows[5]['draft'])

    def test_old_and_future_snapshots(self):
        for minutes in (-1,6):
            rows = replay(self.data, True, self.now+timedelta(minutes=minutes))['messages']
            self.assertFalse(any(r['draft'] or r['evidence'] for r in rows))

    def test_feedback_only_raises_priority(self):
        result = replay(self.data, True, self.now)
        rows = result['messages']
        apply_feedback(result,[dict(pattern=rows[5]['pattern'],actual='Urgent'),
                                         dict(pattern=rows[4]['pattern'],actual='Draft')])
        self.assertIsNone(rows[5]['draft'])
        self.assertEqual(rows[4]['priority'],'Urgent')

    def test_seven_days(self):
        events = [dict(id=str(i),day=(self.now.date()+timedelta(days=i)).isoformat(),
                       predicted='Review',actual='Urgent' if i==6 else 'Review',
                       baseline=25,assisted=30) for i in range(8)]
        result = report(events,self.now.date())
        self.assertEqual(result['reviewed'],7)
        self.assertEqual(result['missed_urgent'],['6'])
        self.assertEqual(result['seconds_saved'],-35)
        self.assertIsNone(report([],self.now.date())['route_agreement_pct'])

    def test_synthetic_week(self):
        for day in range(7):
            now = self.now + timedelta(days=day)
            data = fixture(now)
            data['inbox'],data['open_tickets_export']['tickets'] = [],[]
            for i in range(300):
                ref = 'SR-'+str(60000+i)
                phrase, expected = [
                    ('status please','Draft'),('kab hoga','Draft'),('smoke in socket','Urgent'),
                    ('please cancel','Review'),('Aadhaar attached','Urgent'),('money back','Review'),
                    ('रिपेयर कब होगा','Review'),('burning and refund','Urgent'),
                    ('status','Review'),('status please','Review')][i%10]
                data['inbox'].append(dict(id=str(i),subject='',body=ref+' '+phrase,
                    received=now.isoformat(),thread_id=str(i),sender_verified=True,
                    verified_customer_id='wrong' if i%10==8 else 'A'))
                data['open_tickets_export']['tickets'].append(dict(ticket=ref,customer_id='A',
                    status='scheduled',slot='invalid' if i%10==9 else '12:00-14:00',
                    visit_date=(now.date()+timedelta(days=1)).isoformat()))
                data['inbox'][-1]['expected']=expected
            rows = replay(data,True,now)['messages']
            self.assertEqual([r['priority'] for r in rows],[m['expected'] for m in data['inbox']])
