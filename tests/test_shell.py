from concurrent.futures import ThreadPoolExecutor
from email.message import Message
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase

from columngate.exercises import demo,fuzz
from columngate.shell.actions import decode,run
from columngate.shell.cabinet import FileCabinet
from columngate.shell.server import LIMIT,Service
from columngate.values import Rejection
from support import camera


class TestShell(TestCase):
    def setUp(self):
        directory=TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.location=Path(directory.name,'cabinet.json')
        self.cabinet=FileCabinet(self.location)

    def test_bad_operation_cannot_write_part_of_a_cabinet(self):
        run(self.cabinet,'camera-register',camera())
        before=self.location.read_bytes()
        with self.assertRaises(RuntimeError):
            with self.cabinet.access(True) as book:
                book['cameras'].clear()
                raise RuntimeError('second stage failed')
        self.assertEqual(self.location.read_bytes(),before)
        self.assertEqual(list(self.location.parent.glob('pending-*')),[])

    def test_two_writers_preserve_each_camera_revision(self):
        def enter(index):
            return run(FileCabinet(self.location),'camera-register',camera(f'v{index}'))

        with ThreadPoolExecutor(max_workers=2) as workers:
            outputs=list(workers.map(enter,range(4)))
        self.assertEqual(len({row['digest'] for row in outputs}),4)
        listing=run(self.cabinet,'camera-list',{'camera':'view-A'})
        self.assertEqual([row['name'] for row in listing['revisions']],['v0','v1','v2','v3'])

    def test_malformed_cabinet_data_is_not_silently_reinitialized(self):
        self.location.write_text('{"format":1,"cameras":{}}')
        with self.assertRaises(Rejection) as failure:
            run(self.cabinet,'camera-register',camera())
        self.assertEqual(failure.exception.status,500)
        self.assertIn('dark_runs',str(failure.exception))
        self.assertEqual(self.location.read_text(),'{"format":1,"cameras":{}}')

    def test_cold_cli_reads_previous_revision(self):
        initial=run(self.cabinet,'camera-register',camera())
        env={**os.environ,'PYTHONPATH':str(Path(__file__).resolve().parents[1]/'src')}
        args=[sys.executable,'-B','-m','columngate','--cabinet',str(self.location),'op','camera','-']
        proc=subprocess.run(args,text=True,input='{"camera":"view-A","revision":"r1"}',
                            capture_output=True,env=env,check=True)
        self.assertEqual(json.loads(proc.stdout),initial)

    def test_decoder_rejects_duplicate_fields_and_nonfinite_values(self):
        invalid=(b'{"mode":"native","mode":"paired"}',b'{"charge":NaN}',b'{"x":Infinity}',b'[]',b'\xff')
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(Rejection) as failure:
                decode(value)
            self.assertEqual(failure.exception.status,400)

    def handler(self,payload,**input_headers):
        handler=Service.__new__(Service)
        handler.headers=Message()
        for label,value in input_headers.items():
            handler.headers[label.replace('_','-')]=str(value)
        handler.rfile=BytesIO(payload)
        return handler

    def test_http_requires_complete_body_before_deserialization(self):
        handler=self.handler(b'{"camera":"x"}',Content_Type='application/json',Content_Length=14)
        self.assertEqual(handler.body(),{'camera':'x'})
        truncated=self.handler(b'{"camera":"x"}',Content_Type='application/json',Content_Length=22)
        with self.assertRaisesRegex(Rejection,'truncated'):
            truncated.body()

    def test_http_rejects_oversize_and_ambiguous_length(self):
        large=self.handler(b'',Content_Type='application/json',Content_Length=LIMIT+10)
        with self.assertRaises(Rejection) as oversized:
            large.body()
        self.assertEqual(oversized.exception.status,413)
        self.assertEqual(large.rfile.tell(),0)
        both=self.handler(b'',Content_Type='application/json',Content_Length=0)
        both.headers['Content-Length']='0'
        with self.assertRaisesRegex(Rejection,'exactly one'):
            both.body()

    def test_seeded_fragment_replay_reuses_the_real_archive(self):
        replay=fuzz(3,113)
        self.assertEqual(replay,fuzz(3,113))
        self.assertTrue(replay['matched'])
        self.assertGreater(replay['largest_fragment_count'],1)

    def test_demo_uses_native_readout_and_actual_receiver(self):
        result=demo()
        self.assertEqual(result['intake']['station'],'fixture-2')
        self.assertEqual(result['intake']['kind'],'edge')
        self.assertTrue(result['verified']['verified'])
        self.assertEqual(result['intake']['cells'][0],{'start':6,'stop':7,'sum':7})
