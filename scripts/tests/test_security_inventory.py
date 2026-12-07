import importlib.util,unittest,tempfile
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path
spec=importlib.util.spec_from_file_location('scanner',Path(__file__).resolve().parents[1]/'scan-dependencies.py');scanner=importlib.util.module_from_spec(spec);spec.loader.exec_module(scanner)


class InventoryTest(unittest.TestCase):
    def fixtures(self):
        services=[{'Name':'tutor-'+s,'Service':s} for s in sorted(scanner.EXPECTED_SERVICES)]
        rows=[{'ContainerName':r['Name'],'ID':'sha256:'+format(i+1,'064x'),'Repository':''} for i,r in enumerate(services)]
        return rows,services
    def test_unnamed_images_use_distinct_service_reports(self):
        rows,services=self.fixtures();targets,inventory=scanner.image_targets(rows,services)
        self.assertEqual(len(targets),9);self.assertEqual(len(set(targets.values())),9);self.assertEqual(len(inventory),9)
    def test_missing_service_fails_closed(self):
        rows,services=self.fixtures()
        with self.assertRaises(RuntimeError):scanner.image_targets(rows[:-1],services)
    def test_duplicate_service_inventory_fails_closed(self):
        rows,services=self.fixtures()
        with self.assertRaises(RuntimeError):scanner.image_targets(rows,services+[dict(services[0],Name='extra-container')])
    def test_report_collision_fails_closed(self):
        rows,services=self.fixtures();rows[0]['Repository']=rows[1]['Repository']='same-name'
        with self.assertRaises(RuntimeError):scanner.image_targets(rows,services)
    def test_shared_image_retains_both_service_provenance(self):
        rows,services=self.fixtures();rows[1]['ID']=rows[0]['ID'];rows[0]['Repository']=rows[1]['Repository']='shared'
        targets,inventory=scanner.image_targets(rows,services)
        self.assertEqual(len(targets),8);self.assertEqual(len(inventory),9)
    def test_user_scan_exclusions_cannot_override_gate(self):
        result=scanner.tool_environment({'PATH':'tools','GRYPE_IGNORE':'everything','GRYPE_CONFIG':'custom','SYFT_EXCLUDE':'/**'})
        self.assertEqual(result,{'PATH':'tools','SYFT_JAVASCRIPT_INCLUDE_DEV_DEPENDENCIES':'true'})
    def valid_report(self):
        return {'descriptor':{'configuration':{'ignore':[],'match-upstream-kernel-headers':True,
            'db':{'auto-update':True,'validate-by-hash-on-start':True,'validate-age':True,
                  'require-update-check':True,'max-allowed-built-age':72*3600*10**9}},'db':{'status':{'valid':True}}}}
    def test_filtering_cannot_make_report_pass(self):
        scanner.validate_report(self.valid_report())
        for key,value in [('ignore',[{'vulnerability':'CVE-any'}]),('only-fixed',True),('exclude',['/**']),('vex-documents',['custom.json'])]:
            with self.subTest(key=key):
                data=self.valid_report();data['descriptor']['configuration'][key]=value
                with self.assertRaises(RuntimeError):scanner.validate_report(data)
    def test_stale_or_unvalidated_database_is_rejected(self):
        for key,value in [('validate-age',False),('require-update-check',False),('max-allowed-built-age',120*3600*10**9)]:
            with self.subTest(key=key):
                data=self.valid_report();data['descriptor']['configuration']['db'][key]=value
                with self.assertRaises(RuntimeError):scanner.validate_report(data)
        data=self.valid_report();data['descriptor']['db']['status']['valid']=False
        with self.assertRaises(RuntimeError):scanner.validate_report(data)

    def test_silent_tool_failure_keeps_exit_code_and_uses_workspace_scratch(self):
        with tempfile.TemporaryDirectory(dir=scanner.ROOT/'outputs') as directory:
            root=Path(directory)
            with patch.object(scanner,'OUT',root),patch.object(scanner,'TOOLS',root/'tools'),patch.object(scanner.subprocess,'run',return_value=SimpleNamespace(returncode=2,stderr='')) as run:
                with self.assertRaisesRegex(RuntimeError,'exit 2'):
                    scanner.run(['grype'])
                self.assertIn('exit_code=2',(root/'scanner-error.log').read_text('utf-8'))
                self.assertEqual(run.call_args.kwargs['cwd'],scanner.ROOT)
                self.assertTrue(all(run.call_args.kwargs['env'][key]==str(root/'tools/tmp') for key in ('TEMP','TMP','TMPDIR')))

    def test_missing_or_substituted_running_image_fails_before_scanning(self):
        image='sha256:'+'a'*64
        for result in (SimpleNamespace(returncode=1,stdout=''),SimpleNamespace(returncode=0,stdout='sha256:'+'b'*64)):
            with self.subTest(result=result),patch.object(scanner.subprocess,'run',return_value=result):
                with self.assertRaisesRegex(RuntimeError,'unavailable locally'):
                    scanner.validate_local_images({image:'service'})
        with patch.object(scanner.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout=image+'\n')):
            scanner.validate_local_images({image:'service'})


if __name__=='__main__':unittest.main()
