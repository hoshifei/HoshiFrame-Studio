"""Write the tables of the 3D and 2D languages and of the MCP tools from the program: python -m tools.docs [--check]"""
import re,sys
from pathlib import Path
from engine import scene_language as L,flat
ROOT=Path(__file__).resolve().parents[1]
FILES={'CREATIVE_CODING_API.md':L.API,'docs/2D_GRAPHICS.md':flat.API,'docs/MCP_API.md':None}
BEGIN,END='<!-- functions: written by tools/docs.py -->','<!-- end -->'
def tools():
    import agent
    clean=lambda t:' '.join((t or '').split()).replace('|','/')
    def first(t):
        t=clean(t);cut=re.search(r'(?<=[a-z)])\. (?=[A-Z])',t);return t[:cut.start()+1] if cut else t
    return '\n'.join(['| Tool | Fields | Meaning |','|---|---|---|',*(f"| `{t.name}` | {', '.join(f'`{k}`' if k in t.parameters.get('required',[]) else k for k in t.parameters.get('properties',{})) or '–'} | {first(t.description)} |" for t in agent.server._tool_manager.list_tools())])
def table(api):return '\n'.join(['| Function | Meaning |','|---|---|',*(f"| `{a.replace('|','/')}` | {b.replace('|','/')} |" for a,b in api.values())])
def main(check=False):
    old=[]
    for name,api in FILES.items():
        f=ROOT/name;s=f.read_text('utf8');a=s.index(BEGIN)+len(BEGIN);b=s.index(END);new=s[:a]+'\n'+(table(api) if api else tools())+'\n'+s[b:]
        if new!=s:
            old.append(name)
            if not check:f.write_text(new,'utf8',newline='\n')
    return old
if __name__=='__main__':
    stale=main('--check' in sys.argv);print('Changed: '+', '.join(stale) if stale else 'Up to date');sys.exit(bool(stale) and '--check' in sys.argv)
