from support import BenchTest,camera,lines


class TestDarkroom(BenchTest):
    def setUp(self):
        super().setUp()
        self.do('camera-register',**camera())
        self.open()

    def add(self,*rows):
        return self.do('dark-add',run='dark',lines=list(rows))

    def test_masked_payload_does_not_poison_usable_pixels(self):
        usable=lines()[0]
        obscured={**usable,'source':'guard','masked':True,'samples':['unread',None]}
        status=self.add(usable,obscured)
        self.assertEqual(status['witnesses'],1)
        self.assertEqual(status['by_band']['field'],{'sources':2,'incomplete':1})
        trace=self.do('dark-line',run='dark',frame='shutter',line=0)
        self.assertEqual(next(row['samples'] for row in trace['reports'] if row['masked']),[])

    def test_failed_batch_does_not_add_earlier_valid_record(self):
        a,b=lines()[:2]
        self.add(a)
        inconsistent={**a,'samples':[50,50,50,50]}
        self.problem(409,'dark-add',run='dark',lines=[b,inconsistent])
        self.assertEqual(self.do('dark-status',run='dark')['sources'],1)
        self.problem(404,'dark-line',run='dark',frame=b['frame'],line=b['line'])

    def test_lock_validates_source_order_independently(self):
        all_rows=lines()+lines(band='detail')
        self.add(*all_rows)
        lock=self.do('dark-lock',run='dark')
        same=self.add(*reversed(all_rows))
        self.assertEqual(same['digest'],lock['digest'])
        self.assertTrue(self.do('dark-verify',run='dark')['report_integrity'])

    def test_new_source_cannot_arrive_after_lock(self):
        self.add(*lines())
        first=self.do('dark-lock',run='dark')
        self.problem(409,'dark-add',run='dark',lines=lines(band='detail'))
        self.assertEqual(self.do('dark-status',run='dark'),first)

    def test_width_mismatch_is_rejected_before_state_changes(self):
        invalid={**lines()[0],'samples':[1,2]}
        self.assertIn('4 column',self.problem(422,'dark-add',run='dark',lines=[invalid]))
        self.assertEqual(self.do('dark-status',run='dark')['sources'],0)

    def test_worklist_excludes_masks_resolved_by_an_independent_copy(self):
        one,two=lines()[:2]
        missing={**one,'source':'loss-0','samples':[1,None,1,1]}
        masked={**two,'source':'loss-1','masked':True}
        self.add(one,missing,masked)
        ready=self.do('dark-worklist',run='dark')['bands'][0]
        self.assertEqual(ready['complete_lines'],1)
        self.assertEqual(ready['pending'],[{'frame':'shutter','line':1}])
        self.assertEqual(ready['missing_at_least'],2)

    def test_empty_run_cannot_receive_digest(self):
        self.problem(409,'dark-lock',run='dark')
        state=self.do('dark-status',run='dark')
        self.assertFalse(state['locked'])
        self.assertIsNone(state['digest'])

    def test_dark_run_replay_cannot_move_to_another_fixture(self):
        self.do('camera-register',**camera('r2'))
        self.problem(409,'dark-open',run='dark',camera='view-A',revision='r2',shutter='inserted')
        self.assertEqual(self.do('dark-status',run='dark')['revision'],'r1')

    def test_worklist_flags_conflict_on_the_same_physical_line(self):
        rows=lines()
        extra={**rows[0],'source':'impossible','samples':[5,1,0,1]}
        self.add(*rows,extra)
        observed=self.do('dark-worklist',run='dark')['bands'][0]
        self.assertEqual(observed['complete_lines'],2)
        self.assertEqual(observed['conflicting'],[{'frame':'shutter','line':0}])
        self.assertEqual(observed['missing_at_least'],1)
