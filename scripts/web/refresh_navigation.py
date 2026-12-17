import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))


def main(argv: list[str] | None = None):
    argparse.ArgumentParser().parse_args(argv)
    from web.ui_theme import write_stylesheet
    write_stylesheet(ROOT / 'docs')
    subprocess.run([sys.executable, str(ROOT / 'scripts/web/extract_critical_css.py')], check=True)
    subprocess.run([sys.executable, '-c', '''
from pathlib import Path
from web.page_output import write_page
for path in sorted(Path("docs").glob("*.html")):
    write_page(path, path.read_text(encoding="utf-8"))
print("Đã đồng bộ shell cho mọi trang HTML")
'''], cwd=ROOT, env={**__import__('os').environ, 'PYTHONPATH': str(ROOT / 'src')}, check=True)
    subprocess.run([sys.executable, str(ROOT / 'src/web/site_assets.py'), '--refresh', 'docs', '--check'],
                   cwd=ROOT, check=True)


if __name__ == '__main__':
    main()
