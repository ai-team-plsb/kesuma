"""Wrap a KESUMA AI page in the real site's header, menu and footer (taken from the mirrored home page)."""
import re

from app import mirror

TEMPLATE_PATH = "/"
KIT = ("<link rel='stylesheet' href='/ai/kit/kit.css'><link rel='stylesheet' href='/ai/kit/motion.css'>"
       "<script src='/ai/kit/kit.js'></script><script src='/ai/kit/motion.js'></script>")


def render(request, title, content_html, head_html=""):
    origin = f"{request.url.scheme}://{request.url.netloc}"
    embed = request.query_params.get("embed") == "1"
    html = None if embed else mirror.page_html(TEMPLATE_PATH, origin)
    if html is None:  # embedded in the assistant panel (or mirror not crawled yet): kit only
        return (f"<!doctype html><html lang='ms'><head><meta charset='utf-8'>"
                f"<meta name='viewport' content='width=device-width, initial-scale=1'><title>{title}</title>"
                f"<link rel='icon' href='/images/favicon-16x16.png'>"
                f"<link href='https://fonts.googleapis.com/css?family=Source+Sans+Pro:400,600,700&display=swap' "
                f"rel='stylesheet'>{KIT}{head_html}</head><body class='kai-bare'>"
                f"{content_html}<script src='/ai/kit/inject.js' defer></script></body></html>")
    html = re.sub(r"<title>.*?</title>", f"<title>{title} | Kementerian Sumber Manusia</title>", html, count=1, flags=re.S)
    html = html.replace("</head>", f"{KIT}{head_html}</head>", 1)
    html = _replace_section(html, "sp-section-4", "")
    html = _replace_section(html, "sp-main-body",
                            f'<section id="sp-main-body" class="kai-main">{content_html}</section>')
    i = html.rfind("</body>")
    return html[:i] + mirror.INJECT.decode() + html[i:]


def _replace_section(html, section_id, replacement):
    """Replace <section id=...>...</section>, counting nested sections."""
    m = re.search(rf'<section\b[^>]*\bid="{section_id}"[^>]*>', html)
    if not m:
        return html
    depth, pos = 1, m.end()
    tag = re.compile(r"<(/?)section\b[^>]*>", re.I)
    while depth:
        t = tag.search(html, pos)
        if not t:
            return html
        depth += -1 if t.group(1) else 1
        pos = t.end()
    return html[:m.start()] + replacement + html[pos:]
