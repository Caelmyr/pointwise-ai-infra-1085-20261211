"""Fixed parity stripes, automatic readout choice, and physical group alignment."""

from columngate.exercises import perform
from columngate.shell.cabinet import blank_book

from support import BenchTest


WIDE=4
THIN=2
STRIPE=7500


def six_camera(revision='r1', identifier='cell-six'):
    return {'camera':identifier,'revision':revision,'mount':'bench','width':6,'bands':[
        {'band':'wide','start':0,'stop':4,'min_rows':4,'stripe_bps':STRIPE},
        {'band':'fine','start':4,'stop':6,'min_rows':4,'stripe_bps':STRIPE},
    ]}


def dark_run(book, name, wide_rows, detail_rows, camera_id='cell-six', revision='r1', freeze=True):
    call=lambda action,**payload: perform(book,action,payload)
    if camera_id not in book['cameras'] or revision not in book['cameras'][camera_id]:
        call('camera-register',**six_camera(revision,camera_id))
    call('dark-open',run=name,camera=camera_id,revision=revision,shutter='closed')
    lines=[]
    for index,samples in enumerate(wide_rows):
        lines.append({'source':f'{name}-wide-{index}','frame':f'frame-{index}','line':index,
                      'band':'wide','samples':samples})
    for index,samples in enumerate(detail_rows):
        lines.append({'source':f'{name}-fine-{index}','frame':f'frame-{index}','line':index,
                      'band':'fine','samples':samples})
    call('dark-add',run=name,lines=lines)
    if freeze:
        call('dark-lock',run=name)
    return book


def certify(book, name, code):
    return perform(book,'certify',{'run':name,'certificate':code})


FIXED_WIDE=[[-3,3,-3,3]]*4
FLIPPED_WIDE=[[-3,3,-3,3],[3,-3,3,-3],[-3,3,-3,3],[3,-3,3,-3]]
DETAIL=[[-2,2],[2,-2],[-2,2],[2,-2]]


