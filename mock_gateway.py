"""Fictional HTTP service for exercising identity and freshness checks."""
import json
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from desk import IST


def fixture(now):
    inbox, tickets = [], []
    for i, case in enumerate(['Matched','Wrong account','Unverified','Missing thread','Smoke','Matched follow-up']):
        ref = 'SR-5000'+str(i if i!=5 else 0)
        inbox.append(dict(id='test-'+str(i), subject='Status', body=ref+' status please'+(' smoke' if i==4 else ''),
                          sender_verified=i!=2, verified_customer_id='B' if i==1 else 'A',
                          thread_id=None if i==3 else 'thread-'+ref,
                          received=(now-timedelta(minutes=10-i)).isoformat()))
        if i!=5:
            tickets.append(dict(ticket=ref, customer_id='A',status='scheduled',
                                visit_date=(now.date()+timedelta(days=1)).isoformat(),slot='10:00-13:00'))
    return dict(inbox=inbox,open_tickets_export=dict(exported_at=now.isoformat(),tickets=tickets))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Type','application/json')
        self.end_headers()
        self.wfile.write(json.dumps(fixture(datetime.now(IST))).encode())


if __name__ == '__main__':
    HTTPServer(('127.0.0.1',8765),Handler).serve_forever()
