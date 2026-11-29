# -*- coding: utf-8 -*-
"""시몬골프피팅 칼럼 재구축 빌더 (2026-11-30)
- content/*.py 의 POSTS 를 읽어 /blog/{slug}/index.html 생성
- 네이버 블로그 사진을 내려받아 본문 배치({{img}}, {{gallery}})
- blog/index.html, sitemap.xml, rss.xml, llms.txt, llms-full.txt 갱신
"""
import os, re, json, html, io, sys, importlib, urllib.request, datetime
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://leesimon9923-lab.github.io/simon-golf-fitting'
BLOG = os.path.join(ROOT, 'blog')
IMG = os.path.join(BLOG, 'img')
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
TODAY = '2026-11-30'
CATS = ['골프 피팅 칼럼', '샤프트·시타', '리샤프팅·맞춤 제작', '그립 교체', '암락퍼터', '클럽 수리', '매장 소식']

SRC = json.load(open(os.path.join(ROOT, '_gen3', 'blog_posts_all.json'), encoding='utf-8'))
BY_LOG = {p['logno']: p for p in SRC}
SKIP = set(json.load(open(os.path.join(ROOT, '_gen3', 'skipimgs.json'), encoding='utf-8')))


def esc(s):
    return html.escape(s, quote=True)


def load_posts():
    posts = []
    cdir = os.path.join(ROOT, '_gen3', 'content')
    for fn in sorted(os.listdir(cdir)):
        if not fn.endswith('.py'):
            continue
        mod = importlib.import_module('content.' + fn[:-3]) if False else None
        path = os.path.join(cdir, fn)
        ns = {}
        exec(open(path, encoding='utf-8').read(), ns)
        posts.extend(ns['POSTS'])
    return posts


