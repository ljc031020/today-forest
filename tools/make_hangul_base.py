"""글꼴 바탕용 한글 (한 번만 실행)

Pretendard Regular(OFL 1.1)에서 KS X 1001 한글 2,350자만 잘라 TrueType 곡선, UPM 1000으로 바꿔
tools/fonts/hangul-base.ttf 로 저장한다. make_font.py가 이 파일의 한글을 '평소 글자'로 쓴다.
— 말이 아닌 자리(산책의 '산', 물건의 '물')는 보통 한글로 보이게 하려는 것.

사용: python tools/make_hangul_base.py <Pretendard-Regular.otf>
"""
import sys, os
from fontTools.ttLib import TTFont
from fontTools import subset
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from fontTools.fontBuilder import FontBuilder

HERE = os.path.dirname(os.path.abspath(__file__))
src = sys.argv[1]
chars = []
for a in range(0xB0, 0xC9):
    for b in range(0xA1, 0xFF):
        try:
            c = bytes([a, b]).decode('euc-kr')
        except UnicodeDecodeError:
            continue
        if '가' <= c <= '힣':
            chars.append(c)
f = TTFont(src)
cmap = f.getBestCmap()
gs = f.getGlyphSet()
scale = 1000 / f['head'].unitsPerEm
names, glyphs, hmtx, cm = ['.notdef', 'space'], {}, {}, {32: 'space'}
glyphs['.notdef'] = TTGlyphPen(None).glyph(); hmtx['.notdef'] = (500, 0)
glyphs['space'] = TTGlyphPen(None).glyph(); hmtx['space'] = (round(f['hmtx'][cmap[32]][0] * scale), 0)
for c in chars:
    n = f'uni{ord(c):04X}'
    g = gs[cmap[ord(c)]]
    tt = TTGlyphPen(None)
    g.draw(TransformPen(Cu2QuPen(tt, max_err=1.0, reverse_direction=True), (scale, 0, 0, scale, 0, 0)))
    names.append(n); glyphs[n] = tt.glyph(); hmtx[n] = (round(g.width * scale), 0); cm[ord(c)] = n
fb = FontBuilder(1000, isTTF=True)
fb.setupGlyphOrder(names); fb.setupCharacterMap(cm); fb.setupGlyf(glyphs)
fb.setupHorizontalMetrics(hmtx); fb.setupHorizontalHeader(ascent=952, descent=-241)
fb.setupNameTable({'familyName': 'Hangul Base', 'styleName': 'Regular',
                   'copyright': 'Copyright © 2023 Kil Hyung-jin (Pretendard). SIL Open Font License 1.1'})
fb.setupOS2(); fb.setupPost()
out = os.path.join(HERE, 'fonts', 'hangul-base.ttf')
fb.save(out)
print(len(chars), '자', os.path.getsize(out), 'bytes', '→', out)
