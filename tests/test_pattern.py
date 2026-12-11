from support import BenchTest,camera,lines


class TestPattern(BenchTest):
    def test_empty_band_explicitly_withholds_qualification(self):
        result=self.proof(lines())['bands']
        self.assertEqual(result['field']['grade'],'clean')
        self.assertEqual(result['detail']['grade'],'unknown')
        self.assertEqual(result['detail']['support'],0)

    def test_copies_of_same_physical_line_do_not_raise_support(self):
        base=lines(1)[0]
        copies=[{**base,'source':f'copy{idx}'} for idx in range(4)]
        witness=self.proof([base,*copies])['bands']['field']
        self.assertEqual(witness['support'],1)
        self.assertEqual(witness['copies'],4)
        self.assertEqual(witness['grade'],'unknown')

    def test_conflicting_samples_exclude_physical_line_instead_of_first_arrival(self):
        source=lines()
        extra={**source[0],'source':'other','samples':[0,5,4,3]}
        outcome=self.proof([extra,*source])['bands']['field']
        self.assertEqual(outcome['support'],2)
        self.assertEqual(outcome['grade'],'unknown')
        self.assertEqual([row['reason'] for row in outcome['ignored']],['conflicting_physical_line']*2)

    def test_open_run_cannot_be_certified_before_final_reports(self):
        self.do('camera-register',**camera())
        self.open()
        self.do('dark-add',run='dark',lines=lines())
        self.problem(409,'certify',run='dark',certificate='cert')
        self.problem(404,'certificate',certificate='cert')
        self.do('dark-lock',run='dark')
        self.assertEqual(self.do('certify',run='dark',certificate='cert')['bands']['field']['support'],3)

    def test_certification_id_cannot_follow_new_dark_run(self):
        old=self.proof()
        self.open('later')
        self.do('dark-add',run='later',lines=lines(frame='later'))
        self.do('dark-lock',run='later')
        self.problem(409,'certify',run='later',certificate='cert')
        self.assertEqual(self.do('certificate',certificate='cert'),old)

    def test_comparison_shows_changes_in_support_by_band(self):
        self.proof(lines())
        self.proof(lines(2)+lines(band='detail'),name='latter',code='latter')
        changes=self.do('diagnosis-diff',left='cert',right='latter')['changes']
        self.assertEqual([c['band'] for c in changes],['detail','field'])
        self.assertEqual(changes[1]['after'],{'grade':'unknown','support':2})

    def test_certificate_audit_checks_closed_report_fingerprint(self):
        self.proof()
        audit=self.do('certificate-audit',certificate='cert')
        self.assertTrue(audit['source_valid'])
        dark=self.book['dark_runs']['dark']
        dark['lines']['shutter-field-0']['samples'][0]=123
        observed=self.do('certificate-audit',certificate='cert')
        self.assertFalse(observed['source_valid'])
        self.assertTrue(observed['seal_valid'])

    def test_revision_change_does_not_relabel_old_certificate(self):
        self.proof()
        self.proof(name='new',code='new',rev='r2')
        list_r1=self.do('revision-certificates',camera='view-A',revision='r1')['certificates']
        list_r2=self.do('revision-certificates',camera='view-A',revision='r2')['certificates']
        self.assertEqual([item['certificate'] for item in list_r1],['cert'])
        self.assertEqual([item['certificate'] for item in list_r2],['new'])

    def test_masked_coincident_line_is_not_a_conflicting_measurement(self):
        ordinary=lines()
        copy={**ordinary[0],'source':'unreadable-mirror','masked':True,'samples':[999,999,999,999]}
        report=self.proof([copy,*ordinary])['bands']['field']
        self.assertEqual(report['grade'],'clean')
        self.assertEqual(report['support'],3)
        self.assertEqual(report['ignored'],[{'source':'unreadable-mirror','reason':'masked_or_incomplete'}])
