"""Explicit Windows PowerPoint observation; never grants business/visual approval."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from presentation_document import document_hash, validate_document
from write_boundary import require_external_write

ROOT = Path(__file__).resolve().parents[1]
BACKEND = Path(__file__).with_suffix('.ps1')


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    with Path(path).open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')


def probe_host():
    """Registry/file observation only: this function never instantiates COM."""
    result = {'schema': 'htr-powerpoint-probe/0.1', 'platform': sys.platform,
              'registration': False, 'executable_exists': False,
              'runtime_capability': 'unknown', 'office_started': False}
    if os.name != 'nt':
        return result
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, 'PowerPoint.Application\\CLSID') as key:
            clsid = winreg.QueryValue(key, None)
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, f'CLSID\\{clsid}\\LocalServer32') as key:
            server = winreg.QueryValue(key, None)
        # A registered server is data; do not execute it as a shell command.
        end = server.lower().find('.exe')
        executable = server[:end + 4].strip('" ') if end >= 0 else ''
        result.update(registration=True, clsid=clsid, executable=executable,
                      executable_exists=bool(executable and Path(executable).is_file()))
    except OSError as exc:
        result['unavailable_reason'] = str(exc)
    return result


def public_pages(path):
    # Reuse the exact public slide/part mapping, including renamed/reordered parts.
    import ppt_runtime
    ppt_runtime._engine_modules()
    from svg_to_pptx.pptx_package.final_binding import package_roster
    roster, pages = package_roster(path)
    return roster, pages


def _run_backend(request):
    if os.name != 'nt':
        raise ValueError('PowerPoint collection requires Windows')
    completed = subprocess.run(
        ['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
         '-File', str(BACKEND), '-RequestPath', str(request)],
        capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, check=False)
    if completed.returncode:
        message = completed.stderr.decode('utf-8', errors='replace').strip()
        raise ValueError(f'PowerPoint collection failed; raw observation retained: {message}')


def _images(raw, output):
    from PIL import Image
    results = []
    for item in raw['renders']:
        path = output / item['path']
        if path.parent != output or not path.is_file() or path.is_symlink():
            raise ValueError('backend image must be a direct output file')
        with Image.open(path) as image:
            image.load()
            width, height = image.size
        results.append({'page': item['page'], 'path': path.name,
                        'sha256': digest(path), 'width': width, 'height': height})
    return results


def _confirm_process_exit(process_id):
    """Observe our PID after PowerShell released its COM wrappers; never kill it."""
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    handle = kernel.OpenProcess(0x00100000, False, process_id)  # SYNCHRONIZE only
    if not handle:
        if ctypes.get_last_error() == 87:  # PID no longer exists
            return True
        return False
    try:
        return kernel.WaitForSingleObject(handle, 5000) == 0
    finally:
        kernel.CloseHandle(handle)


def collect(input_pptx, document, output, *, mode='render', width=1600, height=900,
            page=None, native_id=None, expected_text=None, new_text=None):
    """Create a new evidence directory; failed candidates are retained, never accepted."""
    if mode not in {'render', 'edit-text'}:
        raise ValueError('unknown PowerPoint operation')
    for name, value in [('width', width), ('height', height)]:
        if type(value) is not int or not 100 <= value <= 8192:
            raise ValueError(f'{name}: expected integer in 100..8192')
    validate_document(document)
    source = Path(input_pptx).resolve(strict=True)
    if source.suffix.lower() != '.pptx' or not source.is_file():
        raise ValueError('input must be an existing PPTX')
    original = source.read_bytes()
    source_hash = hashlib.sha256(original).hexdigest()
    roster, pages = public_pages(source)
    if not pages:
        raise ValueError('presentation has no public pages')
    operation = None
    if mode == 'edit-text':
        if type(page) is not int or page not in range(1, len(pages) + 1):
            raise ValueError('edit page must identify a public slide')
        native_id = str(native_id)
        part = pages[page - 1]['part']
        if native_id not in roster[part]['objects']:
            raise ValueError('edit native ID is not a slide-local final object')
        if not isinstance(expected_text, str) or not isinstance(new_text, str) or expected_text == new_text:
            raise ValueError('edit requires distinct explicit before and after text')
        operation = {'page': page, 'part': part, 'native_id': native_id,
                     'property': 'text', 'before': expected_text, 'after': new_text}
    elif any(value is not None for value in (page, native_id, expected_text, new_text)):
        raise ValueError('render does not accept edit parameters')
    target = require_external_write(output, known_roots=(ROOT,))
    if target.exists():
        raise ValueError('output directory already exists')
    if os.name != 'nt':
        raise ValueError('PowerPoint collection requires Windows')
    backend_hash = digest(BACKEND)
    wrapper_hash = digest(__file__)
    target.mkdir(parents=True, exist_ok=False)
    (target / 'input.pptx').write_bytes(original)
    request = {'mode': mode, 'input': str(target / 'input.pptx'), 'output': str(target),
               'input_sha256': source_hash, 'page_count': len(pages),
               'width': width, 'height': height, 'operation': operation}
    write_json(target / 'request.json', request)
    try:
        _run_backend(target / 'request.json')
        raw = json.loads((target / 'observation.json').read_text(encoding='utf-8-sig'))
        if raw.get('cleanup') == 'quit-requested-exit-pending':
            if _confirm_process_exit(raw['owned_process_id']):
                raw['cleanup'] = 'owned-instance-closed'
        if raw.get('status') != 'completed' or raw.get('cleanup') != 'owned-instance-closed':
            raise ValueError('PowerPoint operation or owned-instance cleanup did not complete')
        if digest(source) != source_hash or digest(target / 'input.pptx') != source_hash:
            raise ValueError('source changed during PowerPoint collection')
        if digest(BACKEND) != backend_hash or digest(__file__) != wrapper_hash:
            raise ValueError('collector changed during observation')
        renders = _images(raw, target)
        requested = list(range(1, len(pages) + 1)) if mode == 'render' else [page]
        if [item['page'] for item in renders] != requested:
            raise ValueError('PowerPoint rendered page coverage differs from request')
        if any((item['width'], item['height']) != (width, height) for item in renders):
            raise ValueError('PowerPoint rendered dimensions differ from request')
        evidence = {'schema': 'htr-host-evidence/0.1',
                    'kind': 'target_render' if mode == 'render' else 'editability',
                    'policy': 'production-v1', 'artifact_sha256': source_hash,
                    'project_id': document['project_id'], 'document_revision': document['revision'],
                    'document_hash': document_hash(document), 'host': raw['host'],
                    'collector': {'path': str(BACKEND), 'sha256': backend_hash},
                    'wrapper': {'path': str(Path(__file__).resolve()), 'sha256': wrapper_hash},
                    'saved_state': 'disk', 'source_unchanged': True,
                    'source_sha256_after': source_hash, 'requested_pages': requested,
                    'succeeded_pages': requested, 'failed_pages': [], 'not_run_pages': [],
                    'renders': renders, 'visual_quality': 'not_assessed',
                    'cleanup': raw['cleanup'],
                    'observation': {'path': 'observation.json', 'sha256': digest(target / 'observation.json')}}
        if mode == 'edit-text':
            saved = target / 'edited-copy.pptx'
            _, saved_pages = public_pages(saved)
            if saved_pages[page - 1]['part'] != operation['part']:
                raise ValueError('Office changed the part identity; remapping is not supported')
            if raw.get('before_text') != expected_text or raw.get('reopened_text') != new_text:
                raise ValueError('native text edit did not survive close and reopen')
            saved_hash = digest(saved)
            evidence.update(operation=operation, saved_copy={'path': saved.name, 'sha256': saved_hash},
                            reopened={'closed_before_reopen': raw['closed_before_reopen'],
                                      'artifact_sha256': saved_hash, 'part': operation['part'],
                                      'native_id': native_id, 'text': raw['reopened_text']},
                            scope='isolated text edit probe; saved copy is not the current author artifact')
        write_json(target / 'evidence.json', evidence)
        return evidence
    except Exception as exc:
        write_json(target / 'failure.json', {'status': 'failed', 'reason': str(exc),
                                             'evidence_published': False})
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('probe-host')
    for command in ('render', 'edit-text'):
        option = sub.add_parser(command)
        option.add_argument('--input', type=Path, required=True)
        option.add_argument('--document', type=Path, required=True)
        option.add_argument('--output', type=Path, required=True)
        option.add_argument('--width', type=int, default=1600)
        option.add_argument('--height', type=int, default=900)
        if command == 'edit-text':
            option.add_argument('--page', type=int, required=True)
            option.add_argument('--native-id', required=True)
            option.add_argument('--before', required=True)
            option.add_argument('--after', required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'probe-host':
            result = probe_host()
        else:
            document = json.loads(args.document.read_text(encoding='utf-8-sig'))
            result = collect(args.input, document, args.output, mode=args.command,
                             width=args.width, height=args.height,
                             page=getattr(args, 'page', None), native_id=getattr(args, 'native_id', None),
                             expected_text=getattr(args, 'before', None), new_text=getattr(args, 'after', None))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError) as exc:
        print(json.dumps({'valid': False, 'error': str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == '__main__':
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    raise SystemExit(main())
