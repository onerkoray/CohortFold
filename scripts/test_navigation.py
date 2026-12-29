"""Exercise Studio deep links in Chromium with no network or project inputs."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

STUDIO = Path(__file__).resolve().parents[1] / 'web' / 'studio.html'


def exercise(browser, width, hosted):
    context = browser.new_context(viewport={'width': width, 'height': 900},
                                  reduced_motion='reduce', service_workers='block')
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    url = 'https://studio.invalid/studio.html' if hosted else STUDIO.as_uri()

    def route(request):
        if hosted and request.request.url.split('#')[0] == url:
            request.fulfill(content_type='text/html', body=STUDIO.read_bytes())
        else:
            errors.append('unexpected request')
            request.abort()

    if hosted:
        context.route('**/*', route)
    else:
        context.set_offline(True)

    def panel(name):
        expect(page.locator('.page:visible')).to_have_id('panel-' + name)
        expect(page.locator('#navigation [aria-current]')).to_have_attribute('data-tab', name)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')

    page.goto(url + '#history')
    panel('history')
    page.evaluate("location.hash='graph'")
    panel('graph')
    expect(page.locator('#title-graph')).to_be_focused()
    page.locator('#navigation [data-tab="evidence"]').click()
    panel('evidence')
    assert page.url == url + '#evidence'
    assert page.evaluate('window.history.state === null')
    page.go_back()
    panel('graph')
    page.go_back()
    panel('history')
    page.go_forward()
    panel('graph')
    page.evaluate("location.hash='unknown'")
    page.wait_for_function("location.hash === '#unknown'")
    panel('graph')
    page.evaluate("location.hash=''")
    panel('overview')
    page.locator('a.skip').focus()
    page.keyboard.press('Enter')
    expect(page.locator('#workspace')).to_be_focused()
    assert not page.evaluate('location.hash')
    assert not errors, errors
    context.close()
    print('PASS', width, 'hosted' if hosted else 'offline')


if __name__ == '__main__':
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.environ.get('CHROMIUM'))
        for width in (360, 1440):
            for hosted in (False, True):
                exercise(browser, width, hosted)
        browser.close()
