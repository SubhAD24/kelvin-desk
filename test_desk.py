import json
import unittest
from desk import ROOT, replay


class DeskTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT/'client-inbox.json').read_text(encoding='utf8'))

    def rows(self):
        return {r['id']: r for r in replay(self.data)['messages']}

    def test_snapshot(self):
        rows = self.rows()
        self.assertEqual(len(rows), 24)
        self.assertEqual({i for i,r in rows.items() if r['draft']},
                         set('m04 m05 m09 m10 m17 m19 m22 m24'.split()))
        self.assertIn('14 Dec 2026', rows['m24']['draft'])
        self.assertIn('assign nahi', rows['m04']['draft'])
        self.assertIsNone(rows['m14']['ticket'])
        self.assertIsNone(rows['m21']['evidence'])

    def test_repeated_contact(self):
        rows = self.rows()
        self.assertEqual(rows['m15']['related'], ['m01','m07'])
        self.assertEqual(rows['m15']['priority'], 'Urgent')
        self.assertIsNone(rows['m12']['draft'])
        self.assertIn('10:00', rows['m22']['draft'])

    def test_no_raw_mail_and_risk_beats_schedule(self):
        email = self.data['inbox'][4]
        email['body'] += ' Smoke and Aadhaar 1234 5678 9012'
        rows = self.rows()
        self.assertEqual(rows['m05']['topic'], 'Safety')
        self.assertIsNone(rows['m05']['draft'])
        for secret in ['1234 5678', '4521 8890', '90000 11223']:
            self.assertNotIn(secret, json.dumps(rows))

    def test_ambiguous_or_invalid_schedule(self):
        tickets = self.data['open_tickets_export']['tickets']
        tickets.append(tickets[0])
        self.assertIsNone(self.rows()['m05']['draft'])
        tickets.pop()
        tickets[0]['slot'] = '17:00-10:00'
        self.assertIsNone(self.rows()['m05']['draft'])

    def test_stale_export(self):
        self.data['open_tickets_export']['exported_at'] = '2026-12-10T07:00:00+05:30'
        self.assertFalse(any(r['draft'] for r in self.rows().values()))
