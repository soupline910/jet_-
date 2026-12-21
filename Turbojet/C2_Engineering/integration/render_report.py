"""Render the integrated Markdown to a Korean PDF. Requires markdown,weasyprint."""
from pathlib import Path
import markdown
from weasyprint import HTML

HERE=Path(__file__).resolve().parent
md=(HERE/'통합검토_KO.md').read_text(encoding='utf-8')
body=markdown.markdown(md,extensions=['tables','fenced_code'])
css='''
@page { size:A4; margin:16mm 14mm 17mm; @bottom-right { content:counter(page); font-size:8pt; color:#536575; } }
body { font-family:"Noto Sans CJK KR","Noto Sans CJK SC",sans-serif; font-size:9pt; line-height:1.6; color:#213441; }
h1 { font-size:20pt; line-height:1.35; color:#153650; }
h2 { font-size:13pt; color:#153650; margin-top:6mm; break-after:avoid; }
h3 { font-size:10.5pt; color:#365a72; break-after:avoid; }
p { orphans:3; widows:3; }
table { border-collapse:collapse; width:100%; font-size:8pt; margin:3mm 0; table-layout:fixed; }
th,td { border:0.4pt solid #bbcad4; padding:1.6mm; vertical-align:top; overflow-wrap:anywhere; }
th { background:#e8eff5; color:#153650; }
thead { display:table-header-group; }
tr { break-inside:avoid; }
img { max-width:100%; max-height:135mm; object-fit:contain; }
code { font-size:8pt; overflow-wrap:anywhere; }
pre { white-space:pre-wrap; background:#f0f3f6; padding:3mm; }
a { color:#245981; text-decoration:none; overflow-wrap:anywhere; }
li { margin:.8mm 0; }
'''
html='<!doctype html><html lang="ko"><meta charset="utf-8"><title>터보제트 C2 통합 검토</title><style>'+css+'</style><body>'+body+'</body></html>'
HTML(string=html,base_url=str(HERE)).write_pdf(HERE.parent/'터보제트_C2_통합검토.pdf')
print('PDF written; engineering review, not fabrication release')
