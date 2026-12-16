"""점 섬 문자 → 글꼴 파일 (TTF)

점 섬의 한 세대를 골라, 그 세대에 쓰인 글자를 그대로 글꼴로 만든다. 모양은 손대지 않는다.
  - 말 12개: 한글로 '숲', '나무', '큰 불' … 을 치면 점 섬의 말로 바뀐다 (calt · liga)
  - 말이 되는 합성어(불바다, 산불, 바닷물 …)는 AI의 말 두 개를 이어 쓴 모양으로 바뀐다
  - 말로 바뀌는 건 낱말일 때만: 띄어 쓴 말, 또는 말 + 조사(숲에, 불이, 바다에서 …)
    산책의 '산', 물건의 '물'처럼 다른 낱말 속 음절은 평소 한글 그대로 (KS X 1001 2,350자, Pretendard)
  - 글자 하나하나는 사용자 영역 U+E000부터 (태어난 순서). 영문 자판은 건드리지 않는다

두 가지 모양:
  Line — 획만
  Grid — 획 + 3×3 점

사용: python tools/make_font.py [--gen N] [--out docs/font]
필요: fonttools, skia-pathops, tools/fonts/hangul-base.ttf (make_hangul_base.py로 한 번 생성)
"""
import argparse, json, math, os
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
import pathops

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
KO = {'forest': '숲', 'tree': '나무', 'water': '물', 'sea': '바다', 'fire': '불', 'big fire': '큰 불', 'volcano': '화산',
      'mountain': '산', 'person': '사람', 'crowd': '군중', 'house': '집', 'village': '마을'}
ORDER = ['forest', 'tree', 'water', 'sea', 'fire', 'big fire', 'volcano', 'mountain', 'person', 'crowd', 'house', 'village']
# 말이 되는 합성어: 한글 표기 → 이어 쓸 말 (AI의 조합 방식 그대로 이어 쓰기, 말 하나는 글자 3개까지)
COMPOUND = {'불바다': ['fire', 'sea'], '물바다': ['water', 'sea'], '바닷물': ['sea', 'water'], '산불': ['mountain', 'fire'],
            '물불': ['water', 'fire'], '큰불': ['big fire'], '산사람': ['mountain', 'person'], '산마을': ['mountain', 'village'],
            '나무집': ['tree', 'house']}
# 말 뒤에 붙어도 말로 바뀌는 조사 (조사 뒤에 한글이 더 이어지면 바뀌지 않음)
PARTICLES = ['에서', '으로', '에게', '까지', '부터', '처럼', '보다', '마다', '이랑', '하고', '에는', '에도', '이나', '이다', '만큼',
             '은', '는', '이', '가', '을', '를', '에', '의', '도', '과', '와', '로', '만', '랑', '야']
PUA = 0xE000

UPM, ADV, SPACE = 1000, 800, 320
PAD, GAP = 130, 270            # 점 위치: 130, 400, 670
STROKE = 92                    # 획 굵기
DOT = 26                       # Grid 점 반지름
BASE = 40                      # 맨 아래 점 높이


