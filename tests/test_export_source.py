"""Source archives retain authored verification files without local artifacts."""
import contextlib
import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import export_source


class ExportSourceChecks(unittest.TestCase):
    def test_source_archive_includes_website_checks_and_excludes_local_artifacts(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            website_files = ['src/oral_dataset_extract.mjs', 'web/index.html', 'web/package.json',
                             'web/package-lock.json', 'web/tsconfig.json', 'web/vite.config.ts',
                             'web/.gitignore', 'web/.oxlintrc.json', 'web/oxfmt.config.ts',
                             'web/src/main.tsx', 'web/test/router.test.ts', 'web/e2e.config.ts',
                             'web/e2e/study.e2e.ts']
            local_artifacts = ['web/node_modules/dependency/index.ts', 'web/dist/index.js',
                               'web/coverage/result.json', '.local/private.json']
            fixtures = (export_source.TOP + export_source.AGGREGATE
                        + export_source.APPROVED_DATASET + export_source.AUTHORED_TRANSCRIPTS
                        + website_files + local_artifacts)
            for name in fixtures:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(f'synthetic fixture for {name}\n')
            # Immutable snapshot bytes must survive even when authored on Windows.
            snapshot = 'datasets/pilot-v1/train.jsonl'
            (root / snapshot).write_bytes(b'{"note":"fixture"}\r\n')

            with patch.object(export_source, 'ROOT', root), \
                 contextlib.redirect_stdout(io.StringIO()):
                export_source.export()

            target = root / '.local/source-export'
            receipt = json.loads((target / 'EXPORT-MANIFEST.json').read_text())
            with zipfile.ZipFile(root / '.local/oral-board-local-lab-source.zip') as archive:
                archive_names = set(archive.namelist())
                for name in local_artifacts:
                    self.assertFalse((target / name).exists(), name)
                    self.assertNotIn(name, receipt)
                    self.assertNotIn('oral-board-local-lab/' + name, archive_names)
                for name in [*website_files, snapshot]:
                    original = (root / name).read_bytes()
                    self.assertEqual((target / name).read_bytes(), original)
                    self.assertEqual(archive.read('oral-board-local-lab/' + name), original)
                    self.assertEqual(receipt[name]['sha256'], hashlib.sha256(original).hexdigest())
                    self.assertEqual(receipt[name]['bytes'], len(original))


if __name__ == '__main__':
    unittest.main()
