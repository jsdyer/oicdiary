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
  assert 'start=11-05&year=2026' in page.locator('.week-link').get_attribute('href')
  page.locator('#leaves [data-month="2026-11"]').click()
  page.wait_for_function("document.querySelector('#filter-month').value==='2026-11'")
  page.locator('.order-link').nth(24).click()
  page.wait_for_selector('#next-order[href]')
  page.locator('#next-order').click()
  page.wait_for_function("document.querySelector('.reader strong').textContent.startsWith('26 of ')")
  page.reload()
  page.locator('#detail').wait_for()
  assert page.locator('.reader strong').inner_text().startswith('26 of ')
  page.locator('.reader a').first.click()
  page.wait_for_function("document.querySelector('#page').textContent.startsWith('Page 2 of ')")
  page.locator('#query').fill('Yukon')
  page.locator('#query').press('Enter')
  assert page.locator('#selection').evaluate('node=>node===document.activeElement')
  page.locator('.stories a').first.click()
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
   page.goto(f'http://127.0.0.1:{server.server_address[1]}/gazette/')
   page.locator('#filters').wait_for()
   assert page.locator('details:visible').count()==24
   assert page.locator('#corrections a').count()==2
   page.select_option('#part','2')
   assert page.locator('details:visible').count()==12
   page.select_option('#part','')
   page.select_option('#scope','extras')
   assert not page.locator('details[data-extra="0"]:visible').count()
   page.locator('#differences').click()
   page.wait_for_function("location.hash==='#different'")
   page.reload()
   page.wait_for_selector('#scope')
   assert page.input_value('#scope')=='different'
   assert page.locator('details li:visible').count()==page.locator('.different').count()
   if page.locator('.different').count():
    first=page.locator('details:visible').first
    assert int(first.locator('summary span').inner_text().split()[0])==first.locator('.different').count()
    page.locator('.different a').first.click()
    page.locator('#detail .gazette').wait_for()
    assert 'Dates differ' in page.inner_text('#detail')
    assert 'days from approval' not in page.inner_text('#detail')
    page.go_back()
    page.locator('#scope').wait_for()
   page.select_option('#scope','orders')
   page.fill('#query','unmatched_example_87462')
   assert page.locator('details:visible').count()==0
   matches=page.locator('li .match a')
   if matches.count():
    label=matches.first.text_content()
    page.fill('#query',label)
    match=page.locator('li .match a:visible').first
    assert match.inner_text()==label
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    match.click()
    page.locator('#detail .gazette a').first.wait_for()
    assert page.locator('#detail .gazette a').first.get_attribute('href').startswith('https://gazette.gc.ca/')
    assert label in page.inner_text('#detail')
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
   assert not errors,errors
   page.goto(f'http://127.0.0.1:{server.server_address[1]}/gazette/dates/')
   rows=page.locator('#orders tr')
   rows.first.wait_for()
   assert rows.count()==19
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
   page.locator('.days [data-day="2026-11-27"]').click()
   page.wait_for_function("document.querySelectorAll('#orders tr').length===14")
   page.reload()
   rows.first.wait_for()
   assert rows.count()==14
   page.select_option('#set','other')
   assert rows.count()==5 and '28 days earlier' in page.inner_text('#orders')
   page.select_option('#set','fridays')
   assert rows.count()==40 and 'of 362' in page.inner_text('#summary')
   page.click('#more')
   assert rows.count()==80
   page.select_option('#set','all')
   page.fill('#find','P.C. 2026-1162')
   assert rows.count()==1 and 'Same date' in rows.first.inner_text()
   assert rows.first.locator('a').nth(1).get_attribute('href').startswith('https://gazette.gc.ca/')
   page.click('#search button[type=reset]')
   assert rows.count()==19 and page.evaluate('document.documentElement.scrollWidth<=innerWidth')
   assert not errors,errors
  browser.close()
 server.shutdown()
print('Desktop/mobile flows and CSV passed')
