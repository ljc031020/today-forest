"""점 섬 문자 → 글꼴 파일 (TTF)

점 섬의 한 세대를 골라, 그 세대에 쓰인 글자를 그대로 글꼴로 만든다. 모양은 손대지 않는다.
  - 글자 하나하나: a, b, c … (태어난 순서) 에 들어간다
  - 말 12개: 한글로 '숲', '나무', '큰 불' … 을 치면 합자(liga)로 점 섬의 말이 나온다
  - 한 글자 말(숲·물·불·산·집)은 합자 없이 바로 나온다 — 합자를 안 켜는 앱에서도
  - 여러 글자 말을 이루는 나머지 음절은 혼자 치면 빈 3×3 점 = 아직 뜻이 없는 자리

두 가지 굵기 대신 두 가지 모양:
  Line — 획만
  Grid — 획 + 3×3 점

사용: python tools/make_font.py [--gen N] [--out docs/font]
필요: fonttools, skia-pathops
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
    grid = style == 'Grid'
    letters = 'abcdefghijklmnopqrstuvwxyz'
    names = ['.notdef', 'space']
    glyphs, adv, cmap = {}, {}, {32: 'space'}
    glyphs['.notdef'] = outline('', True); adv['.notdef'] = ADV
    glyphs['space'] = TTGlyphPen(None).glyph(); adv['space'] = SPACE
    gname = {}
    for i, m in enumerate(marks):
        n = f'g{i + 1:02d}'
        gname[m] = n
        names.append(n); glyphs[n] = outline(m, grid); adv[n] = ADV
        cmap[ord(letters[i])] = n
        cmap[ord(letters[i].upper())] = n
    # 말 = 글자들을 옆으로 붙인 겹글리프
    from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent
    wname = {}
    for en in ORDER:
        n = 'w_' + en.replace(' ', '')
        wname[en] = n
        ms = words[en].split(' ')
        g = Glyph(); g.numberOfContours = -1; g.components = []
        for k, m in enumerate(ms):
            c = GlyphComponent(); c.glyphName = gname[m]; c.x = k * ADV; c.y = 0; c.flags = 0x4 if k == 0 else 0
            g.components.append(c)
        names.append(n); glyphs[n] = g; adv[n] = ADV * len(ms)
    # 한 글자짜리 말(숲·물·불·산·집)은 합자 없이 바로 그 말로 — 합자를 안 켜는 앱에서도 나오게
    single = {KO[en]: wname[en] for en in ORDER if len(KO[en]) == 1}
    for c, n in single.items():
        cmap[ord(c)] = n
    # 빈 자리: 여러 글자 말을 이루는 나머지 한글 음절
    sylls = sorted(set(c for en in ORDER for c in KO[en] if c != ' ' and c not in single))
    for c in sylls:
        n = f'uni{ord(c):04X}'
        names.append(n); glyphs[n] = outline('', True); adv[n] = ADV; cmap[ord(c)] = n
    gl = lambda c: 'space' if c == ' ' else single.get(c, f'uni{ord(c):04X}')
    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics({n: (adv[n], 0) for n in names})
    fb.setupHorizontalHeader(ascent=860, descent=-140)
    fam = 'Oneul Forest Dots'
    fb.setupNameTable({'familyName': fam, 'styleName': style, 'uniqueFontIdentifier': f'{fam} {style} gen{gen}',
                       'fullName': f'{fam} {style}', 'psName': f'OneulForestDots-{style}', 'version': f'Version 0.{gen:03d}',
                       'designer': '점 섬 3의 AI들 (오늘의 숲) · 정리 이정찬',
                       'description': f'점 섬 3 {gen}세대에 쓰인 글자를 손대지 않고 옮긴 글꼴. 한글로 숲·나무·물·바다·불·큰 불·화산·산·사람·군중·집·마을을 치면 점 섬의 말이 나온다.'})
    fb.setupOS2(sTypoAscender=860, sTypoDescender=-140, usWinAscent=900, usWinDescent=160, achVendID='OFST')
    fb.setupPost()
    fb.setupDummyDSIG() if hasattr(fb, 'setupDummyDSIG') else None
    # 합자: 긴 것부터
    rules = []
    for en in sorted(ORDER, key=lambda e: -len(KO[e])):
        if len(KO[en]) == 1:
            continue
        seq = ' '.join(gl(c) for c in KO[en])
        rules.append(f'  sub {seq} by {wname[en]};')
    body = '\n'.join(rules)
    fea = f"""languagesystem DFLT dflt;
languagesystem hang dflt;
lookup WORDS {{
{body}
}} WORDS;
feature liga {{ lookup WORDS; }} liga;
feature rlig {{ lookup WORDS; }} rlig;
feature calt {{ lookup WORDS; }} calt;
"""
    addOpenTypeFeaturesFromString(fb.font, fea)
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
            'letters': [{'key': letters[i], 'mark': m, 'born': born[m], 'words': [KO[en] for en in ORDER if m in words[en].split(' ')]} for i, m in enumerate(marks)],
            'words': [{'ko': KO[en], 'en': en, 'msg': words[en], 'keys': ''.join(letters[marks.index(m)] for m in words[en].split(' '))} for en in ORDER]}
    json.dump(info, open(os.path.join(a.out, 'font.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'{gen}세대 · 글자 {len(marks)}자 · 말 {len(ORDER)}개')


if __name__ == '__main__':
    main()
