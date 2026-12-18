"""Optional browser smoke test: pip install playwright; playwright install chromium.
Use CHROMIUM_PATH for a system Chromium. Starts a disposable protected server.
"""
import argparse
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--screenshots', type=Path)
    args=parser.parse_args()
    with socket.socket() as s:
        s.bind(('127.0.0.1',0)); port=s.getsockname()[1]
    base=f'http://127.0.0.1:{port}'
    with tempfile.TemporaryDirectory() as tmp:
        env={**os.environ,'FLOWSYNC_DB':str(Path(tmp)/'smoke.db'),'FLOWSYNC_API_KEY':'browser-smoke-only','FLOWSYNC_REQUIRE_KEY':'true'}
        proc=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--port',str(port)],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                try:
                    with urllib.request.urlopen(base+'/health',timeout=1): break
                except OSError: time.sleep(.1)
            else: raise RuntimeError('Smoke server did not start')
            with sync_playwright() as p:
                options={'executable_path':os.environ['CHROMIUM_PATH']} if os.environ.get('CHROMIUM_PATH') else {}
                browser=p.chromium.launch(**options)
                page=browser.new_page(viewport={'width':1440,'height':1000},accept_downloads=True)
                errors=[];page.on('pageerror',lambda e: errors.append(str(e)))
                page.goto(base);expect(page.locator('#connection')).to_contain_text('disconnected')
                page.locator('#key').fill('browser-smoke-only');page.locator('#applykey').click();expect(page.locator('#connection')).to_have_text('● API connected')
                page.locator('#demo').click();expect(page.locator('#metrics .metric').filter(has_text='Failed')).to_contain_text('1',timeout=12000)
                if args.screenshots:
                    args.screenshots.mkdir(parents=True,exist_ok=True)
                    page.screenshot(path=args.screenshots/'day3-overview.png',full_page=True)
                page.get_by_role('navigation').get_by_text('Transactions',exact=True).click();expect(page.locator('#rows')).to_contain_text('failed')
                page.locator('#status').select_option('failed');expect(page.locator('#rows button[data-replay]')).to_have_count(1)
                page.locator('#rows button[data-view]').click();expect(page.locator('#detailbody')).to_contain_text('Simulated downstream service unavailable');page.locator('#close').click()
                page.locator('#rows button[data-replay]').click();expect(page.locator('#rows')).to_contain_text('No matching events')
                page.get_by_role('navigation').get_by_text('New transaction').click();page.locator('#ref').fill('BROWSER-SMOKE-1');page.locator('#currency').select_option('GBP');page.locator('#send').click();expect(page.locator('#submitresult')).to_contain_text('"duplicate": false');page.locator('#send').click();expect(page.locator('#submitresult')).to_contain_text('"duplicate": true');page.locator('#inspectsubmitted').click();expect(page.locator('#detailbody')).to_contain_text('GBP');page.locator('#close').click()
                page.get_by_role('navigation').get_by_text('Transactions',exact=True).click();page.locator('#status').select_option('');page.locator('#search').fill('BROWSER-SMOKE-1');expect(page.locator('#rows')).to_contain_text('BROWSER-SMOKE-1');expect(page.locator('#rows tr')).to_have_count(1)
                with page.expect_download() as download: page.locator('#export').click()
                assert 'BROWSER-SMOKE-1' in Path(download.value.path()).read_text()
                page.get_by_role('navigation').get_by_text('Analytics').click();expect(page.locator('#volumechart button')).to_have_count(24);page.locator('#window').select_option('7d');expect(page.locator('#volumechart button')).to_have_count(7);page.locator('#volumechart button').last.click();expect(page.locator('#volumeinfo')).to_contain_text('13 total');page.locator('#showSuccess').uncheck();expect(page.locator('#volumechart .segment.total')).to_have_count(7)
                if args.screenshots: page.screenshot(path=args.screenshots/'day3-analytics.png',full_page=True)
                page.locator('#theme').click();expect(page.locator('html')).to_have_attribute('data-theme','light');page.get_by_role('navigation').get_by_text('System health').click();expect(page.locator('#systemmetrics')).to_contain_text('running');expect(page.locator('#systemmetrics')).to_contain_text('Enabled')
                page.set_viewport_size({'width':390,'height':844});expect(page.locator('#system')).to_be_visible();assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.reload();expect(page.locator('html')).to_have_attribute('data-theme','light');expect(page.locator('#connection')).to_contain_text('disconnected');assert not errors,errors
                browser.close()
            print('Browser smoke passed: protected API, demo, inspect/replay, form, duplicates, CSV, navigation, charts, themes and mobile width.')
        finally:
            proc.terminate()
            try: proc.wait(timeout=5)
            except subprocess.TimeoutExpired: proc.kill();proc.wait()

if __name__=='__main__': main()
