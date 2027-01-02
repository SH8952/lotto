#!/usr/bin/env python3
"""새 회차를 index.html에 반영합니다. 종료 코드 0: 최신 상태, 2: 아직 데이터가 없거나 불완전"""
import collections, datetime as dt, json, os, re, sys, urllib.request
SRC = os.environ.get('LOTTO_SRC', 'https://raw.githubusercontent.com/smok95/lotto/main')
KST = dt.timezone(dt.timedelta(hours=9))
ALIAS = {'서울특별시': '서울', '경기도': '경기', '광주': '전남광주', '전남': '전남광주'}

def load(path):
    if SRC.startswith('http'):
        with urllib.request.urlopen(f'{SRC}/{path}', timeout=30) as r:
            return json.load(r)
    with open(os.path.join(SRC, path), encoding='utf-8') as f:
        return json.load(f)

def regions(path, count):
    if not count:
        return {}
    stores = load(path)
    def region(address):
        head = (address or '').split()
        head = head[0] if head else ''
        return '인터넷' if 'dhlottery' in head else ALIAS.get(head, head or '기타')
    if len(stores) != count:
        raise ValueError(f'{path}: 판매점 {len(stores)}건, 당첨 {count}건')
    return dict(collections.Counter(region(s.get('address')) for s in stores))

def round_data(x, n):
    nums = sorted(x['numbers'])
    date = (dt.date(2002, 12, 7) + dt.timedelta(weeks=n - 1)).isoformat()
    ok = (x['draw_no'] == n and x['date'].startswith(date) and len(set(nums)) == 6
          and all(1 <= v <= 45 for v in nums + [x['bonus_no']]) and x['bonus_no'] not in nums)
    if not ok:
        raise ValueError(f'{n}회 번호 또는 날짜가 올바르지 않습니다')
    a, b = x['divisions'][0], x['divisions'][1]
    c = x.get('winners_combination') or {}
    combo = [c.get('auto', 0), c.get('semi_auto', 0), c.get('manual', 0)]
    if sum(combo) != a['winners'] or b['winners'] <= 0 or b['prize'] <= 0:
        raise ValueError(f'{n}회 당첨 정보가 아직 완전하지 않습니다')
    info = {'w1': a['winners'], 'p1': a['prize'], 'w2': b['winners'], 'p2': b['prize'], 'c': combo,
            'r1': regions(f'winning-stores/{n}.json', a['winners']),
            'r2': regions(f'winning-stores/second/{n}.json', b['winners'])}
    return nums, x['bonus_no'], info

def main():
    now = os.environ.get('LOTTO_NOW')
    now = dt.datetime.fromisoformat(now) if now else dt.datetime.now(KST)
    expected = (now - dt.datetime(2002, 12, 7, 20, 45, tzinfo=KST)) // dt.timedelta(weeks=1) + 1
    html = open('index.html', encoding='utf-8', newline='').read()
    m = re.search(r'^const BASE=(.*),BONUS=(.*),INFO=(.*);$', html, re.M)
    base, bonus, info = (json.loads(g) for g in m.groups())
    have = len(base)
    if have >= expected:
        print(f'최신 상태입니다 ({have}회)')
        return 0
    added = []
    try:
        results = {x['draw_no']: x for x in load('results/all.json')}
        for n in range(have + 1, expected + 1):
            nums, b, e = round_data(results[n], n)
            base.append(nums); bonus.append(b); info[str(n)] = e
            added.append(n)
    except Exception as err:
        print(f'아직 반영할 수 없습니다: {err!r}')
    if added:
        j = lambda v: json.dumps(v, separators=(',', ':'), ensure_ascii=False)
        line = f'const BASE={j(base)},BONUS={j(bonus)},INFO={j(info)};'
        open('index.html', 'w', encoding='utf-8', newline='').write(html[:m.start()] + line + html[m.end():])
        with open('개발이력.md', 'a', encoding='utf-8') as f:
            for n in added:
                e = info[str(n)]
                f.write(f'\n## 자동 업데이트 {n}회 ({now:%Y-%m-%d %H:%M})\n'
                        f'- 당첨 번호 {", ".join(map(str, base[n-1]))} + 보너스 {bonus[n-1]}\n'
                        f'- 1등 {e["w1"]}게임, 2등 {e["w2"]}게임 (출처: github.com/smok95/lotto)\n')
        print('반영:', added)
    return 0 if len(base) >= expected else 2

if __name__ == '__main__':
    sys.exit(main())
