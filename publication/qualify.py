"""Qualify the exact approved public document; no model calls or external requests."""
from contextlib import contextmanager
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import os
import re
import sys

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parent
EXPECTED = 'f532dadcb953738136457db6af2034802433215d763feb33f0222f47608242ae'
raw = (ROOT / 'index.html').read_bytes()
assert sha256(raw).hexdigest() == EXPECTED, 'Approved HTML bytes changed'
html = raw.decode('utf-8')
assert not re.search(r'\b(?:hf_[a-zA-Z0-9]{20,}|sk-[a-zA-Z0-9]{20,})\b', html)
readme = (ROOT / 'README.md').read_text(encoding='utf-8')
assert 'app_build_command' not in readme
assert 'sdk: static' in readme and 'app_file: index.html' in readme
output = ROOT / 'qualification-screenshots'
output.mkdir(exist_ok=True)

@contextmanager
def origin():
    # Inline mode is only for restricted local environments. CI uses actual HTTP.
    if '--inline' in sys.argv:
        yield None
        return
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(SimpleHTTPRequestHandler, directory=str(ROOT)))
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f'http://127.0.0.1:{server.server_port}/index.html'
    finally:
        server.shutdown()
        server.server_close()

with origin() as url, sync_playwright() as p:
    args = {'headless': True}
    if os.environ.get('CHROMIUM_PATH'):
        args['executable_path'] = os.environ['CHROMIUM_PATH']
    browser = p.chromium.launch(**args)
    for width, height in [(1440, 1000), (820, 1180), (390, 844)]:
        page = browser.new_page(viewport={'width': width, 'height': height}, reduced_motion='reduce')
        errors, external = [], []
        page.on('pageerror', lambda e: errors.append(str(e)))
        def route(request):
            if request.request.url == url:
                request.continue_()
            else:
                external.append(request.request.url)
                request.abort()
        page.route('**/*', route)
        if url:
            page.goto(url, wait_until='load')
        else:
            page.set_content(html, wait_until='load')
        expect(page.locator('h1')).to_contain_text('Why AI gets decisions wrong')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.screenshot(path=str(output / f'{width}-initial.png'), full_page=True, animations='disabled')
        page.locator('#probe-play').click()
        page.locator('#time').fill('400')
        expect(page.locator('#event-title')).to_contain_text('Completion conceals')
        page.locator('#compare').click()
        expect(page.locator('#compare')).to_have_attribute('aria-pressed', 'true')
        page.locator('#reset').click()
        expect(page.locator('#event-title')).to_contain_text('An approved purchase')
        page.get_by_role('button', name='Procurement controller', exact=True).click()
        expect(page.locator('#world-response')).to_contain_text('Replace')
        page.locator('#atlas-group').select_option(label='All')
        assert page.locator('#episode-select option').count() >= 44
        page.locator('#episode-select').select_option(index=1)
        page.locator('#industry').select_option(label='Legal operations')
        expect(page.locator('#business-title')).to_contain_text('amendment')
        assert not errors, errors
        assert not external, external
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.screenshot(path=str(output / f'{width}-interactive.png'), full_page=True, animations='disabled')
        page.close()
        print(f'PASS: {width}x{height}, interaction, no external requests, no overflow')
    browser.close()
print('PASS: approved artifact SHA256 and browser qualification')
