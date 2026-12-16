# 닮음 측정용 글꼴 (부분집합)

`tools/likeness.py`가 기존 문자 207자를 그릴 때 쓰는 글꼴. 측정에 필요한 글자만 잘라 넣어서, 어느 컴퓨터(GitHub Actions 포함)에서 돌려도 같은 값이 나온다.

| 파일 | 원본 | 라이선스 |
|---|---|---|
| dejavu-sub.ttf | DejaVu Sans | Bitstream Vera / DejaVu 라이선스 (자유 이용) |
| cjk-sub.otf | Noto Sans CJK Medium | SIL Open Font License 1.1 |
| runic.ttf | Noto Sans Runic | SIL Open Font License 1.1 (OFL-runic.txt) |

# 글꼴 바탕 한글

| 파일 | 원본 | 라이선스 |
|---|---|---|
| hangul-base.ttf | Pretendard Regular, KS X 1001 한글 2,350자 (`make_hangul_base.py`) | SIL Open Font License 1.1 (OFL-pretendard.txt) |

`make_font.py`가 만드는 점 섬 글꼴은 이 한글을 '평소 글자'로 넣고 OFL 1.1로 배포한다 (docs/font/OFL.txt).
