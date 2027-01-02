"""Public-interest briefing: collect headlines, source links and dates only."""
import concurrent.futures, datetime as dt, email.utils, html, json, re, sys, unicodedata
import urllib.parse as up, urllib.request as ur, xml.etree.ElementTree as ET
from pathlib import Path

UTC=dt.timezone.utc
NOW=dt.datetime.now(UTC)
DAYS=30
OUT=Path(__file__).resolve().parents[1]/"briefing.json"
def text(s):return re.sub(r"\s+"," ",html.unescape(str(s or ""))).strip()
def folded(s):
    return "".join(c for c in unicodedata.normalize("NFD",text(s).lower().replace("đ","d")) if unicodedata.category(c)!="Mn")
def match(s,pat):return bool(re.search(pat,folded(s),re.I))
def safe_url(value):
    try:
        p=up.urlsplit(value.strip())
        return value.strip() if p.scheme in ("https","http") and p.hostname and not p.username and not p.password else ""
    except Exception:return ""
def valid_date(s):
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}",str(s)):v=dt.datetime.fromisoformat(str(s)).replace(tzinfo=UTC)
        else:
            try:v=email.utils.parsedate_to_datetime(s)
            except Exception:v=dt.datetime.fromisoformat(str(s).replace("Z","+00:00"))
            if v.tzinfo is None:v=v.replace(tzinfo=UTC)
        v=v.astimezone(UTC)
        return v.isoformat().replace("+00:00","Z") if NOW-dt.timedelta(days=DAYS)<=v<=NOW+dt.timedelta(hours=2) else ""
    except Exception:return ""
def rss_search(q,lang="vi",gl="VN",ce="VN:vi"):
    return "https://news.google.com/rss/search?"+up.urlencode({"q":q,"hl":lang,"gl":gl,"ceid":ce})
SOURCES={
 "vn_property":("VnExpress Bất động sản","https://vnexpress.net/rss/bat-dong-san.rss","project","rss"),
 "vn_business":("VnExpress Kinh doanh","https://vnexpress.net/rss/kinh-doanh.rss","auto","rss"),
 "project_news":("Dự án xây dựng Việt Nam",rss_search('("khởi công" OR "động thổ" OR "xây dựng" OR "cất nóc" OR "nhà đầu tư") ("căn hộ" OR "khách sạn" OR "khu đô thị" OR "bệnh viện" OR "trung tâm thương mại") when:30d'),"project","google"),
 "material_news":("VLXD & nội thất",rss_search('("vật liệu xây dựng" OR "nội thất" OR "phụ kiện cửa" OR "tủ bếp" OR "khóa cửa") ("dự án" OR "thị trường" OR "xây dựng") when:30d'),"project","google"),
 "export_vn":("Xuất khẩu Việt Nam",rss_search('("xuất khẩu" OR "thuế quan" OR "phòng vệ thương mại") ("gỗ" OR "nội thất" OR "phụ kiện" OR "vật liệu xây dựng" OR "EUDR") when:30d'),"export","google"),
 "export_us":("Thương mại Mỹ",rss_search('("Vietnam" OR "Vietnamese") ("furniture" OR "cabinet" OR "wood products" OR "tariffs") when:30d',"en-US","US","US:en"),"export","google"),
 "export_eu":("Thương mại EU",rss_search('("EUDR" OR "CBAM" OR "EU customs" OR "anti-dumping") ("wood" OR "furniture" OR "Vietnam" OR "steel") when:30d',"en-US","US","US:en"),"export","google"),
 "eu_official":("European Commission – Trade","https://policy.trade.ec.europa.eu/node/2/rss_en","export","rss"),
 "us_official":("US Federal Register","https://www.federalregister.gov/api/v1/documents.json?"+up.urlencode({"per_page":50,"order":"newest","conditions[term]":"Vietnam wood furniture steel nails tariff OR antidumping","conditions[publication_date][gte]":(NOW-dt.timedelta(days=DAYS)).date().isoformat()}),"export","federal"),
}
ALLOWED=set("""vnexpress.net vneconomy.vn cafeland.vn baodautu.vn cafef.vn vietnamfinance.vn baoxaydung.vn moc.gov.vn baochinhphu.vn moit.gov.vn congthuong.vn vietnamplus.vn vietnamnet.vn nhandan.vn tuoitre.vn thanhnien.vn dantri.com.vn znews.vn vtv.vn vtvgo.vn vov.vn qdnd.vn sggp.org.vn tienphong.vn laodong.vn daidoanket.vn dangcongsan.vn baonghean.vn baothanhhoa.vn vietnamnews.vn vir.com.vn vietnambiz.vn vnbusiness.vn haiquanonline.com.vn nongnghiepmoitruong.vn thuonghieucongluan.com.vn thuonghieusanpham.vn baolamdong.vn baovanhoa.vn nguoiquansat.vn vietnam-briefing.com reuters.com apnews.com cbp.gov ustr.gov trade.gov federalregister.gov europa.eu eurometal.net woodcentral.com.au fastenerandfixing.com furnituretoday.com furnitureworld.com resourcewise.com theloadstar.com dhl.com""".split())
def trusted(u):
    h=(up.urlsplit(u).hostname or "").lower()
    return any(h==a or h.endswith("."+a) for a in ALLOWED) or h.endswith(".gov.vn")
