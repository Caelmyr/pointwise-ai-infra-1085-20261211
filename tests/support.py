"""Small fixtures shared by the bench's unit tests."""

from unittest import TestCase

from columngate.exercises import perform
from columngate.shell.cabinet import blank_book
from columngate.values import Rejection


def camera(revision='r1', identifier='view-A'):
    return {'camera':identifier,'revision':revision,'mount':'slide','width':6,'bands':[
        {'band':'field','start':0,'stop':4,'min_rows':3},
        {'band':'detail','start':4,'stop':6,'min_rows':3},
    ]}


def lines(count=3, band='field', frame='shutter', first=0):
    width=4 if band=='field' else 2
    return [{'source':f'{frame}-{band}-{index}', 'frame':frame, 'line':index, 'band':band,
             'samples':[index+(column%2) for column in range(width)]}
            for index in range(first,first+count)]


class BenchTest(TestCase):
    def setUp(self):
        self.book=blank_book()

    def do(self, action, **payload):
        return perform(self.book,action,payload)

    def problem(self, status, action, **payload):
        with self.assertRaises(Rejection) as denied:
            self.do(action,**payload)
        self.assertEqual(denied.exception.status,status)
        return str(denied.exception)

    def open(self, name='dark', rev='r1', scope='view-A'):
        return self.do('dark-open',run=name,camera=scope,revision=rev,shutter='inserted')

    def proof(self, active=None, name='dark', code='cert', rev='r1'):
        self.do('camera-register',**camera(rev))
        self.open(name,rev=rev)
        self.do('dark-add',run=name,lines=lines()+lines(band='detail') if active is None else active)
        self.do('dark-lock',run=name)
        return self.do('certify',certificate=code,run=name)

    def capture(self, mode='native', charges=None, ident='panel'):
        return self.do('capture',exposure=ident,certificate='cert',mode=mode,
                       charges=[5,5,4,4,9,2] if charges is None else charges)

    def receivers(self):
        self.do('receiver-register',station='wide',kind='wide',threshold=4,min_width=4)
        self.do('receiver-register',station='edge',kind='edge',threshold=5,min_width=2)

    def admit(self, station='wide', slip='old', start=0, stop=4, exposure='panel'):
        return self.do('receive',slip=slip,station=station,exposure=exposure,start=start,stop=stop)

    def evaluate(self, start=0, stop=4, kind='wide', threshold=4, exposure='panel'):
        return self.do('evaluate',exposure=exposure,start=start,stop=stop,kind=kind,threshold=threshold)
