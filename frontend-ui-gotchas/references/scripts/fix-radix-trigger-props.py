#!/usr/bin/env python3
"""
Fix Radix TooltipTrigger/DropdownMenuTrigger render={<button ... />} -> asChild pattern.

Converts:
  <TooltipTrigger render={<button type="button" className="..." />} onClick={handler}>
    <Icon />
  </TooltipTrigger>

To:
  <TooltipTrigger asChild>
    <button type="button" className="..." onClick={handler}>
      <Icon />
    </button>
  </TooltipTrigger>

Usage: python3 fix-radix-trigger-props.py <file_path>
"""

import re
import sys


def find_button_end_quoted(text, start):
    pos = start
    in_quote = False
    quote_char = None
    while pos < len(text) - 1:
        ch = text[pos]
        if not in_quote and ch in ('"', "'"):
            in_quote = True
            quote_char = ch
        elif in_quote and ch == quote_char:
            in_quote = False
        elif not in_quote and text[pos:pos + 2] == '/>':
            return pos + 2
        pos += 1
    return -1


def fix_all(text):
    result = []
    i = 0
    count = 0

    while i < len(text):
        m = re.search(r'<(TooltipTrigger|DropdownMenuTrigger)\s+render=\{<button\s', text[i:])
        if m is None:
            result.append(text[i:])
            break

        match_start = i + m.start()
        tag_name = m.group(1)
        result.append(text[i:match_start])

        render_pos = text.find('render={', match_start)
        btn_start = render_pos + len('render={')

        btn_end = find_button_end_quoted(text, btn_start)
        if btn_end == -1:
            result.append(text[match_start:match_start + 1])
            i = match_start + 1
            continue

        btn_attrs_start = btn_start
        if text[btn_attrs_start:btn_attrs_start + 7] == '<button':
            btn_attrs_start += 7
            while btn_attrs_start < len(text) and text[btn_attrs_start] == ' ':
                btn_attrs_start += 1
        btn_attrs = text[btn_attrs_start:btn_end - 2].rstrip()

        rest = text[btn_end:]
        rest_idx = 0
        if rest.startswith('}'):
            rest_idx = 1

        remaining = rest[rest_idx:]
        attrs_str = ''
        pos = 0
        while pos < len(remaining):
            while pos < len(remaining) and remaining[pos] in ' \t':
                pos += 1
            if pos >= len(remaining) or remaining[pos] == '>':
                break
            attr_match = re.match(r'(\w+)=', remaining[pos:])
            if not attr_match:
                pos += 1
                continue
            attr_name = attr_match.group(1)
            pos += attr_match.end()
            if pos < len(remaining) and remaining[pos] == '"':
                pos += 1
                start_q = pos
                while pos < len(remaining) and remaining[pos] != '"':
                    pos += 1
                pos += 1
                attrs_str += ' ' + attr_name + '="' + remaining[start_q:pos - 1] + '"'
            elif pos < len(remaining) and remaining[pos] == "'":
                pos += 1
                start_q = pos
                while pos < len(remaining) and remaining[pos] != "'":
                    pos += 1
                pos += 1
                attrs_str += " " + attr_name + "='" + remaining[start_q:pos - 1] + "'"
            elif pos < len(remaining) and remaining[pos] == '{':
                depth = 1
                start_b = pos + 1
                pos += 1
                while pos < len(remaining) and depth > 0:
                    if remaining[pos] == '{':
                        depth += 1
                    elif remaining[pos] == '}':
                        depth -= 1
                    pos += 1
                attrs_str += ' ' + attr_name + '={' + remaining[start_b:pos - 1] + '}'
            else:
                pos += 1

        if pos >= len(remaining) or remaining[pos] != '>':
            result.append(text[match_start:match_start + 1])
            i = match_start + 1
            continue

        children_start = btn_end + rest_idx + pos + 1

        close_tag = '</' + tag_name + '>'
        depth = 1
        cpos = children_start
        while cpos < len(text) and depth > 0:
            if text[cpos:cpos + len('<' + tag_name)] == '<' + tag_name:
                depth += 1
            elif text[cpos:cpos + len(close_tag)] == close_tag:
                depth -= 1
                if depth == 0:
                    break
            cpos += 1

        if depth > 0:
            result.append(text[match_start:match_start + 1])
            i = match_start + 1
            continue

        children = text[children_start:cpos]
        replacement = '<' + tag_name + ' asChild><button ' + btn_attrs + attrs_str + '>' + children + '</button></' + tag_name + '>'
        result.append(replacement)

        i = cpos + len(close_tag)
        count += 1

    return ''.join(result), count


if __name__ == '__main__':
    path = sys.argv[1] if len(sys.argv) > 1 else 'src/app/page.tsx'
    with open(path, 'r') as f:
        content = f.read()
    new_content, count = fix_all(content)
    print(f"Fixed {count} instances")
    print(f"Remaining render={<button: {new_content.count('render={<button')}")
    with open(path, 'w') as f:
        f.write(new_content)
