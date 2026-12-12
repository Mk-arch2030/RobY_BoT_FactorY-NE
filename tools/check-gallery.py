#!/usr/bin/env python3
"""Structural check for the gallery section of index.html.

Fails loudly if a category card lost its opening tag, if categories are
nested in each other, or if markup leaks out as visible text. Run before
every push:

    python3 tools/check-gallery.py index.html
"""
import sys, re
from html.parser import HTMLParser

VOID = {'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}

class Node:
    def __init__(self, tag, attrs, parent=None):
        self.tag = tag
        self.attrs = dict(attrs)
        self.parent = parent
        self.children = []   # Nodes
        self.texts = []      # text nodes directly inside
    @property
    def classes(self):
        return (self.attrs.get('class') or '').split()
    def find_all(self, tag=None, cls=None):
        out = []
        for c in self.children:
            if (tag is None or c.tag == tag) and (cls is None or cls in c.classes):
                out.append(c)
            out.extend(c.find_all(tag, cls))
        return out
    def walk(self):
        yield self
        for c in self.children:
            yield from c.walk()

class Builder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node('#document', [])
        self.stack = [self.root]
    def handle_starttag(self, tag, attrs):
        n = Node(tag, attrs, self.stack[-1])
        self.stack[-1].children.append(n)
        if tag not in VOID:
            self.stack.append(n)
    def handle_startendtag(self, tag, attrs):
        n = Node(tag, attrs, self.stack[-1])
        self.stack[-1].children.append(n)
    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return
    def handle_data(self, data):
        self.stack[-1].texts.append(data)

def main(path):
    html = open(path, encoding='utf-8').read()
    b = Builder(); b.feed(html); b.close()
    fails, notes = [], []

    cats = [n for n in b.root.walk() if 'gcat' in n.classes]
    if len(cats) != 4:
        fails.append(f'expected 4 div.gcat, found {len(cats)}')
    parents = {id(c.parent) for c in cats}
    if len(parents) > 1:
        fails.append('the category blocks do not share one parent')
    order = [c.attrs.get('data-cat') for c in cats]
    if order != ['clinics', 'labs', 'pos', 'shipping']:
        fails.append(f'category order is {order}, expected clinics, labs, pos, shipping')
    for c in cats:
        if c.tag != 'div':
            fails.append(f'{c.attrs.get("data-cat")} is a <{c.tag}>, not a div')
        if c.find_all(cls='gcat'):
            fails.append(f'{c.attrs.get("data-cat")} contains another .gcat block (nested categories)')

    expected_figs = {'clinics': None, 'labs': 6, 'pos': 3, 'shipping': 3}
    for c in cats:
        name = c.attrs.get('data-cat')
        figs = c.find_all(tag='figure')
        notes.append(f'{name}: {len(figs)} figures')
        want = expected_figs.get(name)
        if want is not None and len(figs) != want:
            fails.append(f'{name} has {len(figs)} figures, expected {want}')

    # markup leaking out as text inside the gallery container
    if cats:
        container = cats[0].parent
        for n in container.walk():
            for t in n.texts:
                t = t.strip()
                if not t:
                    continue
                if re.search(r'</?[a-zA-Z]', t) or 'class="' in t or 'data-cat=' in t or re.search(r'\bid="', t):
                    fails.append(f'visible markup text inside the gallery: {t[:120]!r}')
    # and anywhere in the body (catches a stray fragment outside the section)
    for n in b.root.walk():
        if n.tag in ('script', 'style'):
            continue
        for t in n.texts:
            if re.search(r'data-cat="[a-z]+"\s*>', t):
                fails.append(f'raw category tag rendered as text: {t.strip()[:120]!r}')

    print(f'categories: {order}')
    for line in notes:
        print(' ', line)
    if fails:
        print('\nFAIL')
        for f in fails:
            print(' -', f)
        return 1
    print('\nOK: gallery structure is clean')
    return 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else 'index.html'))
