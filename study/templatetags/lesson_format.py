from django import template
from django.utils.html import escape, format_html, format_html_join


register = template.Library()
TAGS = frozenset("p pre ol ul li dl dt dd table thead tbody tr th td code em strong kbd a".split())


def _element(node):
    if isinstance(node, str):
        return escape(node)
    if not isinstance(node, list) or len(node) not in (2, 3):
        return ""
    tag, children, *options = node
    if tag == "br":
        return format_html("<{}>", "br")
    if not isinstance(tag, str) or tag not in TAGS or not isinstance(children, list):
        return ""
    attrs = options[0] if options and isinstance(options[0], dict) else {}
    safe_attrs = {}
    if tag in ("th", "td", "ol"):
        for name in (("start",) if tag == "ol" else ("rowspan", "colspan")):
            if isinstance(attrs.get(name), int) and 0 < attrs[name] < 1000:
                safe_attrs[name] = attrs[name]
    elif tag == "a":
        href = attrs.get("href")
        if isinstance(href, str) and href.startswith(("https://", "http://")):
            safe_attrs["href"] = href
    attributes = format_html_join("", ' {}="{}"', safe_attrs.items())
    return format_html("<{}{}>{}</{}>", tag, attributes, excerpt(children), tag)


@register.filter
def excerpt(nodes):
    if not isinstance(nodes, list):
        return ""
    return format_html_join("", "{}", ((_element(node),) for node in nodes))
