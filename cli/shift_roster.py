#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""排班表生成器（零依赖单文件）
把员工名单（姓名,每周最多小时,休息日）和班次填进去，自动生成一周排班表 + 工时统计 + 缺人告警。

用法：
  python shift_roster.py demo                     # 用内置示例跑一份
  python shift_roster.py run staff.csv            # 读员工 CSV 生成
  python shift_roster.py run staff.csv --shifts "早班,09:00,17:00,1;晚班,17:00,23:00,1" --out roster.csv
  python shift_roster.py run staff.csv --pro SRPRO-XXXX-YY

员工 CSV 列：name,max_hours,off_days（off_days 用 1-7 表示周一~周日，分号隔开，可空）
免费版最多 3 名员工；Pro 解锁码可解除人数限制（买断 ¥39，爱发电自动发码）。
"""
import csv, sys, os

DAYS = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']


def _mins(t):
    h, m = str(t).split(':')
    return int(h) * 60 + int(m)


def shift_hours(start, end):
    d = _mins(end) - _mins(start)
    if d <= 0:
        d += 1440
    return round(d / 60.0, 2)


def valid_pro(code):
    """Pro 码：SRPRO-XXXX-YY，字母数字，字符 ASCII 和能被 7 整除"""
    try:
        code = (code or '').strip().upper()
        if not code.startswith('SRPRO-'):
            return False
        parts = code.split('-')
        if len(parts) != 3 or len(parts[1]) < 4 or len(parts[2]) < 2:
            return False
        body = parts[1] + parts[2]
        if not body.isalnum():
            return False
        return sum(ord(c) for c in body) % 7 == 0
    except Exception:
        return False


def parse_shifts(spec):
    """'早班,09:00,17:00,1;晚班,17:00,23:00,1' -> [(name,start,end,need)]"""
    out = []
    for seg in (spec or '').split(';'):
        seg = seg.strip()
        if not seg:
            continue
        parts = [x.strip() for x in seg.split(',')]
        if len(parts) != 4:
            raise ValueError('班次格式应为 名称,开始,结束,人数 : %s' % seg)
        out.append((parts[0], parts[1], parts[2], max(1, int(parts[3]))))
    return out


def read_staff(path):
    staff = []
    with open(path, encoding='utf-8-sig', newline='') as f:
        for row in csv.DictReader(f):
            name = (row.get('name') or row.get('姓名') or '').strip()
            if not name:
                continue
            try:
                mx = float(row.get('max_hours') or row.get('每周最多小时') or 40)
            except Exception:
                mx = 40
            raw = (row.get('off_days') or row.get('休息日') or '').strip()
            off = set()
            for p in raw.replace('，', ';').replace(',', ';').split(';'):
                p = p.strip()
                if p.isdigit() and 1 <= int(p) <= 7:
                    off.add(int(p) - 1)
            staff.append({'name': name, 'max': mx, 'off': off, 'hours': 0.0, 'days': set(), 'picked': []})
    return staff


def schedule(staff, shifts, open_days=None):
    """贪心排班：每天每班按需填人，优先排工时最少的人；返回 (assign, gaps, overlaps)"""
    open_days = sorted(open_days if open_days is not None else range(7))
    shifts = [{'name': n, 'start': s, 'end': e, 'need': k, 'hours': shift_hours(s, e), 'idx': i}
              for i, (n, s, e, k) in enumerate(shifts)]
    assign, gaps = {}, []
    for d in open_days:
        for sh in shifts:
            key = (d, sh['idx'])
            assign[key] = []
            for _ in range(sh['need']):
                cands = [p for p in staff
                         if d not in p['off'] and d not in p['days']
                         and p['hours'] + sh['hours'] <= p['max'] + 1e-9
                         and p['name'] not in assign[key]]
                cands.sort(key=lambda p: (p['hours'], len(p['picked']), staff.index(p)))
                if cands:
                    p = cands[0]
                    assign[key].append(p['name'])
                    p['hours'] = round(p['hours'] + sh['hours'], 2)
                    p['days'].add(d)
                    p['picked'].append((d, sh['name']))
                else:
                    assign[key].append(None)
                    gaps.append('%s %s 第%d个位置没人可排' % (DAYS[d], sh['name'], len(assign[key])))
    overlaps = []
    for p in staff:
        cnt = {}
        for d, _ in p['picked']:
            cnt[d] = cnt.get(d, 0) + 1
        for d, c in cnt.items():
            if c > 1:
                overlaps.append('%s %s 排了 %d 个班' % (p['name'], DAYS[d], c))
    return shifts, open_days, assign, gaps, overlaps


def render(staff, shifts, open_days, assign, gaps, overlaps, title='排班表'):
    out = ['%s（%s）' % (title, ' '.join(DAYS[d] for d in open_days))]
    head = ['日期'] + ['%s(%s-%s)×%d' % (s['name'], s['start'], s['end'], s['need']) for s in shifts]
    rows = []
    for d in open_days:
        row = [DAYS[d]]
        for s in shifts:
            arr = assign.get((d, s['idx']), [])
            row.append(' / '.join(x or '缺人' for x in arr))
        rows.append(row)
    w = [max(len(str(r[i])) for r in [head] + rows) for i in range(len(head))]
    fmt = lambda r: ' | '.join(str(c).ljust(w[i], '　' if any(ord(ch) > 127 for ch in str(c)) else ' ') for i, c in enumerate(r))
    out.append(fmt(head))
    out.extend(fmt(r) for r in rows)
    out.append('')
    out.append('工时统计：姓名 | 上限h | 班次数 | 已排h | 剩余h')
    for p in staff:
        out.append('%s | %g | %d | %g | %g' % (p['name'], p['max'], len(p['picked']), p['hours'], max(0, p['max'] - p['hours'])))
    if gaps:
        out.append('')
        out.append('⚠ 缺人 %d 处：' % len(gaps))
        out.extend(' - ' + g for g in gaps)
    if overlaps:
        out.append('')
        out.append('⚠ 同一天多班：' + '；'.join(overlaps))
    if not gaps and not overlaps:
        out.append('')
        out.append('✓ 没有缺人，也没有同一天排多个班')
    return '\n'.join(out)


def write_csv(path, staff, shifts, open_days, assign):
    with open(path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['日期'] + ['%s %s-%s x%d' % (s['name'], s['start'], s['end'], s['need']) for s in shifts])
        for d in open_days:
            w.writerow([DAYS[d]] + [' / '.join(x or '缺人' for x in assign.get((d, s['idx']), [])) for s in shifts])
        w.writerow([])
        w.writerow(['姓名', '每周上限h', '班次数', '已排h', '剩余h'])
        for p in staff:
            w.writerow([p['name'], p['max'], len(p['picked']), p['hours'], max(0, p['max'] - p['hours'])])


def run(staff, shift_spec, out=None, pro=None, open_days=None, title='排班表'):
    if len(staff) > 3 and not valid_pro(pro):
        print('免费版限 3 名员工，当前 %d 名。需要 Pro 解锁码（SRPRO-XXXX-YY，¥39 买断）→ --pro XXXXX' % len(staff))
        return 2
    shifts_in = parse_shifts(shift_spec)
    if not shifts_in:
        print('没有班次')
        return 2
    shifts, open_days, assign, gaps, overlaps = schedule(staff, shifts_in, open_days)
    print(render(staff, shifts, open_days, assign, gaps, overlaps, title))
    if out:
        write_csv(out, staff, shifts, open_days, assign)
        print('\n已导出 CSV：%s' % out)
    return 1 if (gaps or overlaps) else 0


DEFAULT_SHIFTS = '早班,09:00,17:00,1;晚班,17:00,23:00,1'


def main(argv):
    if len(argv) < 2 or argv[1] in ('-h', '--help'):
        print(__doc__)
        return 0
    cmd = argv[1]
    if cmd == 'demo':
        staff = [{'name': '张三', 'max': 40, 'off': {0}, 'hours': 0.0, 'days': set(), 'picked': []},
                 {'name': '李四', 'max': 40, 'off': set(), 'hours': 0.0, 'days': set(), 'picked': []},
                 {'name': '王五', 'max': 24, 'off': {5}, 'hours': 0.0, 'days': set(), 'picked': []},
                 {'name': '赵六', 'max': 32, 'off': {6}, 'hours': 0.0, 'days': set(), 'picked': []}]
        return run(staff, DEFAULT_SHIFTS, out='demo_roster.csv', pro='SRPRO-A005-05', title='示例小店')
    if cmd == 'run' and len(argv) >= 3:
        path = argv[2]
        shifts = DEFAULT_SHIFTS
        out = None
        pro = None
        open_days = None
        for i, a in enumerate(argv):
            if a == '--shifts' and i + 1 < len(argv):
                shifts = argv[i + 1]
            if a == '--out' and i + 1 < len(argv):
                out = argv[i + 1]
            if a == '--pro' and i + 1 < len(argv):
                pro = argv[i + 1]
            if a == '--days' and i + 1 < len(argv):
                open_days = [int(x) - 1 for x in argv[i + 1].split(',') if x.strip().isdigit()]
        staff = read_staff(path)
        return run(staff, shifts, out=out, pro=pro, open_days=open_days, title=os.path.splitext(os.path.basename(path))[0])
    print(__doc__)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
