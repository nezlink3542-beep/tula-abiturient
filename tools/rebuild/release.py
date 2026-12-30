"""QA-driven small layout and packaging fixes, using only original records."""
from pathlib import Path
import re,shutil
from stage1 import put,HERE
def finalize(root):
 root=Path(root); assets=root/'assets';css=assets/'site.css';s=css.read_text()
 if '/* verified-release-layout */' not in s:
    s=re.sub(r"^@font-face\{font-family:Manrope;[^\n]+\}\n", '', s, flags=re.M)
    font_dir=assets/'fonts'
    for name in ('Manrope_400Regular.ttf','Manrope_700Bold.ttf','OFL.txt'):
        old=font_dir/name
        if old.is_file():old.unlink()
    for x in (HERE/'release-fonts').iterdir():
        if x.name!='rules.css':shutil.copy2(x,font_dir/x.name)
    put(css,(HERE/'release-fonts/rules.css').read_text()+'\n'+s+(HERE/'stage3.css').read_text())
 # The full desktop bar overlaps the brand around 900px. Collapse only the navigation,
 # not the entire page, between phone and small desktop layouts.
 if '/* compact-tablet-nav */' not in css.read_text():
    put(css,css.read_text()+'\n/* compact-tablet-nav */\n@media(min-width:861px) and (max-width:1023px){.navlinks,#csvBtn{display:none}#burger{display:grid}.upd-btn{margin-left:auto}}\n')
 sitejs=assets/'site.js';v=sitejs.read_text();put(sitejs,v.replace("matchMedia('(min-width:861px)')","matchMedia('(min-width:1024px)')"))
 ix=root/'index.html';t=ix.read_text();t=t.replace('<label>Финансирование</label>','<span id="fund-caption" class="field-label">Финансирование</span>').replace('<div class="seg" id="fundSeg">','<div class="seg" id="fundSeg" role="group" aria-labelledby="fund-caption">')
 t=t.replace('id="i-search"', 'id="i-search"')  # Icon references are kept intact.
 put(ix,t)
 guide=root/'инструкция.html';g=guide.read_text()
 g=g.replace('<td>server.py</td><td>Сервер + кнопка «Обновить базу»</td>','<td>serve.py</td><td>Локальный сервер и кнопка «Обновить базу»</td>')
 if 'assets/</b>' not in g:
    i=g.index('<tr bgcolor=',g.index('389 программ') if '389 программ' in g else g.index('393 программы'))
    g=g[:i]+'''<tr><td><b>assets/</b></td><td>Стили, шрифты, JavaScript и полная офлайн-копия каталога</td><td><b>✓ да</b></td></tr>
<tr><td>server.py</td><td>Отдельный исходный API на FastAPI. Для просмотра сайта не нужен.</td><td>дополнительно</td></tr>
'''+g[i:]
 if 'sync_snapshot.py' not in g:
    g=g.replace('</section>\n</main>', '''<p>Если вручную заменяешь programs.json или обновляешь базу через локальный сервер, запусти <code>python tools/sync_snapshot.py</code>, чтобы та же версия открывалась двойным щелчком. При просмотре через HTTP каталог читает programs.json напрямую.</p></section>
</main>''')
 if 'guide-narrow' not in g:
    g=g.replace('</head>','<style id="guide-narrow">@media(max-width:650px){main table{margin-left:0!important;margin-right:0!important;width:100%!important;table-layout:fixed}main p,.code{overflow-wrap:anywhere}}</style></head>')
 put(guide,g)
 server=root/'server.py';v=server.read_text()
 if 'from fastapi.staticfiles import StaticFiles' not in v:
    v=v.replace('from fastapi.responses import', 'from fastapi.staticfiles import StaticFiles\nfrom fastapi.responses import')
    v=v.replace('@app.get("/")\n','''app.mount("/assets", StaticFiles(directory=str(BASE_DIR / "assets")), name="assets")

@app.get("/инструкция.html")
def guide_page():
    return FileResponse(BASE_DIR / "инструкция.html", media_type="text/html")

@app.get("/index.html")
@app.get("/")
''');put(server,v)
