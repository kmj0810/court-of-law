"""Build a local upload archive from an allowlist; excludes databases and secrets."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DEPLOY_FILES = ('init_demo_db.py', 'pythonanywhere_wsgi.py', 'pythonanywhere_wsgi.example.py',
                'pythonanywhere.config.example.json', 'PYTHONANYWHERE.md', 'build_pythonanywhere.py')


def build(destination):
    destination = Path(destination).absolute()
    if destination.resolve().is_relative_to(ROOT):
        raise ValueError('Write the archive outside the project.')
    members = list(ROOT.glob('*.py')) + list(ROOT.glob('*_precedents.json')) + [ROOT / 'requirements.txt']
    for directory in ('templates', 'static'):
        members.extend(p for p in (ROOT / directory).rglob('*') if p.is_file())
    members.extend(ROOT / 'deploy' / name for name in DEPLOY_FILES)
    manifest = {}
    # Read everything before creating the archive, so a missing file cannot produce a partial package.
    for source in sorted(members):
        relative = source.relative_to(ROOT)
        if source.is_symlink() or source.resolve().is_relative_to(ROOT) is False:
            raise ValueError('Linked files cannot be packaged.')
        if any(part.startswith('.') for part in relative.parts) or source.suffix.lower() in ('.db', '.sqlite', '.sqlite3', '.log', '.pem', '.key', '.pfx', '.dpapi'):
            raise ValueError('Private or unexpected file in upload paths.')
        content = source.read_bytes()
        manifest[relative.as_posix()] = {'bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest()}
    with zipfile.ZipFile(destination, mode='x', compression=zipfile.ZIP_DEFLATED) as archive:
        for name in manifest:
            archive.write(ROOT / name, name)
        archive.writestr('DEPLOY-MANIFEST.json', json.dumps(manifest, ensure_ascii=False, indent=2))
    return {'files': len(manifest), 'uncompressed_bytes': sum(v['bytes'] for v in manifest.values()),
            'zip_bytes': destination.stat().st_size}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, help='New ZIP file outside the project')
    args = parser.parse_args()
    print(json.dumps(build(args.output)))
