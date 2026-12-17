import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from ar_cbu_validation_claim_audit.audit import audit, claims, evidence, prose


class AuditTests(unittest.TestCase):
    def test_claims(self):
        for subject in ('Argentina CBU', 'Argentine CBU', 'Argentine bank account number'):
            self.assertEqual(claims('We validate ' + subject + '.'), (True, False))
            self.assertEqual(claims(subject + ' verification works.'), (True, False))
            self.assertEqual(claims('We do not check ' + subject + '.'), (False, True))
        self.assertEqual(claims('No Argentine bank account number checking; verify Argentine CBU.'), (True, True))
        self.assertEqual(claims(prose('```python\nvalidate Argentine bank account number\n```\n~~~\ncheck Argentina CBU\n~~~')), (False, False))
        self.assertEqual(claims('We validate bank account.'), (False, False))

    def test_evidence(self):
        for source in ('import stdnum.ar.cbu\nstdnum.ar.cbu.validate(x)',
                       'import stdnum.ar.cbu as p\np.is_valid(x)',
                       'from stdnum.ar import cbu as p\np.is_valid(x)',
                       'from stdnum.ar.cbu import validate as check\ncheck(x)',
                       'from custom import is_valid_cbu\nis_valid_cbu(x)',
                       'obj.check_cbu(x)', 'verify_cbu(x)',
                       'validate_ar_cbu(x)', 'validate_argentine_cbu(x)',
                       'validate_clave_bancaria_uniforme(x)'):
            self.assertTrue(evidence(source), source)
        for source in ('from stdnum.ar.cbu import validate\nvalidate = other\nvalidate(x)',
                       'from stdnum.ar import cbu\ncbu: object = other\ncbu.validate(x)',
                       'from stdnum.ar.cbu import validate as validate_cbu\nvalidate_cbu = other\nvalidate_cbu(x)',
                       'def validate(x): pass\nvalidate(x)',
                       'import stdnum.de.cbu\nstdnum.de.cbu.validate(x)',
                       'from stdnum.de.cbu import validate_cbu\nvalidate_cbu(x)',
                       'import stdnum.de.cbu as p\np.check_cbu(x)',
                       'from stdnum.ar import uid as validate_cbu\nvalidate_cbu(x)',
                       'from stdnum.ar import cbu as p\np = other\np.check_cbu(x)', 'broken !'):
            self.assertFalse(evidence(source), source)

    def test_findings_and_cli(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'README.md').write_text('We validate Argentine CBU.\n')
            self.assertEqual(audit(root)['findings'][0]['severity'], 'HIGH')
            (root / 'tests').mkdir()
            (root / 'tests/test_sample.py').write_text('from stdnum.ar.cbu import validate\nvalidate(x)\n')
            self.assertEqual(audit(root)['findings'][0]['severity'], 'MEDIUM')
            cmd = [sys.executable, '-m', 'ar_cbu_validation_claim_audit', 'audit', temp]
            env = dict(os.environ, PYTHONPATH=str(ROOT / 'src'))
            def run(*args):
                return subprocess.run(cmd + list(args), env=env, text=True, capture_output=True)
            finding = 'documented-ar-cbu-validation-claim-false'
            self.assertEqual(run().returncode, 2)
            self.assertEqual(run('--fail-on', finding).returncode, 1)
            self.assertEqual(run('--ignore', finding).returncode, 0)
            self.assertEqual(json.loads(run('--json', '--verbose').stdout)['findings'][0]['id'], finding)
            (root / 'README.md').write_text('It does not validate Argentine bank account number.\n')
            self.assertEqual(audit(root)['findings'][0]['severity'], 'MEDIUM')
            (root / 'app.py').write_text('from stdnum.ar.cbu import is_valid\nis_valid(x)\n')
            self.assertEqual(audit(root)['findings'][0]['id'], 'documented-no-ar-cbu-validation-claim-false')
            self.assertEqual(audit(root)['findings'][0]['severity'], 'HIGH')
            self.assertEqual(run().returncode, 2)
            self.assertEqual(run('--bad').returncode, 1)
            self.assertEqual(subprocess.run([sys.executable, '-m', 'ar_cbu_validation_claim_audit', 'audit', str(root / 'missing')], env=env, capture_output=True).returncode, 1)

    def test_self_audit(self):
        self.assertFalse(audit(ROOT)['findings'])
        self.assertEqual(claims(prose((ROOT / 'README.md').read_text())), (False, False))

    def test_version(self):
        env = dict(os.environ, PYTHONPATH=str(ROOT / 'src'))
        result = subprocess.run([sys.executable, '-m', 'ar_cbu_validation_claim_audit', '--version'], env=env, text=True, capture_output=True)
        self.assertEqual((result.returncode, result.stdout.strip()), (0, '0.1.0'))


@unittest.skipUnless(importlib.util.find_spec('stdnum'), 'python-stdnum not installed')
class LiveFacts(unittest.TestCase):
    def test_cbu(self):
        from stdnum.ar import cbu
        from stdnum.exceptions import InvalidLength, InvalidFormat, InvalidChecksum
        for name in ('validate', 'is_valid', 'compact', 'clean', 'format', 'calc_check_digit'):
            self.assertTrue(callable(getattr(cbu, name)))
        for name in ('split', 'mask', 'info', 'calc_check_digits', 'checksum', 'get_bank', 'get_branch'):
            self.assertFalse(hasattr(cbu, name))
        number = '2850590940090418135201'
        for value in (number, '28505909 40090418135201', '28505909-40090418135201', '  ' + number + '  ', '２８５０５９０９４００９０４１８１３５２０１'):
            self.assertEqual(cbu.validate(value), number)
            self.assertTrue(cbu.is_valid(value))
        self.assertEqual(cbu.validate('0' * 22), '0' * 22)
        self.assertEqual(cbu.format(number), '28505909 40090418135201')
        self.assertEqual(cbu.format('123'), '123 ')
        self.assertEqual(cbu.calc_check_digit('2850590'), '9')
        self.assertEqual(cbu.calc_check_digit('4009041813520'), '1')
        for exc, values in ((InvalidLength, ('', 'abcd', '1' * 21, '1' * 23, number[:8] + '.' + number[8:], number[:8] + '/' + number[8:])),
                            (InvalidFormat, ('285059094009041813520A',)),
                            (InvalidChecksum, ('2810590940090418135201', '2850590940090418135202', '2850590840090418135201'))):
            for value in values:
                with self.subTest(value=value):
                    with self.assertRaises(exc):
                        cbu.validate(value)
                    self.assertFalse(cbu.is_valid(value))


if __name__ == '__main__':
    unittest.main()