class TestStripeDiagnosis(BenchTest):
    def test_old_range_report_called_both_runs_clean(self):
        # Both runs have identical per-line minima and maxima.
        for rows in (FIXED_WIDE,FLIPPED_WIDE):
            self.assertEqual([(min(row),max(row)) for row in rows],[(-3,3)]*4)

    def test_only_fixed_orientation_band_is_confirmed(self):
        first=dark_run(blank_book(),'fixed',FIXED_WIDE,DETAIL)
        fixed=certify(first,'fixed',"proof-fixed")['bands']['wide']
        self.assertEqual(fixed['grade'],'stripe')
        self.assertEqual(fixed['stripe_intensity_bps'],10000)
        self.assertEqual(fixed['stripe_orientation'],'odd')

        second=dark_run(blank_book(),'flip',FLIPPED_WIDE,DETAIL)
        flipped=certify(second,'flip','proof-flip')['bands']['wide']
        self.assertEqual(flipped['grade'],'clean')
        self.assertEqual(flipped['stripe_intensity_bps'],0)
        self.assertIsNone(flipped['stripe_orientation'])
        self.assertEqual(sorted(row['low'] for row in flipped['ranges']),[-3]*4)

    def test_whole_band_reversal_keeps_intensity_and_swaps_orientation(self):
        book=dark_run(blank_book(),'fixed',FIXED_WIDE,DETAIL)
        base=certify(book,'fixed','before')['bands']['wide']
        for row in book['dark_runs']['fixed']['lines'].values():
            if row['band']=='wide':
                row['samples']=[-value for value in row['samples']]
        book['dark_runs']['fixed']['locked']=False
        book['dark_runs']['fixed']['digest']=None
        perform(book,'dark-lock',{'run':'fixed'})
        after=certify(book,'fixed','after')['bands']['wide']
        self.assertEqual(after['stripe_intensity_bps'],base['stripe_intensity_bps'])
        self.assertEqual(base['stripe_orientation'],'odd')
        self.assertEqual(after['stripe_orientation'],'even')

    def test_row_zero_offsets_and_positive_gain_do_not_change_verdict(self):
        rows=[[-3,3,-3,3],[7,13,7,13],[97,103,97,103],[2,8,2,8]]
        book=dark_run(blank_book(),'shift',rows,DETAIL)
        result=certify(book,'shift','shift-proof')['bands']['wide']
        self.assertEqual(result['grade'],'stripe')
        self.assertEqual(result['stripe_intensity_bps'],10000)
        scaled=[[7*value+40 for value in row] for row in FIXED_WIDE]
        other=dark_run(blank_book(),'gain',scaled,DETAIL)
        gained=certify(other,'gain','gain-proof')['bands']['wide']
        self.assertEqual(gained['stripe_intensity_bps'],10000)
        self.assertEqual(gained['stripe_orientation'],'odd')

    def test_flat_line_has_no_decidable_variation(self):
        book=dark_run(blank_book(),'flat',[[4,4,4,4]]*4,[[0,0]]*4)
        band=certify(book,'flat','flat-proof')['bands']['wide']
        self.assertIsNone(band['stripe_intensity_bps'])
        self.assertIsNone(band['stripe_orientation'])
        self.assertEqual(band['grade'],'unknown')
        self.assertEqual(band['support'],4)

    def test_min_rows_counts_only_valid_independent_lines(self):
        rows=FIXED_WIDE[:3]
        copy={'source':'copy','frame':'frame-0','line':0,'band':'wide','samples':[-3,3,-3,3]}
        book=dark_run(blank_book(),'short',rows,DETAIL,freeze=False)
        perform(book,'dark-add',{'run':'short','lines':[copy]})
        perform(book,'dark-lock',{'run':'short'})
        band=certify(book,'short','short-proof')['bands']['wide']
        self.assertEqual(band['support'],3)
        self.assertEqual(band['copies'],1)
        self.assertEqual(band['grade'],'unknown')
        self.assertEqual(band['stripe_intensity_bps'],10000)

    def test_masked_and_conflicting_rows_are_not_support(self):
        book=blank_book()
        perform(book,'camera-register',six_camera())
        perform(book,'dark-open',{'run':'mix','camera':'cell-six','revision':'r1','shutter':'closed'})
        rows=[{'source':f'row-{i}','frame':f'f{i}','line':i,'band':'wide','samples':row}
              for i,row in enumerate(FIXED_WIDE)]
        rows.append({'source':'mask','frame':'f9','line':9,'band':'wide','masked':True,'samples':[]})
        rows.append({'source':'clash','frame':'f0','line':0,'band':'wide','samples':[3,-3,3,-3]})
        perform(book,'dark-add',{'run':'mix','lines':rows})
        perform(book,'dark-lock',{'run':'mix'})
        band=certify(book,'mix','mix-proof')['bands']['wide']
        self.assertEqual(band['support'],3)
        self.assertEqual(band['grade'],'unknown')
        reasons=sorted(item['reason'] for item in band['ignored'])
        self.assertEqual(reasons,['conflicting_physical_line','conflicting_physical_line',
                                  'masked_or_incomplete'])

    def test_report_replay_order_and_batches_do_not_change_verdict(self):
        lines=[]
        for index,row in enumerate(FIXED_WIDE):
            lines.append({'source':f'r{index}','frame':f'f{index}','line':index,'band':'wide','samples':row})
        for index,row in enumerate(DETAIL):
            lines.append({'source':f'd{index}','frame':f'f{index}','line':index,'band':'fine','samples':row})
        reference=blank_book()
        perform(reference,'camera-register',six_camera())
        perform(reference,'dark-open',{'run':'r','camera':'cell-six','revision':'r1','shutter':'s'})
        perform(reference,'dark-add',{'run':'r','lines':lines})
        perform(reference,'dark-lock',{'run':'r'})
        first=certify(reference,'r','c')

        mixed=lines+[lines[0],lines[5]]
        mixed.reverse()
        shuffled=blank_book()
        perform(shuffled,'camera-register',six_camera())
        perform(shuffled,'dark-open',{'run':'r','camera':'cell-six','revision':'r1','shutter':'s'})
        for chunk in (mixed[:3],mixed[3:7],mixed[7:]):
            perform(shuffled,'dark-add',{'run':'r','lines':chunk})
        perform(shuffled,'dark-lock',{'run':'r'})
        second=certify(shuffled,'r','c')
        self.assertEqual(first['digest'],second['digest'])
        self.assertEqual(second['bands']['wide']['stripe_orientation'],'odd')


