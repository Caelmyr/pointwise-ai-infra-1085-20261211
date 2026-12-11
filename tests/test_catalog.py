from support import BenchTest,camera


class TestCatalog(BenchTest):
    def test_registration_orders_bands_and_replays_same_digest(self):
        first=self.do('camera-register',**camera())
        reorder=camera()
        reorder['bands'].reverse()
        second=self.do('camera-register',**reorder)
        self.assertEqual(first,second)
        self.assertEqual(len(self.do('camera-list',camera='view-A')['revisions']),1)

    def test_revision_immutability_protects_region_bounds(self):
        self.do('camera-register',**camera())
        changed=camera()
        changed['bands'][0]['min_rows']=5
        self.problem(409,'camera-register',**changed)
        actual=self.do('camera',camera='view-A',revision='r1')
        self.assertEqual(actual['bands'][0]['min_rows'],3)

    def test_no_gap_may_be_claimed_on_sensor(self):
        broken=camera()
        broken['bands'][1]['start']=5
        self.problem(422,'camera-register',**broken)
        self.assertEqual(self.do('camera-list',camera='view-A')['revisions'],[])

    def test_factory_column_pair_cannot_straddle_band_edge(self):
        broken=camera()
        broken['bands'][0]['stop']=3
        broken['bands'][1]['start']=3
        message=self.problem(422,'camera-register',**broken)
        self.assertIn('factory column pair',message)

    def test_fixture_delta_identifies_added_removed_and_changed_bands(self):
        self.do('camera-register',**camera())
        new=camera('r2')
        new['bands'][0]['min_rows']=8
        new['bands'][1]['band']='new-edge'
        self.do('camera-register',**new)
        delta=self.do('camera-diff',camera='view-A',previous='r1',current='r2')
        self.assertEqual(delta['new_bands'],['new-edge'])
        self.assertEqual(delta['retired_bands'],['detail'])
        self.assertEqual(delta['altered_bands'],[{'band':'field','changes':{'min_rows':[3,8]}}])

    def test_column_lookup_pins_detector_origin_and_band(self):
        self.do('camera-register',**camera())
        mapped=self.do('column-lookup',camera='view-A',revision='r1',columns=[1,2,1,5])['columns']
        self.assertEqual([row['factory_pair'] for row in mapped],[[0,2],[2,4],[4,6]])
        self.assertEqual([row['band'] for row in mapped],['field','field','detail'])

    def test_route_rejects_unregistered_revision(self):
        self.do('camera-register',**camera())
        self.problem(404,'column-routes',camera='view-A',revision='r2')
        routes=self.do('column-routes',camera='view-A',revision='r1')['bands']
        self.assertEqual(routes[1]['native'],[4,5])

    def test_bool_is_not_a_physical_column(self):
        self.do('camera-register',**camera())
        self.assertIn('column',self.problem(422,'column-lookup',camera='view-A',revision='r1',columns=[True]))
