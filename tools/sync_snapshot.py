"""Synchronize file:// data with programs.json after an optional catalogue update."""
import json, sys
from pathlib import Path
def run(root):
    raw=json.loads((root/'programs.json').read_text('utf-8-sig'))
    rows=raw.get('programs')
    if not isinstance(rows,list) or not rows or any(not isinstance(p,dict) for p in rows):
        raise ValueError('В programs.json нет корректного массива programs.')
    text=json.dumps(raw,ensure_ascii=False,separators=(',',':')).replace('\u2028','\\u2028').replace('\u2029','\\u2029')
    dest=root/'assets'/'programs.snapshot.js';tmp=dest.with_suffix('.tmp')
    tmp.write_text('window.TulaAdmissionsSnapshot='+text+';\n',encoding='utf-8');tmp.replace(dest)
    print(f'Автономная копия обновлена: {len(rows)} программ.')
if __name__=='__main__':
    run(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parents[1])
