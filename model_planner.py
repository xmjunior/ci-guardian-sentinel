"""Optional bounded AI planner. No source code, full logs or secrets sent to API.

The model only selects an item from candidate names; Python policy enforces actions.
"""
from __future__ import annotations
import json
import os
import urllib.error
import urllib.request
import hashlib
from pathlib import Path
import re
import subprocess
import tempfile
import time

class ModelDecisionError(Exception):
    pass

def choose_local(missing, candidates, executable, model_path, poll):
    """One offline llama.cpp completion. Caller supplies stop/deadline checks.

    The executable and weights are operator configuration, never repository input.
    Test doubles are only used by unit tests; live evidence records both hashes.
    """
    if not 1 <= len(candidates) <= 3 or any(
            not re.fullmatch(r'[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*', n)
            for n in [missing, *candidates]):
        raise ModelDecisionError('Invalid identifier candidates')
    binary, weights = Path(executable).resolve(), Path(model_path).resolve()
    if not binary.is_file() or not weights.is_file():
        raise ModelDecisionError('Local runtime or weights missing')
    schema = {'type': 'object', 'properties': {'candidate': {'type': 'string', 'enum': candidates}},
              'required': ['candidate'], 'additionalProperties': False}
    prompt = ('<|im_start|>system\nChoose the most likely corrected Python module name. '
              'Return only JSON with candidate from allowed_candidates.<|im_end|>\n'
              '<|im_start|>user\n' + json.dumps({'missing_module': missing,
              'allowed_candidates': candidates}) + '<|im_end|>\n<|im_start|>assistant\n')
    command = [str(binary), '-m', str(weights), '-p', prompt, '-n', '80', '-c', '1024',
               '-t', '2', '--temp', '0', '--seed', '42', '--no-conversation',
               '--no-display-prompt', '--simple-io',
               '--json-schema', json.dumps(schema)]
    from sentinel import terminate_test_tree
    poll()
    started = time.monotonic()
    with tempfile.TemporaryFile() as output:
        proc = subprocess.Popen(command, stdout=output, stderr=subprocess.DEVNULL,
                                stdin=subprocess.DEVNULL, start_new_session=(os.name != 'nt'),
                                creationflags=(subprocess.CREATE_NEW_PROCESS_GROUP if os.name == 'nt' else 0))
        try:
            while proc.poll() is None:
                poll()
                if time.monotonic() - started > 30:
                    raise ModelDecisionError('Local model exceeded 30-second limit')
                time.sleep(.05)
            poll()
            output.seek(0)
            raw = output.read(8193)
            if proc.returncode != 0 or len(raw) > 8192:
                raise ModelDecisionError('Local model failed or output too large')
        finally:
            terminate_test_tree(proc)
    try:
        response = raw.decode().strip()
        # llama-completion may print its end-of-text marker after generated JSON.
        response = response.removesuffix('[end of text]').strip()
        parsed = json.loads(response)
        if not isinstance(parsed, dict) or set(parsed) != {'candidate'} or parsed['candidate'] not in candidates:
            raise ValueError('Non-allowlisted response')
    except (ValueError, UnicodeError) as exc:
        raise ModelDecisionError('Invalid local model response') from exc
    with weights.open('rb') as f:
        model_hash = hashlib.file_digest(f, 'sha256').hexdigest()
    with binary.open('rb') as f:
        runtime_hash = hashlib.file_digest(f, 'sha256').hexdigest()
    return {'candidate': parsed['candidate'], 'response': response,
            'model_sha256': model_hash,
            'runtime_sha256': runtime_hash,
            'elapsed_seconds': round(time.monotonic() - started, 3)}

def choose(missing: str, candidates: list[str], model: str='gpt-4.1-mini') -> str:
    if not candidates or len(candidates) > 3:
        raise ModelDecisionError('Invalid candidate count')
    api_key = os.environ.get('OPENAI_API_KEY', '')
    if not api_key:
        raise ModelDecisionError('OPENAI_API_KEY absent; no network request made')
    # Only validated identifiers reach the model: no raw CI log or repository content.
    if any(not name.replace('_','a').replace('.','').isalnum() for name in [missing,*candidates]):
        raise ModelDecisionError('Invalid identifier')
    payload = {
        'model': model,
        'instructions': ('You are a bounded diagnostic selector. Choose the most likely existing '
                         'Python module for a misspelled import. Your only authority is to '
                         'select one candidate. Return exactly a JSON object with the key '
                         '"candidate" whose value is one of the supplied names. No prose.'),
        'input': json.dumps({'missing_module':missing, 'allowed_candidates': candidates}),
        'max_output_tokens': 80,
    }
    try:
        req = urllib.request.Request('https://api.openai.com/v1/responses',
               data=json.dumps(payload).encode('utf-8'),
               headers={'Authorization':'Bearer '+api_key,
                        'Content-Type':'application/json'}, method='POST')
        with urllib.request.urlopen(req, timeout=9) as response:
            data = json.loads(response.read(200000))
        items = [part.get('text','') for item in data.get('output', [])
                 for part in item.get('content', []) if part.get('type') == 'output_text']
        if len(items) != 1:
            raise ModelDecisionError('No unambiguous model response')
        parsed=json.loads(items[0])
        if not isinstance(parsed,dict) or set(parsed)!= {'candidate'}:
            raise ModelDecisionError('Unexpected model response schema')
        value=parsed['candidate']
        if value not in candidates:
            raise ModelDecisionError('Model selection outside allowlist')
        return value
    except (urllib.error.URLError, TimeoutError, ValueError, TypeError, KeyError, OSError) as exc:
        raise ModelDecisionError('Model request or response invalid') from exc