def project(s):
    if match(s,r"khong khoi thuoc|benh an dien tu|an toan giao thong|quan ly xe tai|thuy dien|thuy loi|dien gio|dien mat troi|xe tai cho vat lieu|xay dung moi truong|tuyen truyen|hoat dong tu thien"):return False
    asset=r"khu do thi|khu dan cu|can ho|chung cu|khach san|resort|benh vien|trung tam thuong mai|nha o xa hoi|nha o|van phong|toa nha|biet thu|khu nghi duong|trung tam hoi nghi|nha may vat lieu|nha may noi that|khu phuc hop|cong trinh dan dung"
    action=r"khoi cong|dong tho|cat noc|xay dung|cong trinh|nha dau tu|phe duyet|chap thuan|mo thau|thi cong|ban giao|trien khai|dau tu|quy hoach|du an"
    material=r"vat lieu xay dung|noi that|phu kien cua|tu bep|khoa cua|go noi that|hoan thien|thiet bi ve sinh|thiet bi nha bep"
    return (match(s,asset) and match(s,action)) or (match(s,material) and match(s,r"du an|thi truong|xay dung|noi that|san xuat|hoan thien|dau tu"))
def export(s):
    product=("gỗ" in s.lower()) or match(s,r"\b(?:noi that|phu kien|vat lieu xay dung|furniture|cabinet|wood|timber|plywood|hardware|fastener|steel|thep|nhom|aluminium|aluminum|lighting|ceramic|gach)\b")
    policy=r"xuat khau|nhap khau|thuong mai|thue quan|phong ve|chong ban pha gia|xuat xu|tariff|import|export|trade|anti.dumping|countervailing|customs|supply chain|eudr|cbam|quota|regulation"
    region=r"viet nam|vietnam|hoa ky|\bmy\b|chau au|europe|\beu\b|evfta|u\.s\.|united states|\bus\b"
    if match(s,r"ca phe|thuy san|tom\b|gao\b|chip ai|ban dan|dau mo|dairy|coffee|seafood|semiconductor|rice\b|agricultur") and not product:return False
    return product and match(s,policy) or match(s,region) and match(s,r"thue quan|tariff|eudr|cbam|xuat xu|rules of origin|phong ve thuong mai|anti.dumping|countervailing")
def tags(title,cat):
    patterns=[(r"eudr|go\b|wood|timber|plywood","Gỗ & truy xuất nguồn gốc"),(r"cbam|carbon","CBAM & carbon"),(r"tariff|thue quan|anti.dumping|countervailing|phong ve|chong ban pha gia|quota","Thuế & phòng vệ thương mại"),(r"noi that|furniture|cabinet|tu bep|hardware|phu kien|khoa cua","Nội thất & phụ kiện"),(r"vat lieu|steel|thep|fastener|nhom|aluminium","Vật liệu & kim khí"),(r"khach san|resort|nghi duong","Khách sạn & nghỉ dưỡng"),(r"benh vien","Y tế"),(r"can ho|chung cu|khu do thi|nha o|khu dan cu","Nhà ở & đô thị"),(r"khoi cong|dong tho|cat noc|nha dau tu|du an|xay dung","Cơ hội dự án")]
    return [label for pat,label in patterns if match(title,pat)][:2] or ["Dự án & vật liệu" if cat=="project" else "Thương mại quốc tế"]
def fetch_source(key,spec):
    name,url,category,kind=spec
    try:
        with ur.urlopen(ur.Request(url,headers={"User-Agent":"Hafele-Briefing/1.0 (public headline reader)","Accept":"application/rss+xml, application/xml, application/json, text/xml"}),timeout=22) as response:
            raw=response.read(4_000_001)
        if len(raw)>4_000_000:raise ValueError("response too large")
        items=[]
        if kind=="federal":
            for x in json.loads(raw).get("results",[]):
                items.append((x.get("title"),x.get("html_url"),x.get("publication_date"),name,url))
        else:
            root=ET.fromstring(raw)
            for x in root.findall(".//item")[:150]:
                src=x.find("source")
                publisher=text(src.text if src is not None else name)
                if publisher.startswith("VnExpress"):publisher="VnExpress"
                if publisher.startswith("https://"):publisher=up.urlsplit(publisher).netloc
                origin=src.attrib.get("url","") if src is not None else url
                if kind=="google" and not trusted(origin):continue
                title=text(x.findtext("title"))
                if kind=="google" and publisher and title.endswith(" - "+publisher):title=title[:-len(publisher)-3]
                items.append((title,x.findtext("link"),x.findtext("pubDate"),publisher,origin))
        rows=[]
        for title,link,date,publisher,origin in items:
            title=text(title)
            link=safe_url(link or "")
            date=valid_date(date)
            if not title or not link or not date:continue
            cat=category if category!="auto" else "export" if export(title) else "project"
            if not (project(title) if cat=="project" else export(title)):continue
            if kind=="federal" and not match(title,r"vietnam|viet nam|cabinet|wood|plywood|furniture|steel nails"):continue
            rows.append({"title":title[:300],"url":link,"publishedAt":date,"category":cat,"sourceName":publisher,"tags":tags(title,cat),"sourceUrl":safe_url(origin),"official":kind=="federal" or "europa.eu" in up.urlsplit(origin).netloc or up.urlsplit(origin).netloc.endswith(".gov.vn"),"feed":key})
        return key,{"name":name,"ok":True,"scanned":len(items),"matched":len(rows),"rows":rows}
    except Exception as e:return key,{"name":name,"ok":False,"scanned":0,"matched":0,"error":type(e).__name__,"rows":[]}
