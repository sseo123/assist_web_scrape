import re
from dataclasses import dataclass, field
from html.parser import HTMLParser

# Read the page's HTML structure.

@dataclass
class Element:
    tag: str
    attrs: dict = field(default_factory=dict)
    children: list = field(default_factory=list)
    parent: object = None

    def has(self, class_name):
        return class_name in self.attrs.get("class", "").split()

    @property
    def text(self):
        pieces = []

        for child in self.children:
            if isinstance(child, str):
                pieces.append(child)
            else:
                pieces.append(child.text)

        return re.sub(r"\s+", " ", " ".join(pieces)).strip()

    def walk(self):
        yield self

        for child in self.children:
            if isinstance(child, Element):
                yield from child.walk()

    def find(self, class_name):
        for element in self.walk():
            if element.has(class_name):
                return element

        return None

    def find_all(self, class_name):
        return [
            element
            for element in self.walk()
            if element.has(class_name)
        ]


class Document(HTMLParser):
    void_tags = {
        "area", "base", "br", "col", "embed", "hr",
        "img", "input", "link", "meta", "param",
        "source", "track", "wbr"
    }

    def __init__(self, html):
        super().__init__(convert_charrefs=True)

        self.root = Element("document")
        self.stack = [self.root]

        self.feed(html)

    def handle_starttag(self, tag, attrs):
        element = Element(
            tag=tag,
            attrs=dict(attrs),
            parent=self.stack[-1]
        )

        self.stack[-1].children.append(element)

        if tag not in self.void_tags:
            self.stack.append(element)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

        if tag not in self.void_tags:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def text_at(element, class_name):
    found = element.find(class_name) if element else None
    return found.text if found else ""
