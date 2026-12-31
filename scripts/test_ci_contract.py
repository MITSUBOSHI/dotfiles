import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('check_config', Path(__file__).with_name('check-config.py'))
checks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checks)


class CIContract(unittest.TestCase):
    def test_missing_tests_cannot_silently_disable_native_integration(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / '.github').mkdir()
            config = root / '.github/ci-contract.json'
            config.write_text(json.dumps({'schema': 1, 'native_bosh': True}))
            for path in ['dot_config/bosh/init.bosh', 'dot_local/bin/executable_bosh-session']:
                target = root / path
                target.parent.mkdir(parents=True)
                target.touch()
            with self.assertRaisesRegex(ValueError, 'tests/test_bosh.py'):
                checks.validate_contract(root)
            config.write_text(json.dumps({'schema': 1, 'native_bosh': False}))
            with self.assertRaisesRegex(ValueError, 'refusing to skip'):
                checks.validate_contract(root)
            config.unlink()
            with self.assertRaises(FileNotFoundError):
                checks.validate_contract(root)

    def test_legacy_mode_is_explicit_and_native_mode_requires_all_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / '.github').mkdir()
            config = root / '.github/ci-contract.json'
            config.write_text(json.dumps({'schema': 1, 'native_bosh': False}))
            self.assertFalse(checks.validate_contract(root))
            for path in ['dot_config/bosh/init.bosh', 'dot_local/bin/executable_bosh-session', 'tests/test_bosh.py']:
                target = root / path
                target.parent.mkdir(parents=True)
                target.touch()
            config.write_text(json.dumps({'schema': 1, 'native_bosh': True}))
            self.assertTrue(checks.validate_contract(root))

    def test_malformed_contract_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / '.github').mkdir()
            config = root / '.github/ci-contract.json'
            for value in ['false', None, 0]:
                config.write_text(json.dumps({'schema': 1, 'native_bosh': value}))
                with self.assertRaises(ValueError):
                    checks.validate_contract(root)
