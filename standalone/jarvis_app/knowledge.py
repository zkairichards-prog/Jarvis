"""Bounded public Wikipedia read adapter. Fixed HTTPS origin, no cookies or redirects."""
import json
import re
import urllib.parse
import urllib.request
from .model import NoRedirect

class Encyclopedia:
    endpoint="https://en.wikipedia.org/w/api.php"
    def __init__(self, opener=None):
        self.http=opener or urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())

    def query(self,params):
        url=self.endpoint+"?"+urllib.parse.urlencode({"action":"query","format":"json","formatversion":2,**params})
        req=urllib.request.Request(url,headers={"User-Agent":"JARVIS-Desktop/1.4 (public encyclopedia reader)","Accept":"application/json"})
        with self.http.open(req,timeout=12) as response:
            data=response.read(500001)
        if len(data)>500000: raise ValueError("Page exceeds the read budget.")
        obj=json.loads(data)
        if "error" in obj: raise ValueError("Encyclopedia request failed.")
        return obj.get("query",{})

    def search(self,query):
        if not isinstance(query,str) or not 2<=len(query.strip())<=160: raise ValueError("Use a short search.")
        rows=self.query({"list":"search","srsearch":query,"srlimit":6}).get("search",[])
        return [{"title":r["title"],"pageid":r["pageid"]} for r in rows if "title" in r and "pageid" in r]

    def read(self,pageid):
        if not re.fullmatch(r"[1-9][0-9]{0,11}",str(pageid)): raise ValueError("Invalid page ID.")
        rows=self.query({"pageids":str(pageid),"prop":"extracts","explaintext":1,"exintro":1,"exchars":4500}).get("pages",[])
        if not rows or rows[0].get("missing"): raise ValueError("Page not found.")
        r=rows[0]
        return {"title":r.get("title",""),"text":r.get("extract","")[:4500],
                "url":"https://en.wikipedia.org/?curid="+str(pageid)}