class TestAutomaticReadout(BenchTest):
    def setUp(self):
        super().setUp()
        dark_run(self.book,'fixed',FIXED_WIDE,DETAIL)
        self.proof=certify(self.book,'fixed','proof-fixed')
        self.do('receiver-register',station='wide',kind='wide',threshold=4,min_width=4)
        self.do('receiver-register',station='edge',kind='edge',threshold=6,min_width=2)

    def test_stripe_band_is_never_served_by_native_readout(self):
        review=self.do('capture-review',exposure='ticket-1',certificate='proof-fixed',
                       kind='wide',start=0,stop=4)
        self.assertEqual(review['selected_mode'],'paired')
        self.assertEqual(review['state'],'available')
        self.assertTrue(review['may_capture'])
        edge=self.do('capture-review',exposure='ticket-1',certificate='proof-fixed',
                     kind='edge',start=4,stop=6)
        self.assertEqual(edge['selected_mode'],'native')
        self.assertEqual(edge['bands'],['fine'])

    def test_application_locks_one_mode_and_reads_once(self):
        shot=self.do('capture',exposure='ticket-1',certificate='proof-fixed',
                     charges=[1,7,1,7,7,-1],kind='wide',start=0,stop=4)
        self.assertEqual(shot['mode'],'paired')
        self.assertEqual(shot['selection']['mode'],'paired')
        self.assertEqual(shot['sample_count'],3)
        self.assertEqual(shot['coverage'],[0,6])
        # A manual request may not override the locked automatic decision.
        self.problem(409,'capture',exposure='ticket-1',certificate='proof-fixed',
                     mode='native',charges=[1,7,1,7,7,-1])

    def test_paired_strategy_keeps_the_real_wide_intake(self):
        self.do('capture',exposure='ticket-1',certificate='proof-fixed',
                charges=[1,7,1,7,7,-1],kind='wide',start=0,stop=4)
        receipt=self.do('receive',slip='wide-1',station='wide',exposure='ticket-1',
                        start=0,stop=4)
        self.assertEqual([cell['sum'] for cell in receipt['cells']],[8,8])
        self.assertEqual(receipt['readout_mode'],'paired')
        self.assertTrue(self.do('verify-slip',slip='wide-1')['verified'])
        message=self.problem(409,'receive',slip='edge-1',station='edge',exposure='ticket-1',
                             start=4,stop=6)
        self.assertIn('needs_native',message)
        self.problem(404,'slip',slip='edge-1')

    def test_manual_native_strategy_keeps_the_real_edge_intake(self):
        self.do('capture',exposure='edge-1',certificate='proof-fixed',mode='native',
                charges=[5,5,5,5,7,1])
        receipt=self.do('receive',slip='edge-slip',station='edge',exposure='edge-1',
                        start=4,stop=6)
        self.assertEqual(receipt['cells'],[{'start':4,'stop':5,'sum':7},
                                           {'start':5,'stop':6,'sum':1}])
        self.assertEqual(receipt['signal_check']['difference'],6)
        # The stripe band is not armed for native intake, so it stays out.
        message=self.problem(409,'receive',slip='wide-slip',station='wide',exposure='edge-1',
                             start=0,stop=4)
        self.assertIn('unclean_columns',message)
        self.assertFalse(self.do('evaluate',exposure='edge-1',kind='wide',
                                 start=0,stop=4,threshold=4)['eligible'])

    def test_refused_automatic_selection_consumes_nothing(self):
        self.do('capture',exposure='edge-ticket',certificate='proof-fixed',mode='native',
                charges=[5,5,5,5,7,1])
        self.problem(409,'capture',exposure='edge-ticket',certificate='proof-fixed',
                     charges=[1,7,1,7,7,-1],kind='wide',start=0,stop=4)
        shot=self.do('readout',exposure='edge-ticket')
        self.assertEqual(shot['mode'],'native')


