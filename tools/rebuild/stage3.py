"""Step 3: fix regressions found in QA, run the tests, then create and verify the ZIP."""
import argparse,json,os,shutil,zipfile
from pathlib import Path
from stage1 import HERE,put
from release import finalize
from check_site import verify
ART=('stage1.py','stage1.css','stage2.py','stage2.css','interactions.js','stage3.py','stage3.css','release.py','sync_snapshot.py','check_site.py','rebuild.py','notes.md')
def output(root,dst):
    root=root.resolve();dst=dst.resolve()
    if dst==root or root in dst.parents:raise ValueError('ZIP должен находиться вне папки проекта.')
    dst.parent.mkdir(parents=True,exist_ok=True)
    selected=[f for f in root.rglob('*') if f.is_file() and not any(n.startswith('.') or n=='__pycache__' for n in f.relative_to(root).parts) and f.suffix not in ('.pyc','.zip')]
    tmp=dst.with_name(dst.name+'.partial')
    try:
        with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED,compresslevel=8)as z:
            for f in sorted(selected):z.write(f,f.relative_to(root).as_posix())
        with zipfile.ZipFile(tmp)as z:
            if z.testzip() is not None or len(z.namelist())!=len(selected):raise RuntimeError('Повреждён ZIP')
            for f in selected:
                if z.read(f.relative_to(root).as_posix())!=f.read_bytes():raise RuntimeError('Содержимое ZIP не совпадает с проверенной версией')
        os.replace(tmp,dst)
    finally:
        if tmp.exists():tmp.unlink()
    print(f'ZIP verified: {dst.name}, {len(selected)} files, {dst.stat().st_size} bytes',flush=True)
def build(root,dst,binary=None,report_file=None):
    root=Path(root).resolve();dst=Path(dst).resolve()
    if root==dst or root in dst.parents:raise ValueError('Укажите ZIP вне рабочей папки.')
    finalize(root)
    kit=root/'tools'/'rebuild';kit.mkdir(parents=True,exist_ok=True)
    for name in ART:
        source=HERE/name;destination=kit/name
        if source.resolve()!=destination.resolve():shutil.copy2(source,destination)
    for name in ('fonts','release-fonts'):
        if (HERE/name).resolve()!=(kit/name).resolve():shutil.copytree(HERE/name,kit/name,dirs_exist_ok=True)
    for n in ['sync_snapshot.py','check_site.py']:shutil.copy2(HERE/n,root/'tools'/n)
    shutil.copy2(HERE/'notes.md',root/'README.md')
    result=verify(root,binary or os.getenv('CHROMIUM_EXECUTABLE'))
    put(root/'QA.json',json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    report=(f"Сохранил все {result['unique_programmes']} программы и {result['institutions']} учебных заведений. Сайт открывает полный каталог двойным щелчком по index.html: без Python, внешних шрифтов и запросов к серверам. Исправил выход кнопок за край экрана на 320 px, поиск отделений на карте, сброс подбора и копирование контактов.\n\n"
      "В каталоге можно искать по учреждению, направлению или коду и сочетать поиск с фильтрами по типу учреждения, городу и предмету ЕГЭ. ☆ сохраняет программу в «Мои выбранные варианты», ⇄ сравнивает две или три. В «Подробнее» отдельно копируются адрес и контакты комиссии.\n\n"
      f"Проверил HTML, CSS, JavaScript, локальные ссылки, все {result['unique_programmes']} карточки и работу сайта в Chromium на ширинах от 320 до 1440 px. Избранное сохраняется после перезагрузки; ошибок консоли и загрузки ресурсов в тестах не было. Распакуй весь ZIP и открой index.html.")
    put(root/'ОТЧЁТ.txt',report+'\n');output(root,dst)
    if report_file:put(Path(report_file),report+'\n')
    return result
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('root',type=Path);a.add_argument('dst',type=Path)
    a.add_argument('--browser',default=os.getenv('CHROMIUM_EXECUTABLE'));a.add_argument('--report',type=Path);args=a.parse_args()
    build(args.root,args.dst,args.browser,args.report)