def unique_key(r):
    p=up.urlsplit(r["url"]);return (p.netloc.lower(),p.path.rstrip("/"),p.query if p.netloc=="news.google.com" else "")
def valid_stamp(value):
    try:
        d=dt.datetime.fromisoformat(str(value).replace("Z","+00:00"))
        if d.tzinfo is None or d.astimezone(UTC)>NOW+dt.timedelta(hours=2):return None
        return d.astimezone(UTC).isoformat().replace("+00:00","Z")
    except (TypeError,ValueError):return None

def build_payload(prev,results):
    checked=NOW.isoformat().replace("+00:00","Z")
    good=[k for k,v in results.items() if v["ok"]]
    previous=valid_stamp(prev.get("updatedAt"))
    prior={r.get("id") or r.get("name"):r for r in prev.get("sources",[]) if isinstance(r,dict)}
    if not good and (not previous or not isinstance(prev.get("items"),list)):
        return None
    sources=[]
    for key,value in results.items():
        prior_row=prior.get(key,prior.get(value["name"],{}))
        last=valid_stamp(prior_row.get("lastSuccessAt"))
        if not last and prior_row.get("ok") is True:last=previous
        out={k:v for k,v in value.items() if k!="rows"}
        out.update(id=key,lastCheckAt=checked,lastSuccessAt=checked if value["ok"] else last)
        sources.append(out)
    complete=valid_stamp(prev.get("lastCompleteAt"))
    if not complete and previous and prev.get("sourcesOK")==len(SOURCES) and prev.get("sourcesTotal")==len(SOURCES):complete=previous
    if len(good)==len(results)==len(SOURCES):complete=checked
    if not good:
        # The attempt is observable, but the last successful data and headlines remain intact.
        items=prev["items"]
    else:
        # Keep recent old items even if they rotate out of RSS, and retain last successful data for a failed feed.
        rows={}
        for r in prev.get("items",[]):
            if r.get("feed") in SOURCES and valid_date(r.get("publishedAt")) and safe_url(r.get("url","")) and (project(r.get("title","")) if r.get("category")=="project" else export(r.get("title",""))):rows[unique_key(r)]=r
        for result in results.values():
            for r in result["rows"]:rows[unique_key(r)]=r
        dedup={}
        for r in rows.values():
            key=(folded(r["title"]),folded(r["sourceName"]).replace("bao ","",1))
            existing=dedup.get(key)
            if existing is None or ("news.google.com" in existing["url"] and "news.google.com" not in r["url"]):dedup[key]=r
        items=sorted(dedup.values(),key=lambda r:r["publishedAt"],reverse=True)[:500]
    return {"schema":"hafele-briefing.v1","updatedAt":checked if good else previous,"checkedAt":checked,"lastCompleteAt":complete,"scanned":sum(x["scanned"] for x in results.values()),"sourcesOK":len(good),"sourcesTotal":len(results),"sources":sources,"items":items}

def main():
    prev={}
    if OUT.exists():
        try:prev=json.loads(OUT.read_text(encoding="utf-8"))
        except Exception:pass
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results=dict(pool.map(lambda pair:fetch_source(*pair),SOURCES.items()))
    payload=build_payload(prev,results)
    if payload is None:
        print("No feed succeeded and no valid previous snapshot; no data created.",file=sys.stderr);return 1
    tmp=OUT.with_suffix(".tmp");tmp.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8");tmp.replace(OUT)
    print(f"{payload['sourcesOK']}/{payload['sourcesTotal']} sources, {len(payload['items'])} headlines")
    for x in payload["sources"]:print(x)
    if not payload["sourcesOK"]:print("No feed succeeded; preserved previous data and recorded the failed attempt.",file=sys.stderr)
    return 0
if __name__=="__main__":sys.exit(main())