class TestPhysicalAlignment(BenchTest):
    def setUp(self):
        super().setUp()
        dark_run(self.book,'fixed',FIXED_WIDE,DETAIL)
        certify(self.book,'fixed','proof-fixed')
        self.do('receiver-register',station='wide',kind='wide',threshold=4,min_width=4)
        self.do('receiver-register',station='narrow-wide',kind='wide',threshold=4,min_width=2)

    def test_odd_window_has_no_physical_pairs_to_burn(self):
        receipt=self.do('capture',exposure='ticket-1',certificate='proof-fixed',mode='paired',
                        charges=[1,7,1,7,7,-1])
        message=self.problem(409,'receive',slip='odd',station='wide',exposure='ticket-1',
                             start=1,stop=5)
        self.assertIn('unaligned',message)
        self.problem(404,'slip',slip='odd')
        corrected=self.do('receive',slip='odd',station='wide',exposure='ticket-1',
                          start=0,stop=4)
        self.assertEqual([cell['start'] for cell in corrected['cells']],[0,2])
        self.assertTrue(self.do('verify-slip',slip='odd')['verified'])

    def test_partial_group_cannot_be_relabelled_or_shifted(self):
        self.do('capture',exposure='ticket-2',certificate='proof-fixed',mode='paired',
                charges=[1,7,1,7,7,-1])
        for start,stop in ((0,3),(2,4),(1,3)):
            with self.subTest(start=start,stop=stop):
                self.problem(409,'receive',slip=f'bad-{start}',station='wide',
                             exposure='ticket-2',start=start,stop=stop)
        self.assertEqual(self.do('intake',station='wide')['slips'],0)

    def test_rejected_slip_identity_is_reusable_after_alignment(self):
        self.do('capture',exposure='ticket-3',certificate='proof-fixed',mode='paired',
                charges=[1,7,1,7,7,-1])
        self.problem(409,'receive',slip='same',station='wide',exposure='ticket-3',
                     start=1,stop=5)
        issued=self.do('receive',slip='same',station='wide',exposure='ticket-3',
                       start=0,stop=4)
        self.assertEqual(issued['slip'],'same')
        self.assertTrue(self.do('verify-slip',slip='same')['verified'])

    def test_unknown_band_cannot_enter_a_confirmed_scope(self):
        self.do('camera-register',**six_camera('r2'))
        self.do('dark-open',run='sparse',camera='cell-six',revision='r2',shutter='closed')
        self.do('dark-add',run='sparse',lines=[
            {'source':f'w{i}','frame':f'f{i}','line':i,'band':'wide','samples':[-3,3,-3,3]}
            for i in range(4)])
        self.do('dark-lock',run='sparse')
        certify(self.book,'sparse','sparse-proof')
        review=self.book['certificates']['sparse-proof']['bands']['fine']
        self.assertEqual(review['grade'],'unknown')
        self.do('capture',exposure='unknown-ticket',certificate='sparse-proof',mode='native',
                charges=[1,7,1,7,7,-1])
        message=self.problem(409,'receive',slip='unknown',station='narrow-wide',
                             exposure='unknown-ticket',start=4,stop=6)
        self.assertIn('unclean_columns',message)
        self.problem(404,'slip',slip='unknown')


class TestColdProcessReceipts(BenchTest):
    def test_auto_selection_and_recovered_window_survive_a_new_process(self):
        import json,os,subprocess,sys
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from columngate.shell.actions import run
        from columngate.shell.cabinet import FileCabinet

        directory=TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        location=Path(directory.name,'cabinet.json')
        book=run(FileCabinet(location),'camera-register',six_camera())
        dark_run(blank_book(),'fixed',FIXED_WIDE,DETAIL)  # shape check only
        run(FileCabinet(location),'dark-open',
            {'run':'fixed','camera':'cell-six','revision':'r1','shutter':'closed'})
        rows=[{'source':f'r{i}','frame':f'f{i}','line':i,'band':'wide','samples':row}
              for i,row in enumerate(FIXED_WIDE)]
        rows+=[{'source':f'd{i}','frame':f'd{i}','line':i,'band':'fine','samples':row}
               for i,row in enumerate(DETAIL)]
        run(FileCabinet(location),'dark-add',{'run':'fixed','lines':rows})
        run(FileCabinet(location),'dark-lock',{'run':'fixed'})
        run(FileCabinet(location),'certify',{'run':'fixed','certificate':'proof-fixed'})
        run(FileCabinet(location),'receiver-register',
            {'station':'wide','kind':'wide','threshold':4,'min_width':4})

        env={**os.environ,'PYTHONPATH':str(Path(__file__).resolve().parents[1]/'src')}
        def cli(action,request):
            args=[sys.executable,'-B','-m','columngate','--cabinet',str(location),'op',action,'-']
            done=subprocess.run(args,text=True,input=json.dumps(request),capture_output=True,env=env)
            if done.returncode:
                return {'error':json.loads(done.stderr)['error']}
            return json.loads(done.stdout)

        shot=cli('capture',{'exposure':'ticket-1','certificate':'proof-fixed',
                            'charges':[1,7,1,7,7,-1],'kind':'wide','start':0,'stop':4})
        self.assertEqual(shot['mode'],'paired')
        self.assertEqual(shot['selection']['reason'],'paired_suppresses_confirmed_stripe')

        refused=cli('receive',{'slip':'odd','station':'wide','exposure':'ticket-1',
                               'start':1,'stop':5})
        self.assertIn('unaligned',refused['error'])
        missing=cli('slip',{'slip':'odd'})
        self.assertEqual(missing['error'],'no slip odd')

        issued=cli('receive',{'slip':'odd','station':'wide','exposure':'ticket-1',
                              'start':0,'stop':4})
        self.assertEqual([cell['start'] for cell in issued['cells']],[0,2])
        proof=cli('verify-slip',{'slip':'odd'})
        self.assertTrue(proof['verified'])
        self.assertEqual(proof['attached_groups'],[0,2])