def fetch_img(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Referer': 'https://blog.naver.com/'})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read()


def save_img(data, dest, width=900):
    im = Image.open(io.BytesIO(data))
    if im.mode != 'RGB':
        im = im.convert('RGB')
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    im.save(dest, 'JPEG', quality=82, optimize=True, progressive=True)


def post_images(log):
    """(url, index) 목록"""
    p = BY_LOG.get(log)
    if not p:
        return []
    out, seen, i = [], set(), 0
    for b in p['blocks']:
        if b['t'] != 'img':
            continue
        src = b.get('src', '')
        if not src or 'pstatic.net' not in src or src in seen:
            continue
        seen.add(src)
        i += 1
        out.append((src, i))
    return out


CARD_HASH = '9562dc0cca02db29c10d88b97bba0f9d'  # 옛 주소·개인 메일이 찍힌 명함


def ensure_images(log):
    got = []
    d = os.path.join(IMG, log)
    fresh = not (os.path.isdir(d) and os.listdir(d))
    os.makedirs(d, exist_ok=True)
    items = post_images(log)
    # 새로 옮기는 글은 사진을 8장까지만 (페이지 무게·저장소 크기)
    if fresh:
        items = items[:6]
    for src, i in items:
        if '%s/%02d' % (log, i) in SKIP:
            continue
        dest = os.path.join(d, '%02d.jpg' % i)
        if not (os.path.exists(dest) and os.path.getsize(dest) > 3000):
            try:
                save_img(fetch_img(src), dest)
            except Exception as e:
                print('  ! img fail', log, i, e)
                continue
        else:
            import hashlib
            if hashlib.md5(open(dest, 'rb').read()).hexdigest() == CARD_HASH:
                os.remove(dest)
                continue
        got.append('%s/%02d.jpg' % (log, i))
    return got


def make_card(rel):
    """목록 카드용 작은 이미지 (480px)"""
    if not rel:
        return None
    log = rel.split('/')[0]
    dest_rel = '%s/card.jpg' % log
    dest = os.path.join(IMG, dest_rel)
    src = os.path.join(IMG, rel)
    if os.path.exists(dest) and os.path.getmtime(dest) >= os.path.getmtime(src):
        return dest_rel
    try:
        im = Image.open(src)
        if im.width > 480:
            im = im.resize((480, round(im.height * 480 / im.width)), Image.LANCZOS)
        im.convert('RGB').save(dest, 'JPEG', quality=80, optimize=True, progressive=True)
        return dest_rel
    except Exception as e:
        print('  ! card fail', rel, e)
        return None


def figure(path, h1):
    return ('<figure><img src="../img/%s" alt="%s 작업 사진" loading="lazy"></figure>'
            % (path, esc(h1)))


def small(rel):
    """갤러리용 480px 이미지"""
    log, name = rel.split('/')
    dest_rel = '%s/g%s' % (log, name)
    dest = os.path.join(IMG, dest_rel)
    src = os.path.join(IMG, rel)
    if os.path.exists(dest) and os.path.getmtime(dest) >= os.path.getmtime(src):
        return dest_rel
    try:
        im = Image.open(src)
        if im.width > 480:
            im = im.resize((480, round(im.height * 480 / im.width)), Image.LANCZOS)
        im.convert('RGB').save(dest, 'JPEG', quality=78, optimize=True, progressive=True)
        return dest_rel
    except Exception as e:
        print('  ! small fail', rel, e)
        return rel


def gallery(paths, h1):
    inner = ''.join('<img src="../img/%s" alt="%s 작업 사진" loading="lazy">' % (small(p), esc(h1)) for p in paths)
    return '<div class="gal">%s</div>' % inner


HEAD = '''<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{url}">
<link rel="alternate" type="application/rss+xml" title="시몬골프피팅 칼럼·블로그 RSS" href="{site}/rss.xml">
<meta property="og:type" content="article">
<meta property="og:site_name" content="시몬골프피팅">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{image}">
<meta property="og:locale" content="ko_KR">
<meta name="twitter:card" content="summary_large_image">
<link rel="preconnect" href="https://cdn.jsdelivr.net">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.min.css">
<link rel="stylesheet" href="../blog.css?v=20261130b">
<script type="application/ld+json">
{ld}
</script>
<script type="application/ld+json">
{breadcrumb}
</script>
</head>
<body>
<header class="top solid">
  <div class="wrap">
    <a class="logo" href="../../"><i>S</i>시몬골프피팅</a>
    <nav>
      <a href="../../#why">여긴 뭐야?</a>
      <a href="../../#process">피팅 과정</a>
      <a href="../../#price">가격</a>
      <a href="../../blog/">칼럼·블로그</a>
      <a href="../../faq/">청주 피팅 FAQ</a>
      <a href="../../#location">오시는 길</a>
    </nav>
  </div>
</header>
<main class="article">
  <div class="wrap">
    <nav class="crumb"><a href="../../">홈</a> › <a href="../">칼럼·블로그</a> › <span>{cat}</span></nav>
    <article>
      <p class="cat">{cat}</p>
      <h1>{h1}</h1>
      <p class="meta"><time datetime="{date}">{date_dot}</time> · 시몬골프피팅 이심온</p>
      <div class="prose">
{body}
      </div>
      <p class="origin">{origin}</p>
{related}
{cta}
    </article>
  </div>
</main>
<footer>
  <div class="wrap">
    <p><b>시몬골프피팅</b> · 대표 이심온 · 충북 청주시 흥덕구 백봉로 214 2층 · 010-7173-4723</p>
    <p><a href="../../">홈</a> · <a href="../../faq/">청주 피팅 FAQ</a> · <a href="../../blog/">칼럼·블로그 전체</a> · <a href="https://www.youtube.com/@%EC%8B%9C%EB%AA%AC%EA%B3%A8%ED%94%84%ED%94%BC%ED%8C%85" rel="noopener">유튜브</a> · <a href="https://blog.naver.com/siganbuza" rel="noopener">네이버 블로그</a></p>
    <p>최종 업데이트: 2026년 11월 30일</p>
  </div>
</footer>
</body>
</html>
'''

CTA = '''<aside class="cta">
  <p class="label">시몬골프피팅</p>
  <h2>내 클럽, 한 번 재보고 결정하세요.</h2>
  <p>{text}</p>
  <div class="btns">
    <a class="btn blue" href="tel:01071734723">010-7173-4723 전화하기</a>
    <a class="btn line" href="https://map.naver.com/p/search/%EC%8B%9C%EB%AA%AC%EA%B3%A8%ED%94%84%ED%94%BC%ED%8C%85" rel="noopener">네이버 지도 · 예약</a>
  </div>
  <p class="addr">충북 청주시 흥덕구 백봉로 214 2층 · 월~토 10:30~19:30 (일요일 예약제)</p>
</aside>'''

CTA_DEFAULT = ('GC쿼드 측정 시타 3만 원, 그날 샤프트나 작업을 하시면 시타비는 차감됩니다. '
               '점보맥스 그립 시타는 무료입니다.<br>궁금한 점은 전화나 문자로 편하게 물어보세요.')


def related_block(cards):
    return '''<section class="related">
  <h2>함께 보면 좋은 글</h2>
  <div class="grid">
%s
  </div>
</section>''' % '\n'.join(cards)


def card_html(p, prefix=''):
    thumb = p.get('card') or p['thumb']
    if thumb:
        th = '<div class="thumb"><img src="%simg/%s" alt="%s" loading="lazy"></div>' % (prefix, thumb, esc(p['h1']))
    else:
        th = '<div class="thumb ph"><span>%s</span></div>' % esc(p['cat'])
    y, m, d = p['date'].split('-')
    return ('<a class="pcard" href="%s%s/">\n%s\n<div class="in"><span class="c">%s</span><h3>%s</h3>'
            '<p>%s</p><time datetime="%s">%s.%s.%s</time></div>\n</a>'
            % (prefix, p['slug'], th, esc(p['cat']), esc(p['h1']), esc(p['sum']), p['date'], y, m, d))


def build():
    posts = load_posts()
    DEFAULT_RELATED = {
        'driver-length-diagnosis': ['driver-length-caution', 'amateur-driver-length', 'driver-loft'],
        'ventus-spec-check': ['ventus-tr', 'miyoyama-shaft', 'shaft-5s-vs-6s'],
        'jumbomax-grip-diagnosis': ['jumbomax-grip', 'grip-thickness', 'caviar-cyclone-grip'],
        'shaft-5s-vs-6s': ['ventus-spec-check', 'iron-shaft-40', 'driver-length-diagnosis'],
        'driver-loft-9-vs-105': ['driver-loft', 'driver-sleeve', 'driver-length-diagnosis'],
    }
    ORIG = {b['slug'] for b in json.load(open(os.path.join(ROOT, '_gen3', 'legacy_built.json'), encoding='utf-8'))}
    for p in posts:
        if not p.get('related'):
            p['related'] = DEFAULT_RELATED.get(p['slug'], [])
    slugs = {p['slug'] for p in posts}
    assert len(slugs) == len(posts), 'duplicate slug'
    for p in posts:
        p.setdefault('kw', [])
        p['imgs'] = []
        for log in p.get('imgs_from') or p['logs']:
            p['imgs'] += ensure_images(log)
        cap = 24 if p['slug'] in ORIG else 12
        if len(p['imgs']) > cap:
            p['imgs'] = p['imgs'][:cap]
        p['thumb'] = p.get('thumb_img') or (p['imgs'][0] if p['imgs'] else None)
        p['card'] = make_card(p['thumb']) if p['thumb'] else None
    for p in posts:
        body = p['body']
        used = 0
        # {{img}} sequential
        def sub_img(m):
            nonlocal used
            if used < len(p['imgs']):
                f = figure(p['imgs'][used], p['h1'])
                used += 1
                return f
            return ''
        body = re.sub(r'\{\{img\}\}', sub_img, body)
        rest = p['imgs'][used:]
        if '{{gallery}}' in body:
            body = body.replace('{{gallery}}', gallery(rest, p['h1']) if rest else '')
        elif rest:
            body += '\n<h2>작업 사진</h2>\n' + gallery(rest, p['h1'])
        y, m, d = p['date'].split('-')
        url = '%s/blog/%s/' % (SITE, p['slug'])
        ld = {
            "@context": "https://schema.org", "@type": "BlogPosting",
            "headline": p['h1'], "description": p['desc'],
            "datePublished": '%sT%s:00+09:00' % (p['date'], p.get('time', '10:00')),
            "dateModified": '%sT09:00:00+09:00' % TODAY,
            "inLanguage": "ko-KR", "articleSection": p['cat'],
            "keywords": ', '.join(p['kw']),
            "image": '%s/blog/img/%s' % (SITE, p['thumb']) if p['thumb'] else SITE + '/img/owner.jpg',
            "mainEntityOfPage": {"@type": "WebPage", "@id": url},
            "url": url,
            "author": {"@type": "Person", "name": "이심온", "jobTitle": "시몬골프피팅 대표"},
            "publisher": {"@type": "SportingGoodsStore", "name": "시몬골프피팅", "url": SITE + '/',
                          "telephone": "+82-10-7173-4723",
                          "address": {"@type": "PostalAddress", "streetAddress": "백봉로 214 2층",
                                      "addressLocality": "청주시 흥덕구", "addressRegion": "충청북도",
                                      "addressCountry": "KR"}},
        }
        bc = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "시몬골프피팅", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": "칼럼·블로그", "item": SITE + "/blog/"},
            {"@type": "ListItem", "position": 3, "name": p['h1'], "item": url}]}
        rel = [x for x in posts if x['slug'] in p.get('related', [])]
        rel = rel[:3]
        rel_html = related_block([card_html(r, '../') for r in rel]) if rel else ''
        orig = p.get('origin') or []
        if not orig and p['logs']:
            orig = ['https://blog.naver.com/siganbuza/' + p['logs'][0]]
        if len(orig) > 1:
            origin_txt = ('이 글은 시몬골프피팅이 운영하는 네이버 블로그의 작업 기록 여러 편을 홈페이지용으로 다시 정리한 것입니다. '
                          + ' · '.join('<a href="%s" rel="noopener nofollow">원문</a>' % o for o in orig[:4]))
        elif orig:
            origin_txt = ('이 글은 시몬골프피팅이 운영하는 <a href="%s" rel="noopener nofollow">네이버 블로그 원문</a>을 '
                          '홈페이지용 칼럼으로 다시 정리했습니다.' % orig[0])
        else:
            origin_txt = '이 글은 시몬골프피팅이 매장에서 직접 측정하고 작업한 내용을 정리한 칼럼입니다.'
        page = HEAD.format(
            title=esc(p['title']), desc=esc(p['desc']), url=url, site=SITE,
            image=ld['image'], ld=json.dumps(ld, ensure_ascii=False, indent=2),
            breadcrumb=json.dumps(bc, ensure_ascii=False, indent=2),
            cat=esc(p['cat']), h1=esc(p['h1']), date=p['date'], date_dot='%s.%s.%s' % (y, m, d),
            body=body.strip(), origin=origin_txt, related=rel_html,
            cta=CTA.format(text=p.get('cta') or CTA_DEFAULT))
        out = os.path.join(BLOG, p['slug'])
        os.makedirs(out, exist_ok=True)
        open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(page)
        print('wrote', p['slug'], len(p['imgs']), 'imgs', len(body), 'body')
    # 저장
    json.dump([{k: v for k, v in p.items() if k not in ('body', 'imgs')} |
               {'nimg': len(p['imgs'])} for p in posts],
              open(os.path.join(ROOT, '_gen3', 'built.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    return posts


def write_index(posts):
    posts = sorted(posts, key=lambda p: p['date'], reverse=True)
    catdesc = {
        '골프 피팅 칼럼': '샤프트·로프트·그립·길이에 대해 매장에서 확인한 내용을 숫자와 함께 정리했습니다.',
        '샤프트·시타': '입고 샤프트와 비교 시타 기록. 스펙과 실제 타구 데이터를 함께 봤습니다.',
        '리샤프팅·맞춤 제작': '샤프트 교체와 아이언 맞춤 제작, 라이각·로프트 조정 작업 기록.',
        '그립 교체': '그립별 감촉·무게·내구성과 교환 작업 과정, 손에 맞는 굵기를 고르는 기준.',
        '암락퍼터': '암락퍼터 제작·개조. 길이·로프트·라이각과 그립을 함께 바꾸는 작업.',
        '클럽 수리': '부러진 샤프트, 페럴, 슬리브, 퍼터 밴딩. 수리 가능 여부와 작업 과정.',
        '매장 소식': '매장 이전·장비·판매 안내와 시몬골프피팅을 고르는 기준.',
    }
    chips = ' '.join('<a href="#%d">%s</a>' % (i, c) for i, c in enumerate(CATS) if any(p['cat'] == c for p in posts))
    secs = []
    for i, c in enumerate(CATS):
        group = [p for p in posts if p['cat'] == c]
        if not group:
            continue
        cards = '\n'.join(card_html(p) for p in group)
        secs.append('''<section class="catsec" id="%d">
  <h2>%s <span>%d편</span></h2>
  <p class="desc">%s</p>
  <div class="grid">
%s
  </div>
</section>''' % (i, c, len(group), catdesc[c], cards))
    ld = {"@context": "https://schema.org", "@type": "Blog",
          "name": "시몬골프피팅 칼럼·블로그", "url": SITE + "/blog/", "inLanguage": "ko-KR",
          "publisher": {"@type": "SportingGoodsStore", "name": "시몬골프피팅", "url": SITE + "/"},
          "blogPost": [{"@type": "BlogPosting", "headline": p['h1'], "url": '%s/blog/%s/' % (SITE, p['slug']),
                        "datePublished": '%sT%s:00+09:00' % (p['date'], p.get('time', '10:00'))} for p in posts]}
    n = len(posts)
    page = '''<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>칼럼·블로그 | 청주 골프피팅 시몬골프피팅</title>
<meta name="description" content="청주 시몬골프피팅이 매장에서 직접 측정하고 작업한 기록. 드라이버 로프트·길이, 샤프트 강도, 그립, 리샤프팅·암락퍼터·클럽 수리 사례 {n}편.">
<link rel="canonical" href="{site}/blog/">
<link rel="alternate" type="application/rss+xml" title="시몬골프피팅 칼럼·블로그 RSS" href="{site}/rss.xml">
<meta property="og:type" content="website">
<meta property="og:site_name" content="시몬골프피팅">
<meta property="og:title" content="칼럼·블로그 | 청주 골프피팅 시몬골프피팅">
<meta property="og:description" content="말로 고르지 않습니다. 재보고 쓴 글만 올립니다. 샤프트·로프트·그립·길이 측정과 작업 기록 {n}편.">
<meta property="og:url" content="{site}/blog/">
<meta property="og:image" content="{site}/img/owner.jpg">
<meta property="og:locale" content="ko_KR">
<link rel="preconnect" href="https://cdn.jsdelivr.net">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.min.css">
<link rel="stylesheet" href="blog.css?v=20261130b">
<script type="application/ld+json">
{ld}
</script>
</head>
<body>
<header class="top solid">
  <div class="wrap">
    <a class="logo" href="../"><i>S</i>시몬골프피팅</a>
    <nav>
      <a href="../#why">여긴 뭐야?</a>
      <a href="../#process">피팅 과정</a>
      <a href="../#price">가격</a>
      <a href="../blog/">칼럼·블로그</a>
      <a href="../faq/">청주 피팅 FAQ</a>
      <a href="../#location">오시는 길</a>
    </nav>
  </div>
</header>
<main>
<div class="bhero">
  <div class="wrap">
    <p class="label">Column &amp; Blog</p>
    <h1>말로 고르지 않습니다.<br>재보고 쓴 글만 올립니다.</h1>
    <p>시몬골프피팅이 매장에서 직접 측정하고 작업한 내용을 정리했습니다. 샤프트·로프트·그립·길이, 어느 것 하나 감으로 정하지 않은 기록입니다.</p>
    <div class="chips">{chips}</div>
  </div>
</div>
<div class="wrap">
{secs}
</div>
</main>
<footer>
  <div class="wrap">
    <p><b>시몬골프피팅</b> · 대표 이심온 · 충북 청주시 흥덕구 백봉로 214 2층 · 010-7173-4723</p>
    <p><a href="../">홈</a> · <a href="../faq/">청주 피팅 FAQ</a> · <a href="https://www.youtube.com/@%EC%8B%9C%EB%AA%AC%EA%B3%A8%ED%94%84%ED%94%BC%ED%8C%85" rel="noopener">유튜브</a> · <a href="https://blog.naver.com/siganbuza" rel="noopener">네이버 블로그</a></p>
    <p>최종 업데이트: 2026년 11월 30일</p>
  </div>
</footer>
</body>
</html>
'''.format(n=n, site=SITE, ld=json.dumps(ld, ensure_ascii=False, indent=2), chips=chips, secs='\n'.join(secs))
    open(os.path.join(BLOG, 'index.html'), 'w', encoding='utf-8').write(page)
    print('index', n)


def write_sitemap(posts):
    rows = [('' + SITE + '/', TODAY), (SITE + '/faq/', '2026-11-29'), (SITE + '/blog/', TODAY)]
    for p in sorted(posts, key=lambda x: x['date'], reverse=True):
        rows.append(('%s/blog/%s/' % (SITE, p['slug']), max(p['date'], '2026-11-30')))
    xml = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, mod in rows:
        xml.append('  <url>\n    <loc>%s</loc>\n    <lastmod>%s</lastmod>\n  </url>' % (loc, mod))
    xml.append('</urlset>')
    open(os.path.join(ROOT, 'sitemap.xml'), 'w', encoding='utf-8').write('\n'.join(xml) + '\n')


def write_rss(posts):
    import email.utils
    posts = sorted(posts, key=lambda p: p['date'], reverse=True)
    now = datetime.datetime(2026, 11, 30, 9, 0)
    items = []
    for p in posts:
        dt = datetime.datetime.strptime(p['date'] + ' ' + p.get('time', '10:00'), '%Y-%m-%d %H:%M')
        items.append('''    <item>
      <title>%s</title>
      <link>%s/blog/%s/</link>
      <guid isPermaLink="true">%s/blog/%s/</guid>
      <pubDate>%s</pubDate>
      <description>%s</description>
      <category>%s</category>
    </item>''' % (esc(p['h1']), SITE, p['slug'], SITE, p['slug'],
                  email.utils.format_datetime(dt.replace(tzinfo=datetime.timezone(datetime.timedelta(hours=9)))),
                  esc(p['desc']), esc(p['cat'])))
    xml = '''<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>시몬골프피팅 칼럼·블로그</title>
    <link>%s/blog/</link>
    <atom:link href="%s/rss.xml" rel="self" type="application/rss+xml"/>
    <description>청주 시몬골프피팅이 매장에서 직접 측정하고 작업한 기록. 샤프트·로프트·그립·길이·암락퍼터·클럽 수리 %d편.</description>
    <language>ko-KR</language>
    <copyright>시몬골프피팅</copyright>
    <lastBuildDate>%s</lastBuildDate>
    <image>
      <url>%s/img/owner.jpg</url>
      <title>시몬골프피팅</title>
      <link>%s/</link>
    </image>
%s
  </channel>
</rss>
''' % (SITE, SITE, len(posts),
       email.utils.format_datetime(now.replace(tzinfo=datetime.timezone(datetime.timedelta(hours=9)))),
       SITE, SITE, '\n'.join(items))
    open(os.path.join(ROOT, 'rss.xml'), 'w', encoding='utf-8').write(xml)


def write_llms(posts):
    posts = sorted(posts, key=lambda p: p['date'], reverse=True)
    lines = []
    for c in CATS:
        g = [p for p in posts if p['cat'] == c]
        if not g:
            continue
        lines.append('\n### %s (%d편)' % (c, len(g)))
        for p in g:
            y, m, d = p['date'].split('-')
            lines.append('- %s — %s (%s.%s.%s) %s/blog/%s/' % (p['h1'], p['sum'], y, m, d, SITE, p['slug']))
    block = '\n'.join(lines)
    for fn, pat in (('llms.txt', r'## 칼럼·블로그 \(홈페이지\) \d+편'),
                    ('llms-full.txt', r'## 9\. 칼럼·블로그 \d+편 \(홈페이지\)')):
        path = os.path.join(ROOT, fn)
        s = open(path, encoding='utf-8').read()
        head = '## 칼럼·블로그 (홈페이지) %d편' % len(posts) if fn == 'llms.txt' else '## 9. 칼럼·블로그 %d편 (홈페이지)' % len(posts)
        m = re.search(pat, s)
        i = m.start()
        j = s.find('\n## ', i + 5)
        if j == -1:
            j = len(s)
        s = s[:i] + head + '\n- 전체 목록: ' + SITE + '/blog/\n' + block + '\n' + s[j:]
        s = s.replace('**34편**', '**%d편**' % len(posts))
        open(path, 'w', encoding='utf-8').write(s)
    # rss/블로그 설명의 편수는 각자 생성기에서 처리


if __name__ == '__main__':
    posts = build()
    write_index(posts)
    write_sitemap(posts)
    write_rss(posts)
    write_llms(posts)
    print('done', len(posts))
