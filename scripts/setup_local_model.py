"""Optional pinned Linux x86_64 runtime. Downloads ~515 MB; no paid API."""
from pathlib import Path
import hashlib
import platform
import tarfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1] / '.runtime'
FILES = [
    ('llama.tar.gz', 'https://github.com/ggml-org/llama.cpp/releases/download/b12774/llama-b12774-bin-ubuntu-x64.tar.gz',
     'ab5837cca2317cfb7ecb5f85b550934e7355cd9df74cdde6e106581457034dbb'),
    ('qwen2.5-0.5b-instruct-q4_k_m.gguf', 'https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/9217f5db79a29953eb74d5343926648285ec7e67/qwen2.5-0.5b-instruct-q4_k_m.gguf',
     '74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db')]

def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def main():
    if platform.system() != 'Linux' or platform.machine() != 'x86_64':
        raise SystemExit('Pinned runtime supports Linux x86_64 only; use the deterministic demo elsewhere.')
    ROOT.mkdir(exist_ok=True)
    for name, url, expected in FILES:
        destination = ROOT / name
        if not destination.exists() or digest(destination) != expected:
            partial = destination.with_suffix(destination.suffix + '.part')
            print('Downloading ' + name, flush=True)
            with urllib.request.urlopen(url, timeout=60) as response, partial.open('wb') as output:
                while chunk := response.read(1024 * 1024):
                    output.write(chunk)
            if digest(partial) != expected:
                raise SystemExit('Checksum mismatch; will not execute downloaded artifact')
            partial.replace(destination)
    with tarfile.open(ROOT / 'llama.tar.gz') as archive:
        archive.extractall(ROOT, filter='data')
    print('Verified runtime and weights. In bash:')
    print('export SENTINEL_LLAMA_BIN="' + str(ROOT / 'llama-b12774/llama-completion') + '"')
    print('export SENTINEL_MODEL_PATH="' + str(ROOT / FILES[1][0]) + '"')
    print('python scripts/demo.py --planner local')

if __name__ == '__main__':
    main()
