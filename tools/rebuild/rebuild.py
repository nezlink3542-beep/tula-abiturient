"""Rebuild the directory from an original ZIP, then verify and pack it."""
from pathlib import Path,PurePosixPath
from zipfile import ZipFile
import argparse,stat
from stage1 import repair
from stage2 import extend
from stage3 import build
def unpack(archive,root):
    if root.exists() and any(root.iterdir()):raise ValueError('Укажи новую или пустую папку, чтобы не перезаписать свои файлы.')
    root.mkdir(parents=True,exist_ok=True)
    with ZipFile(archive) as z:
        if sum(i.file_size for i in z.infolist()) > 50*1024**2:raise ValueError('Неожиданный размер исходного проекта')
        for info in z.infolist():
            p=PurePosixPath(info.filename)
            if p.is_absolute() or '..' in p.parts or '\\' in info.filename or stat.S_ISLNK(info.external_attr>>16):raise ValueError('Недопустимый путь в архиве')
            output=root.joinpath(*p.parts)
            if info.is_dir():output.mkdir(parents=True,exist_ok=True);continue
            output.parent.mkdir(parents=True,exist_ok=True);output.write_bytes(z.read(info))
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('original_zip',type=Path);a.add_argument('workdir',type=Path);a.add_argument('output_zip',type=Path);a.add_argument('--browser');args=a.parse_args()
    work=args.workdir.resolve();unpack(args.original_zip,work);repair(work);extend(work);build(work,args.output_zip,args.browser)
