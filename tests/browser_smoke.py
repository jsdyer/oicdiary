from pathlib import Path
import os,contextlib,http.server,socketserver,threading
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
class Handler(http.server.SimpleHTTPRequestHandler):
 def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(ROOT/'dist'),**kwargs)
 def log_message(self,*args):pass
with socketserver.TCPServer(('127.0.0.1',0),Handler) as server:
 threading.Thread(target=server.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH") or None);page=browser.new_page(viewport={'width':1280,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto(f'http://127.0.0.1:{server.server_address[1]}/');page.locator('#rows tr').first.wait_for(timeout=60000)
  page.locator('.stories a').first.click()
  page.locator('#detail').wait_for()
  assert 'Yukon' in page.locator('#detail').inner_text()
  assert '49277' in page.locator('#detail .links a').first.get_attribute('href')
  page.reload()
  page.locator('#detail').wait_for()
  page.get_by_role('link',name='Same legal authority',exact=False).click()
  page.wait_for_function("document.querySelector('#filter-statute').value==='Emergency Management Act'")
  assert not page.locator('#detail').is_visible()
  page.locator('#topics a').first.click()
  page.wait_for_function("document.querySelector('#results').textContent.includes('Contains')")
  page.locator('#breakdown summary').click()
  page.locator('.bar').first.click()
  page.wait_for_function("document.querySelector('#filter-department').value!==''")
  page.locator('#clear').click()
  page.wait_for_function("document.querySelector('#results').textContent.includes('All subjects')")
  page.locator('#query').fill('zzzz_no_such_record_5938');assert page.locator('#rows tr').count()==0;assert page.locator('#empty').is_visible()
  page.locator('#query').fill('');page.locator('.order-link').first.click();page.locator('#detail').wait_for()
  with page.expect_download() as download:page.locator('#export').click()
  assert download.value.suggested_filename.endswith('.csv')
  page.locator('#snapshot').select_option(index=page.locator('#snapshot option').count()-1);page.locator('#detail').wait_for(state='hidden',timeout=60000)
  page.goto(page.url.split('#')[0]);page.reload();page.locator('.order-link').first.wait_for()
  page.locator('body').press('Control+Home');(ROOT/'browser-checks').mkdir(exist_ok=True);page.screenshot(path=str(ROOT/'browser-checks/desktop.png'),full_page=True)
  page.set_viewport_size({'width':390,'height':844});page.screenshot(path=str(ROOT/'browser-checks/mobile.png'),full_page=True)
  assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'), 'Mobile viewport overflow'
  page.locator('.stories a').nth(1).click()
  page.locator('#detail').wait_for()
  assert 'Belledune' in page.locator('#detail').inner_text()
  assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
  page.goto(page.url.split('#')[0]+'examples/')
  assert page.locator('article').count()==6
  page.locator('article').last.locator('a').first.click()
  page.locator('#detail').wait_for()
  assert '2026-0631' in page.locator('#detail').inner_text()
  assert not errors,errors
  for width in (320,1280):
   page.set_viewport_size({'width':width,'height':860})
   page.goto(f'http://127.0.0.1:{server.server_address[1]}/calendar/?start=09-24&q=Jasper&year=2024')
   page.locator('#results article').first.wait_for(timeout=9000)
   assert '2024-1068' in page.inner_text('#results')
   page.select_option('#dept','TB')
   assert 'pc-number=2024-1068' in page.locator('#results a').first.get_attribute('href')
   page.reload()
   page.wait_for_selector('#years button')
   assert page.input_value('#dept')=='TB'
   page.select_option('#month','02')
   page.select_option('#day','29')
   assert 'No February 29' in page.inner_text('#years')
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
   assert not errors,errors
  browser.close()
 server.shutdown()
print('Desktop/mobile flows and CSV passed')
