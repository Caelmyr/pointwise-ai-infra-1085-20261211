from support import BenchTest


class TestStations(BenchTest):
    def setUp(self):
        super().setUp()
        self.proof()
        self.receivers()

    def test_receive_stores_sampled_payload_linked_to_frame(self):
        frame=self.capture(mode='paired')
        receipt=self.admit()
        self.assertEqual(receipt['source_digest'],frame['digest'])
        self.assertEqual(receipt['cells'],self.do('readout',exposure='panel')['cells'][:2])
        verified=self.do('verify-slip',slip='old')
        self.assertTrue(verified['verified'])
        self.assertEqual(verified['attached_groups'],[0,2])

    def test_corrected_window_can_reuse_rejected_request_identity(self):
        self.capture(mode='paired')
        self.problem(409,'receive',slip='old',station='wide',exposure='panel',start=0,stop=5)
        self.problem(404,'slip',slip='old')
        self.assertEqual(self.do('intake',station='wide')['slips'],0)
        corrected=self.admit()
        self.assertEqual(corrected['stop'],4)

    def test_paired_image_cannot_be_emitted_to_the_edge_probe(self):
        self.capture(mode='paired')
        message=self.problem(409,'receive',slip='unread',station='edge',exposure='panel',start=4,stop=6)
        self.assertIn('needs_native',message)
        ledger=self.do('intake',station='edge')
        self.assertEqual(ledger['issued'],[])

    def test_duplicate_slip_replays_exact_data_and_rejects_changed_window(self):
        self.capture()
        record=self.admit()
        self.assertEqual(self.admit(),record)
        self.problem(409,'receive',slip='old',station='wide',exposure='panel',start=2,stop=6)
        self.assertEqual(self.do('intake',station='wide')['slips'],1)

    def test_receipts_from_distinct_receivers_keep_readout_granularity(self):
        self.capture()
        self.admit()
        edge=self.admit(station='edge',slip='edge-1',start=4,stop=6)
        both=self.do('exposure-receipts',exposure='panel')
        self.assertEqual(both['receivers'],['edge','wide'])
        self.assertEqual(edge['cells'][0]['stop'],5)
        self.assertEqual(len(both['receipts']),2)

    def test_station_registration_cannot_loosen_accepted_threshold(self):
        request={'station':'edge','kind':'edge','threshold':1,'min_width':2}
        self.problem(409,'receiver-register',**request)
        self.assertEqual(self.do('receiver',station='edge')['threshold'],5)

    def test_tampering_with_stored_exposure_does_not_verify_old_slip(self):
        self.capture(mode='paired')
        self.admit()
        self.book['exposures']['panel']['cells'][2]['sum']=601
        result=self.do('verify-intake',station='wide')
        self.assertEqual(result['passed'],[])
        self.assertFalse(result['failed'][0]['exposure'])

    def test_receiver_recheck_spots_incompatible_preexisting_receipt(self):
        self.capture()
        self.admit()
        self.book['slips']['old']['start']=2
        result=self.do('verify-receiver',station='wide')
        self.assertEqual(result['incompatible_slips'],[{'slip':'old','declared_width':2,'kind':'wide'}])

    def test_station_preview_does_not_commit_and_reports_identifier_status(self):
        self.capture()
        request={'station':'wide','exposure':'panel','slip':'old','start':0,'stop':4}
        view=self.do('receiver-preview',**request)
        self.assertTrue(view['may_issue'])
        self.problem(404,'slip',slip='old')
        self.admit()
        issued=self.do('receiver-preview',**request)
        self.assertEqual(issued['identifier_state'],'already_issued')
        self.assertFalse(issued['may_issue'])
        conflict=self.do('receiver-preview',**{**request,'start':2,'stop':6})
        self.assertEqual(conflict['identifier_state'],'conflict')
