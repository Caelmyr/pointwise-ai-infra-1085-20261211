from support import BenchTest,lines


class TestFootprint(BenchTest):
    def setUp(self):
        super().setUp()
        self.proof()

    def test_paired_acceptance_at_signal_threshold(self):
        self.capture(mode='paired',charges=[2,6,7,1,3,4])
        assessment=self.evaluate()
        self.assertTrue(assessment['eligible'])
        self.assertEqual([cell['sum'] for cell in assessment['cells']],[8,8])
        self.assertEqual(assessment['signal_check']['offending'],[])

    def test_no_rounding_of_negative_margin_in_wide_window(self):
        self.capture(mode='paired',charges=[2,5,7,1,9,2])
        assessment=self.evaluate()
        self.assertFalse(assessment['eligible'])
        self.assertEqual(assessment['signal_check']['offending'],[[0,2]])

    def test_edge_requires_native_readout_and_does_not_decode_sums(self):
        self.capture(mode='paired')
        result=self.evaluate(start=4,stop=6,kind='edge',threshold=5)
        self.assertEqual(result['reason'],'needs_native')
        self.assertFalse(result['eligible'])
        self.assertEqual(result['cells'],[])

    def test_edge_compares_physical_left_before_right(self):
        self.capture(charges=[5,5,5,5,2,9])
        result=self.evaluate(start=4,stop=6,kind='edge',threshold=5)
        self.assertEqual(result['signal_check']['difference'],-7)
        self.assertFalse(result['eligible'])

    def test_a_crop_cannot_gain_columns_beyond_sensor(self):
        self.capture(mode='paired')
        self.problem(422,'evaluate',exposure='panel',start=2,stop=8,kind='wide',threshold=4)
        proof=self.do('verify-readout',exposure='panel')
        self.assertTrue(proof['valid'])

    def test_unknown_band_gate_applies_after_fixture_lookup(self):
        self.proof(lines(),name='bad-detail',code='new')
        self.do('capture',exposure='unseen',certificate='new',mode='native',charges=[5,5,4,4,10,2])
        result=self.evaluate(start=4,stop=6,kind='edge',threshold=6,exposure='unseen')
        self.assertEqual(result['reason'],'unclean_columns')
        self.assertEqual(result['band_clearance'],[{'band':'detail','grade':'unknown','eligible':False}])

    def test_compare_reports_true_read_groups_on_shared_frame(self):
        self.capture(mode='paired')
        base={'exposure':'panel','kind':'wide','threshold':2}
        first={**base,'start':0,'stop':4}
        second={**base,'start':2,'stop':6}
        result=self.do('compare-windows',reference=first,candidate=second)
        self.assertEqual(result['shared_read_groups'],[[2,4]])
        self.assertEqual(result['new_read_groups'],[[4,6]])
        self.assertEqual(result['omitted_read_groups'],[[0,2]])

    def test_report_exposes_exact_integer_headroom_from_observed_groups(self):
        self.capture(mode='paired',charges=[1,6,3,5,9,2])
        request={'exposure':'panel','start':0,'stop':4,'kind':'wide','threshold':4}
        summary=self.do('window-limits',**request)
        measurements=self.do('measure-window',**request)
        self.assertEqual(summary['highest_integer_limit'],3)
        self.assertEqual([item['above_required'] for item in measurements['measurements']],[-1,0])

    def test_reassigned_certificate_digest_cannot_authorize_existing_readout(self):
        self.capture(mode='paired')
        changed=self.book['certificates']['cert']
        changed['digest']='unbound-revision'
        reason=self.problem(409,'evaluate',exposure='panel',kind='wide',start=0,stop=4,threshold=0)
        self.assertIn('binding',reason)
        self.assertTrue(self.do('verify-readout',exposure='panel')['digest_valid'])
