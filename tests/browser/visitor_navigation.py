"""From the site root, run python tests/browser/visitor_navigation.py --rights ../rights/public.
Requires Python Playwright and Chrome. No network, credentials, session data or purchases.
"""
import argparse
import json
import mimetypes
import re
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

WWW = 'https://www.jinn-project.com'
RIGHTS = 'https://rights.jinn-project.com'
INTAKE = 'https://events.jinn-project.com/v1/events'


def local_responses(roots):
    def serve(route):
        q = route.request
        u = urlsplit(q.url)
        base = roots.get('https://' + u.netloc)
        if q.method != 'GET' or not base:
            return route.abort()
        path = (base / u.path.lstrip('/')).resolve()
        if path.is_dir():
            path /= 'index.html'
        if not path.is_relative_to(base) or not path.is_file():
            return route.abort()
        mime = {'.js': 'text/javascript', '.mjs': 'text/javascript'}.get(path.suffix)
        return route.fulfill(path=path, content_type=mime or mimetypes.guess_type(path)[0] or 'application/octet-stream')
    return serve


def journey(browser, serve, lang, width):
    mobile = width <= 480
    ctx = browser.new_context(viewport={'width': width, 'height': 844 if mobile else 940},
                              is_mobile=mobile, has_touch=mobile, reduced_motion='reduce', service_workers='block')
    events = []

    def capture(route):
        req = route.request
        if req.method == 'POST':
            data = req.post_data_json
            events.append({k: data.get(k) for k in ['kind', 'destination', 'path', 'referrer']})
        return route.fulfill(status=204, headers={'access-control-allow-credentials': 'true', 'access-control-allow-origin': req.headers['origin']})

    ctx.route('**/*', serve)
    ctx.route(INTAKE, capture)
    ctx.set_default_timeout(9000)
    page = ctx.new_page()
    ja = lang == 'ja'
    home = WWW + ('/index-ja.html' if ja else '/')
    overview = RIGHTS + ('/' if ja else '/en/')
    index = overview + 'use-cases/'
    tips = WWW + ('/support/index-ja.html' if ja else '/support/')
    legal = WWW + ('/legal/' if ja else '/legal/index-en.html')
    label = re.compile('ユースケース一覧' if ja else 'use cases', re.I)
    actions = []

    def check(url):
        page.wait_for_url(url, wait_until='load')
        assert page.url == url and page.locator('html').get_attribute('lang') == lang
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
        if url == index:
            links = page.locator('main a').evaluate_all('aa=>aa.map(a=>a.href)')
            assert len({u for u in links if re.fullmatch(re.escape(index) + r'[a-z0-9-]+/', u)}) == 16

    def activate(element):
        assert element.count() == 1 and element.is_visible()
        if mobile:
            element.tap()
        else:
            element.click()

    def menu():
        if mobile:
            activate(page.get_by_role('button', name='メニュー' if ja else 'Menu', exact=True))
        return page.locator('header #site-nav')

    def follow(link, target, where, in_view=False):
        if in_view:
            rect = link.bounding_box()
            assert rect['y'] >= 0 and rect['y'] + rect['height'] <= page.viewport_size['height']
            if mobile:
                assert rect['height'] >= 44
        start = len(events)
        origin = urlsplit(page.url).hostname
        activate(link)
        check(target)
        if target == index and origin == 'www.jinn-project.com':
            assert page.evaluate('document.referrer') == WWW + '/'
            page.wait_for_timeout(120)
            batch = events[start:]
            assert sum(e['kind'] == 'site_transfer' and e['destination'] == 'rights' for e in batch) == 1
            assert sum(e['kind'] == 'page_view' and e['path'] == urlsplit(index).path
                       and e['referrer'] == 'www.jinn-project.com' for e in batch) == 1
        actions.append(where)

    def start(url=home):
        page.goto(url)
        check(url)

    start()
    follow(menu().get_by_role('link', name=label), index, 'menu', True)
    follow(page.get_by_role('link', name=re.compile('UC-01')), index+'earlier-work/', 'first topic')
    follow(page.locator('header .sections').get_by_role('link', name=label), index, 'topic to list', True)
    start()
    activate(menu().get_by_role('link', name='開発ログ' if ja else 'Journal', exact=True))
    page.wait_for_url(home+'#development')
    follow(page.locator('#development').get_by_role('link', name=label), index, 'journal', True)
    start()
    activate(page.get_by_role('link', name='プロジェクトを探す' if ja else 'Explore projects'))
    activate(page.locator('.filters button[data-filter="rights"]'))
    card = page.locator('#p-rights')
    assert card.get_attribute('href') == overview
    card.evaluate("a=>a.scrollIntoView({block:'start',behavior:'instant'})")
    follow(page.locator('#area-rights').get_by_role('link', name=label), index, 'project directory', True)
    start()
    follow(page.locator('footer').get_by_role('link', name='任意の支援（Tips）' if ja else 'Support / Tips'),
           tips, 'support from official')
    start(overview)
    follow(page.locator('header .sections').get_by_role('link', name=label), index, 'Rights home', True)
    follow(page.locator('footer').get_by_role('link', name='任意の支援（Tips）' if ja else 'Support / Tips'),
           tips, 'support from Rights')
    start(overview)
    follow(page.locator('footer a[href*="/legal/"]'), legal, 'corporate disclosure')
    for path in ['archive/' if ja else 'archive/en/', 'sott/index-ja.html' if ja else 'sott/']:
        start(WWW + '/' + path)
        follow(page.locator('footer a[href*="support/"]'), tips, 'support from '+path)
    ctx.close()
    return dict(language=lang, width=width, passed=actions)


def run(serve):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome', headless=True)
        try:
            return [journey(browser, serve, lang, width) for width in (390, 1440) for lang in ('ja','en')]
        finally:
            browser.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rights', type=Path, required=True)
    args = parser.parse_args()
    sites = {WWW: Path(__file__).resolve().parents[2]/'docs', RIGHTS: args.rights.resolve()}
    print(json.dumps(run(local_responses(sites)), ensure_ascii=False, indent=2))
