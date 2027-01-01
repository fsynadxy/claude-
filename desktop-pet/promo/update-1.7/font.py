"""Cuts the handwriting font down to the characters used in the film: python3 font.py <folder with the fontsource woff2 pieces>"""
import glob, io, os, sys
from fontTools.ttLib import TTFont
from fontTools import subset, merge
need = {ord(c) for f in ('film.html', 'timeline.json') for c in open(f).read() if ord(c) > 32}; tmp = []; seen = set()
for p in sorted(glob.glob(sys.argv[1] + '/*chinese-simplified*.woff2') + glob.glob(sys.argv[1] + '/*latin*.woff2')):
    f = TTFont(p); u = (set(f.getBestCmap()) & need) - seen
    if not u: continue
    o = subset.Options(); o.layout_features = []; o.drop_tables += ['GSUB', 'GPOS', 'GDEF', 'vhea', 'vmtx']; s = subset.Subsetter(o); s.populate(unicodes=u); s.subset(f); f.flavor = None; f.save(f'/tmp/_f{len(tmp)}.ttf'); tmp.append(f'/tmp/_f{len(tmp)}.ttf'); seen |= u
m = merge.Merger().merge(tmp); m.flavor = 'woff2'; m.save('assets/zhimangxing.woff2'); [os.remove(t) for t in tmp]
print(len(seen), 'characters', os.path.getsize('assets/zhimangxing.woff2') // 1024, 'KB; not in the font:', ''.join(sorted(chr(c) for c in need - seen if 0x3000 <= c < 0xff60)))
