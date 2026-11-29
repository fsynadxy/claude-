#!/usr/bin/env python3
"""Copy only the LXGW WenKai webfont chunks needed for the film's text (+ Cormorant Garamond italic)."""
import re, shutil, sys, os
SRC = sys.argv[1]          # extracted lxgw-wenkai-webfont package dir
CG = sys.argv[2]           # extracted @fontsource/cormorant-garamond package dir
OUT = os.path.join(os.path.dirname(__file__), '..', 'scene', 'fonts')
TEXT = '阳台午后完配乐角色场景原创立绘表情与动作差分代码绘制·ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 .()—-'
css = open(os.path.join(SRC, 'lxgwwenkai-regular.css'), encoding='utf-8').read()
blocks = re.findall(r'@font-face\s*{[^}]*}', css)
need = {ord(c) for c in TEXT}
out = []
for b in blocks:
    m = re.search(r'unicode-range:\s*([^;}]+)', b)
    url = re.search(r'url\(["\']?\.?/?([^"\')]+)["\']?\)', b).group(1)
    ranges = []
    for part in m.group(1).split(','):
        part = part.strip().replace('U+', '').replace('u+', '')
        if '-' in part:
            a, c = part.split('-'); ranges.append((int(a, 16), int(c, 16)))
        elif '?' in part:
            ranges.append((int(part.replace('?', '0'), 16), int(part.replace('?', 'f'), 16)))
        else:
            ranges.append((int(part, 16), int(part, 16)))
    hit = [cp for cp in need if any(a <= cp <= c for a, c in ranges)]
    if not hit:
        continue
    name = os.path.basename(url)
    shutil.copy(os.path.join(SRC, url.lstrip('./')), os.path.join(OUT, name))
    out.append(re.sub(r'url\([^)]*\)', f'url("{name}")', b).replace("'LXGW WenKai'", '"LXGW WenKai"'))
for f in ['cormorant-garamond-latin-500-italic.woff2']:
    shutil.copy(os.path.join(CG, 'files', f), os.path.join(OUT, f))
out.append('@font-face{font-family:"Cormorant Garamond";font-style:italic;font-weight:500;src:url("cormorant-garamond-latin-500-italic.woff2") format("woff2");}')
open(os.path.join(OUT, 'fonts.css'), 'w', encoding='utf-8').write('\n'.join(out) + '\n')
print(len(out), 'faces;', sorted(os.listdir(OUT)))
