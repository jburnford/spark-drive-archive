"""Open the built map headless, open one works popup and print its text (needs playwright).

Usage: python3 check_map_popups.py [version] [record_id]
"""
from paths import HERE, LDN, ST, DIRS, TEST, WD  # noqa: E402,F401  (also puts scripts/ on sys.path)
import asyncio, sys
from playwright.async_api import async_playwright
VER = sys.argv[1] if len(sys.argv) > 1 else 'latest'
RID = sys.argv[2] if len(sys.argv) > 2 else 'os1893_0805'


async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(); pg=await b.new_page(viewport={'width':1500,'height':950})
        errs=[]; pg.on('pageerror',lambda e: errs.append(str(e)))
        await pg.goto(f'file://{ST}/map/london_industry_1890s_map_{VER}.html', wait_until='domcontentloaded'); await pg.wait_for_timeout(5000)
        print('works with BHO', await pg.evaluate("D.works.filter(w=>w[19]).length"))
        await pg.evaluate("void (()=>{const k=D.works.findIndex(w=>w[5]==='"+RID+"'); map.fitBounds(wShapes[k][0].getBounds(),{maxZoom:17}); setTimeout(()=>wShapes[k][0].openPopup(),300);})()")
        await pg.wait_for_timeout(3000)
        print(await pg.evaluate("document.querySelector('.leaflet-popup-content') ? document.querySelector('.leaflet-popup-content').innerText.slice(0,1500) : 'no popup'"))
        await pg.screenshot(path=f'{ST}/map/check_{RID}.png'); print('errors',errs); await b.close()
asyncio.run(main())
