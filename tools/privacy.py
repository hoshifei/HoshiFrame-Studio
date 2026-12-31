"""Look for things that must not be published in the files that Git tracks: python -m tools.privacy"""
import re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BAD=re.compile(r'''(?i:[a-z]:[\\/]+users[\\/]+)(?!<|you\b|name\b|USERNAME)[\w .-]+|sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_\w{30,}|AKIA[0-9A-Z]{16}|hf_[A-Za-z0-9]{30,}|AIza[\w-]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY|[\w.+-]+@(?:gmail|outlook|hotmail|yahoo|icloud)\.\w+''')
KINDS=re.compile(r'\.(hoshiproject\w*|hoshisession|session|wav|mp3|m4a|mov|mkv|key|pem|env|log|lnk|safetensors|onnx|pth?|gguf|exe|dll|pyd)$',re.I)
def main():
    names=subprocess.run(['git','ls-files','-z'],cwd=ROOT,capture_output=True,check=True).stdout.decode().split('\0');found=[]
    for n in filter(None,names):
        f=ROOT/n
        if not f.is_file():continue
        if KINDS.search(n):found.append(f'{n}: this kind of file is not published')
        if f.stat().st_size>12_000_000:found.append(f'{n}: larger than 12 MB')
        if n.startswith('packaging/licenses/'):continue # Unchanged license texts name their authors.
        for i,line in enumerate(f.read_bytes().decode('utf8','replace').split('\n'),1):
            if m:=BAD.search(line):found.append(f'{n}:{i}: {m[0][:60]!r}')
    print('\n'.join(found) or f'{len(names)-1} files, nothing private found');return bool(found)
if __name__=='__main__':sys.exit(main())