def pt(d):
    i = '123456789'.index(d)
    return PAD + (i % 3) * GAP, BASE + (2 - i // 3) * GAP     # 1·2·3 이 위 줄


def capsule(p, a, b, r, seg=10):
    (x1, y1), (x2, y2) = a, b
    ang = math.atan2(y2 - y1, x2 - x1)
    pts = []
    for k in range(seg + 1):                       # b 쪽 반원
        t = ang - math.pi / 2 + math.pi * k / seg
        pts.append((x2 + r * math.cos(t), y2 + r * math.sin(t)))
    for k in range(seg + 1):                       # a 쪽 반원
        t = ang + math.pi / 2 + math.pi * k / seg
        pts.append((x1 + r * math.cos(t), y1 + r * math.sin(t)))
    p.moveTo(pts[0])
    for q in pts[1:]:
        p.lineTo(q)
    p.closePath()


def circle(p, c, r, seg=16):
    pts = [(c[0] + r * math.cos(2 * math.pi * k / seg), c[1] + r * math.sin(2 * math.pi * k / seg)) for k in range(seg)]
    p.moveTo(pts[0])
    for q in pts[1:]:
        p.lineTo(q)
    p.closePath()


def outline(mark, grid):
    path = pathops.Path()
    pen = path.getPen()
    if mark:
        for st in mark.split('.'):
            capsule(pen, pt(st[0]), pt(st[1]), STROKE / 2)
    if grid:
        used = set(c for st in (mark.split('.') if mark else []) for c in st)
        for d in '123456789':
            if d not in used:
                circle(pen, pt(d), DOT)
    path.simplify(fix_winding=True, keep_starting_points=False)
    tt = TTGlyphPen(None)
    path.draw(tt)
    return tt.glyph()


def snapshot(gen=None):
    s = json.load(open(os.path.join(ROOT, 'docs/data/dots/summary.json'), encoding='utf-8'))
    G = [g for g in s['gens'] if 'd3' in g['islands']]
    if gen:
        G = [g for g in G if g['gen'] <= gen]
    sc = s['meta']['scenes']
    words = {en: G[-1]['islands']['d3']['words'][sc[en]] for en in ORDER}
    # 글자: 태어난 순서 (지금 모양이 끊기지 않고 이어진 첫 세대)
    def has(g, m):
        return any(m in w.split(' ') for w in g['islands']['d3']['words'].values())
    marks = []
    for en in ORDER:
        for m in words[en].split(' '):
            if m not in marks:
                marks.append(m)
    born = {}
    for m in marks:
        i = len(G) - 1
        while i > 0 and has(G[i - 1], m):
            i -= 1
        born[m] = G[i]['gen']
    first = {m: i for i, m in enumerate(marks)}
    marks.sort(key=lambda m: (born[m], first[m]))
    return G[-1]['gen'], G[-1]['at'], words, marks, born


def build(style, gen, at, words, marks, out):
    from fontTools.ttLib import TTFont
    from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent
    grid = style == 'Grid'
    base = TTFont(os.path.join(HERE, 'fonts', 'hangul-base.ttf'))
    bcmap = base.getBestCmap()
    names = list(base.getGlyphOrder())
    glyphs = {n: base['glyf'][n] for n in names}
    adv = {n: base['hmtx'][n][0] for n in names}
    cmap = dict(bcmap)
    glyphs['.notdef'] = outline('', True); adv['.notdef'] = ADV
    gname = {}
    for i, m in enumerate(marks):
        n = f'g{i + 1:02d}'
        gname[m] = n
        names.append(n); glyphs[n] = outline(m, grid); adv[n] = ADV
        cmap[PUA + i] = n
    def comp(n, ms):
        g = Glyph(); g.numberOfContours = -1; g.components = []
        for k, m in enumerate(ms):
            c = GlyphComponent(); c.glyphName = gname[m]; c.x = k * ADV; c.y = 0; c.flags = 0x4 if k == 0 else 0
            g.components.append(c)
        names.append(n); glyphs[n] = g; adv[n] = ADV * len(ms)
    wname, seqs = {}, []
    for en in ORDER:
        n = 'w_' + en.replace(' ', '')
        wname[en] = n
        comp(n, words[en].split(' '))
        seqs.append((KO[en], n))
    for ko, parts in COMPOUND.items():
        ms = [m for en in parts for m in words[en].split(' ')]
        if len(ms) > 3:
            continue                              # 말은 글자 3개까지 (실험 규칙)
        n = 'c_' + '_'.join(p.replace(' ', '') for p in parts)
        if len(parts) == 1:
            seqs.append((ko, wname[parts[0]])); continue
        comp(n, ms)
        seqs.append((ko, n))
    def gl(c):
        if c == ' ':
            return 'space'
        n = f'uni{ord(c):04X}'
        assert ord(c) in bcmap, c
        return n
    hangul = [n for n in names if n.startswith('uni')]
    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics({n: (adv[n], 0) for n in names})
    fb.setupHorizontalHeader(ascent=952, descent=-241)
    fam = 'Oneul Forest Dots'
    fb.setupNameTable({'familyName': fam, 'styleName': style, 'uniqueFontIdentifier': f'{fam} {style} gen{gen}',
                       'fullName': f'{fam} {style}', 'psName': f'OneulForestDots-{style}', 'version': f'Version 1.{gen:03d}',
                       'copyright': 'Glyph shapes: AI agents of Oneul Forest (dot island 3). Hangul: Copyright © 2023 Kil Hyung-jin (Pretendard), SIL OFL 1.1',
                       'designer': '점 섬 3의 AI들 (오늘의 숲) · 정리 이정찬',
                       'description': f'점 섬 3 {gen}세대에 쓰인 글자를 손대지 않고 옮긴 글꼴. 한글로 숲·나무·물·바다·불·큰 불·화산·산·사람·군중·집·마을과 합성어(불바다·산불·바닷물 등)를 치면 낱말일 때만 점 섬의 말로 바뀐다.',
                       'licenseDescription': 'SIL Open Font License 1.1', 'licenseInfoURL': 'https://openfontlicense.org'})
    fb.setupOS2(sTypoAscender=952, sTypoDescender=-241, usWinAscent=980, usWinDescent=260, achVendID='OFST')
    fb.setupPost()
    # 바꾸기 규칙: 긴 것부터, 낱말일 때만
    parts = [[gl(c) for c in p] for p in PARTICLES]
    multi = [p for p in parts if len(p) > 1]
    single = sorted(set(p[0] for p in parts if len(p) == 1))
    fea = ['languagesystem DFLT dflt;', 'languagesystem hang dflt;',
           '@H = [' + ' '.join(hangul) + '];', '@P1 = [' + ' '.join(single) + '];']
    look = []
    for i, (ko, n) in enumerate(sorted(seqs, key=lambda x: -len(x[0]))):
        g = [gl(c) for c in ko]
        L, C = f'L{i:02d}', f'C{i:02d}'
        fea.append(f'lookup {L} {{ sub {" ".join(g)} by {n}; }} {L};')
        mk = ' '.join(x + "'" for x in g)
        mk1 = f"{g[0]}' lookup {L} " + ' '.join(x + "'" for x in g[1:])
        r = [f'  ignore sub @H {mk};']
        for p in multi:
            r.append(f'  ignore sub {mk} {" ".join(p)} @H;')
            r.append(f'  sub {mk1} {" ".join(p)};')
        r.append(f'  ignore sub {mk} @P1 @H;')
        r.append(f'  sub {mk1} @P1;')
        r.append(f'  ignore sub {mk} @H;')
        r.append(f'  sub {mk1};')
        fea.append(f'lookup {C} {{\n' + '\n'.join(r) + f'\n}} {C};')
        look.append(C)
    refs = ' '.join(f'lookup {c};' for c in look)
    fea += [f'feature calt {{ {refs} }} calt;', f'feature liga {{ {refs} }} liga;']
    addOpenTypeFeaturesFromString(fb.font, '\n'.join(fea))
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, f'OneulForestDots-{style}.ttf')
    fb.save(path)
    return path, gname, wname


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--gen', type=int)
    ap.add_argument('--out', default=os.path.join(ROOT, 'docs/font'))
    a = ap.parse_args()
    gen, at, words, marks, born = snapshot(a.gen)
    for style in ('Line', 'Grid'):
        path, gname, wname = build(style, gen, at, words, marks, a.out)
        print('저장', path, os.path.getsize(path), 'bytes')
    letters = 'abcdefghijklmnopqrstuvwxyz'
    info = {'gen': gen, 'at': at,
            'letters': [{'key': letters[i], 'pua': f'U+{PUA + i:04X}', 'mark': m, 'born': born[m], 'words': [KO[en] for en in ORDER if m in words[en].split(' ')]} for i, m in enumerate(marks)],
            'words': [{'ko': KO[en], 'en': en, 'msg': words[en], 'keys': ''.join(letters[marks.index(m)] for m in words[en].split(' '))} for en in ORDER],
            'compounds': [{'ko': ko, 'parts': [KO[en] for en in parts], 'msg': ' '.join(words[en] for en in parts),
                           'keys': ''.join(letters[marks.index(m)] for en in parts for m in words[en].split(' '))}
                          for ko, parts in COMPOUND.items() if sum(len(words[en].split(' ')) for en in parts) <= 3],
            'pua': f'U+{PUA:04X}–U+{PUA + len(marks) - 1:04X}'}
    json.dump(info, open(os.path.join(a.out, 'font.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'{gen}세대 · 글자 {len(marks)}자 · 말 {len(ORDER)}개')


if __name__ == '__main__':
    main()
