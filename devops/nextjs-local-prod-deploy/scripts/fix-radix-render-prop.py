#!/usr/bin/env python3
"""
Fix Radix UI TooltipTrigger/DropdownMenuTrigger render={<button ... />} asChild><button ...>

Converts:
  <TooltipTrigger render={<button type="button" className="..." />} onClick={handler}>
    <Icon className="h-3 w-3" />
  </TooltipTrigger>

To:
  <TooltipTrigger asChild>
    <button type="button" className="..." onClick={handler}>
      <Icon className="h-3 w-3" />
    </button>
  </TooltipTrigger>

Usage: python3 fix-radix-render-prop.py <file.tsx>
"""

import re, sys

def find_btn_end(text, start):
    pos, in_q, qch = start, False, None
    while pos < len(text) - 1:
        ch = text[pos]
        if not in_q and ch in ('"', "'"): in_q, qch = True, ch
        elif in_q and ch == qch: in_q = False
        elif not in_q and text[pos:pos+2] == '/>': return pos + 2
        pos += 1
    return -1

def fix_all(text):
    result, i, count = [], 0, 0
    while i < len(text):
        m = re.search(r'<(TooltipTrigger|DropdownMenuTrigger)\s+render=\{<button\s', text[i:])
        if not m:
            result.append(text[i:]); break
        ms = i + m.start(); tag = m.group(1)
        result.append(text[i:ms])
        rp = text.find('render={', ms); ar = rp + 8
        be = find_btn_end(text, ar)
        if be == -1: result.append(text[ms:ms+1]); i = ms + 1; continue
        bs = ar
        if text[bs:bs+7] == '<button': bs += 7
        while bs < len(text) and text[bs] == ' ': bs += 1
        ba = text[bs:be-2].rstrip()
        rest = text[be:]; ri = 1 if rest.startswith('}') else 0
        rem = rest[ri:]; attrs = ''; p = 0
        while p < len(rem):
            while p < len(rem) and rem[p] in ' \t': p += 1
            if p >= len(rem) or rem[p] == '>': break
            am = re.match(r'(\w+)=', rem[p:])
            if not am: p += 1; continue
            an = am.group(1); p += am.end()
            if p < len(rem) and rem[p] == '"':
                p += 1; sq = p
                while p < len(rem) and rem[p] != '"': p += 1
                attrs += ' ' + an + '="' + rem[sq:p] + '"'; p += 1
            elif p < len(rem) and rem[p] == '{':
                d = 1; sb = p + 1; p += 1
                while p < len(rem) and d > 0:
                    if rem[p] == '{': d += 1
                    elif rem[p] == '}': d -= 1
                    p += 1
                attrs += ' ' + an + '={' + rem[sb:p-1] + '}'
            else: p += 1
        if p >= len(rem) or rem[p] != '>':
            result.append(text[ms:ms+1]); i = ms + 1; continue
        cs = be + ri + p + 1; ct = '</' + tag + '>'; d = 1; cp = cs
        while cp < len(text) and d > 0:
            if text[cp:cp+len('<'+tag)] == '<'+tag: d += 1
            elif text[cp:cp+len(ct)] == ct: d -= 1
            if d == 0: break
            cp += 1
        if d > 0: result.append(text[ms:ms+1]); i = ms + 1; continue
        ch = text[cs:cp]
        result.append('<' + tag + ' asChild><button ' + ba + attrs + '>' + ch + '</button></' + tag + '>')
        i = cp + len(ct); count += 1
    return ''.join(result), count

if __name__ == '__main__':
    path = sys.argv[1] if len(sys.argv) > 1 else 'src/app/page.tsx'
    with open(path) as f: content = f.read()
    nc, n = fix_all(content)
    print(f"Fixed {n}, remaining render={<button: {nc.count('render={<button')}, double-btn: {nc.count('<button <button')}")
    with open(path, 'w') as f: f.write(nc)
