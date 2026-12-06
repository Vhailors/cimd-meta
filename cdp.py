#!/usr/bin/env python3
"""Minimal CDP driver: navigate + capture requests/responses."""
import asyncio, json, sys, base64, os
for _k in list(os.environ):
    if "proxy" in _k.lower(): del os.environ[_k]
import websockets

CDP = ""

async def main():
    url = sys.argv[1]
    wait_s = float(sys.argv[2]) if len(sys.argv) > 2 else 12
    async with websockets.connect(CDP, max_size=30*1024*1024, proxy=None) as ws:
        # create page target
        tgt = json.loads(await ws.send_wrap(None)) if False else None
        req = json.dumps({"id":1,"method":"Target.createTarget","params":{"url":"about:blank"}})
        await ws.send(req)
        page_ws_url = None
        while True:
            m = json.loads(await ws.recv())
            if m.get("id")==1:
                page_ws_url = m["result"]["targetId"]
                break
        # connect to page target
        info = json.loads(open('/dev/null').read() or '{}')
    # second phase: attach to page
    async with websockets.connect(CDP+f"/devtools/page/{page_ws_url}", max_size=30*1024*1024, proxy=None) as pws:
        mid = 0
        log = []
        seen = set()
        async def cmd(method, params=None):
            nonlocal mid
            mid += 1
            await pws.send(json.dumps({"id":mid,"method":method,"params":params or {}}))
            return mid
        await cmd("Network.enable")
        await cmd("Page.enable")
        await cmd("Runtime.enable")
        nav_id = await cmd("Page.navigate", {"url": url})
        end_t = asyncio.get_event_loop().time() + wait_s
        while asyncio.get_event_loop().time() < end_t:
            try:
                m = json.loads(await asyncio.wait_for(pws.recv(), timeout=max(0.1,end_t-asyncio.get_event_loop().time())))
            except asyncio.TimeoutError:
                break
            meth = m.get("method","")
            if meth == "Network.requestWillBeSent":
                r = m["params"]["request"]
                log.append({"type":"req","url":r["url"],"method":r["method"],"headers":r.get("headers",{}),"postData":r.get("postData","")[:2000]})
            elif meth == "Network.responseReceived":
                r = m["params"]["response"]
                log.append({"type":"resp","url":r["url"],"status":r["status"],"headers":{k:v for k,v in r.get("headers",{}).items() if k.lower() in ("content-type","location","set-cookie","www-authenticate")}})
            elif meth == "Network.loadingFinished" :
                pass
        # dump cookies + localStorage + url
        await pws.send(json.dumps({"id":900,"method":"Runtime.evaluate","params":{"expression":"JSON.stringify({url:location.href, ls:localStorage, ss:sessionStorage, title:document.title, body:document.body?document.body.innerText.substring(0,3000):''})"}}))
        while True:
            m = json.loads(await asyncio.wait_for(pws.recv(), timeout=10))
            if m.get("id")==900:
                val = m.get("result",{}).get("result",{}).get("value","")
                try: val=json.loads(val)
                except: pass
                print("PAGE_STATE:", json.dumps(val)[:4000])
                break
        cookies = None
        await pws.send(json.dumps({"id":901,"method":"Network.getCookies"}))
        while True:
            m = json.loads(await asyncio.wait_for(pws.recv(), timeout=10))
            if m.get("id")==901:
                print("COOKIES:", json.dumps(m.get("result",{}).get("cookies",[]))[:3000])
                break
        for e in log:
            print(json.dumps(e)[:1200])

asyncio.run(main())
