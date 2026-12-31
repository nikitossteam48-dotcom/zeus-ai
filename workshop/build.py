"""Bundle the offline calculator without external tools."""
from pathlib import Path

root = Path(__file__).parent
page = (root / 'index.html').read_text(encoding='utf8')
for name in ['cost.js', 'ui.js']:
    script = (root / name).read_text(encoding='utf8')
    page = page.replace(f'<script src="{name}"></script>', f'<script>{script}</script>')
(root / 'ZEUS.html').write_text(page, encoding='utf8')
