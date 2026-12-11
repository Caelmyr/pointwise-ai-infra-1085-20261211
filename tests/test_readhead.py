from support import BenchTest


class TestReadhead(BenchTest):
    def setUp(self):
        super().setUp()
        self.proof()

    def test_paired_readout_retains_physical_sums_and_positions(self):
        overview=self.capture(mode='paired',charges=[-1,8,9,0,3,4])
        state=self.do('readout',exposure='panel')
        self.assertEqual(overview['sample_count'],3)
        self.assertEqual(overview['coverage'],[0,6])
        self.assertEqual(state['cells'],[{'start':0,'stop':2,'sum':7},
                                         {'start':2,'stop':4,'sum':9},
                                         {'start':4,'stop':6,'sum':7}])
        self.assertNotIn('charges',state)

    def test_native_readout_retains_negative_raw_scores(self):
        result=self.capture(charges=[4,4,5,-7,5,3])
        data=self.do('readout',exposure='panel')
        self.assertEqual(result['coverage'],[0,6])
        self.assertEqual(data['cells'][3],{'start':3,'stop':4,'sum':-7})
        self.assertEqual(result['sample_count'],6)

    def test_one_physical_exposure_cannot_be_read_in_another_mode(self):
        paired=self.capture(mode='paired')
        self.problem(409,'capture',exposure='panel',certificate='cert',mode='native',charges=[5,5,4,4,9,2])
        self.assertEqual(self.do('readout',exposure='panel')['digest'],paired['digest'])
        self.assertEqual(self.capture(mode='paired'),paired)

    def test_bad_register_width_does_not_consume_exposure(self):
        self.problem(422,'capture',exposure='panel',certificate='cert',mode='paired',charges=[5,5,4,4])
        self.problem(404,'readout',exposure='panel')
        capture=self.capture(mode='paired')
        self.assertEqual(capture['exposure'],'panel')

    def test_readout_inventory_can_filter_by_fixed_mode(self):
        self.capture()
        self.capture(mode='paired',ident='second')
        rows=self.do('readouts',camera='view-A',mode='paired')['exposures']
        self.assertEqual([record['exposure'] for record in rows],['second'])
        self.assertEqual(self.do('material-readouts',material='panel')['seen'],2)

    def test_paged_readout_preserves_absolute_group_boundaries(self):
        self.capture(mode='paired')
        segment=self.do('readout-segment',exposure='panel',first=1,count=1)
        self.assertEqual(segment['coverage'],[2,4])
        self.assertEqual(segment['next_group'],2)
        end=self.do('readout-segment',exposure='panel',first=3,count=1)
        self.assertIsNone(end['next_group'])
        self.assertEqual(end['groups'],[])

    def test_corrupted_cell_geometry_fails_readout_verification(self):
        self.capture(mode='paired')
        frame=self.book['exposures']['panel']
        frame['cells'][1]['start']=3
        result=self.do('verify-readout',exposure='panel')
        self.assertFalse(result['valid'])
        self.assertFalse(result['digest_valid'])
        self.assertEqual(result['gap_start'],2)

    def test_electrical_report_preserves_zero_sign_and_raw_support(self):
        self.capture(mode='paired',charges=[-2,-3,1,-1,9,2])
        report=self.do('electrical-report',exposure='panel')
        self.assertEqual(report['charged_intervals'],{'negative':[[0,2]],'zero':[[2,4]],'positive':[[4,6]]})
        self.assertEqual(report['charge_total'],6)
        self.assertTrue(report['integrity']['digest_valid'])

    def test_readout_capacity_reports_actual_mode_after_consumption(self):
        before=self.do('readout-capacity',certificate='cert',exposure='panel')
        self.assertFalse(before['consumed'])
        self.assertEqual([row['groups'] for row in before['available']],[6,3])
        self.capture(mode='paired')
        after=self.do('readout-capacity',certificate='cert',exposure='panel')
        self.assertEqual(after['available'],[])
        self.assertEqual(after['loaded_mode'],'paired')
        self.assertTrue(after['consumed'])
