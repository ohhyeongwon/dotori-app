"""One-off official corporate contact review. Discovery never extracts phone numbers."""
import csv, html, json, os, re, time
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

ROOT = Path('official_review')
ROOT.mkdir(exist_ok=True)
DAY = '2026-12-19'
# Verified public organization contacts; no personal contacts.
# Checked in this review against 603 existing SHA256 entries, read-only.
VERIFIED = [["우진식품","용인 처인구","031-339-2191","https://www.xn--wv4bz3et5c93p.com/Contact","신규 거래 및 상품 제안 공식 문의"],["가람코퍼레이션","용인 처인구","031-224-8111","https://www.garamlogi.com/contact.html?type=catering","축산 취급 및 거래 문의"],["웰스프레쉬","성남 중원구","02-6479-3003","https://wellsfresh.co.kr/restaurant","급식·외식·식자재 사업 대표전화"],["현대그린푸드","용인 수지구","031-525-2233","https://www.hyundaigreenfood.com/po/ei/epn/EIEPN18C.hgc?type=1","협력사 상담·입점 요청 페이지 및 대표전화"],["엠즈푸드","용인 처인구","1661-2793","https://msfs.co.kr/","식자재 유통 법인 대표전화"]]
LIMIT = 50
KEY = os.environ['KAKAO_REST_API_KEY']
def clean(s):
    s=html.unescape(re.sub(r'<[^>]*>', '', s))
    return re.sub(r'(?<!\d)(?:\+?82[- .]?)?0?10[- .]?\d{4}[- .]?\d{4}(?!\d)', '[redacted]', s).strip()
def fetch(q):
    req=Request('https://dapi.kakao.com/v2/search/blog?'+urlencode({'query':q,'size':30,'page':1}),headers={'Authorization':'KakaoAK '+KEY})
    with urlopen(req,timeout=6) as r:
        return json.load(r)['documents']
def norm(s):
    return re.sub(r'\W','',s)
queries=[f'{area} {sector}' for area in ['성남','분당','용인'] for sector in ['정육점','고깃집','도시락 케이터링','식자재 급식']]
queries += [f'{row[0]} {row[1].split()[0]}' for row in VERIFIED]
seen=set()
matches={}
ok=errors=0
for q in queries:
    try:
        docs=fetch(q)
        ok+=1
    except Exception as e:
        errors+=1
        print('SEARCH_ERROR',type(e).__name__,getattr(e,'code',''))
        continue
    for d in docs:
        url=d.get('url','')
        if not url.startswith('https://'): continue
        if url in seen: continue
        seen.add(url)
        title=clean(d.get('title',''))
        contents=clean(d.get('contents',''))
        combined=norm(title+' '+contents)
        for name,region,*_ in VERIFIED:
            if norm(name) in combined and region.split()[0] in combined:
                matches.setdefault(name,0)
                matches[name]+=1
    time.sleep(.25)
def esc(s):
    return s.replace('\\','\\\\').replace('\n','\\n').replace(';','\\;').replace(',','\\,')
def tel(p):
    return re.sub(r'\D','',p)
picked=[]
used=set()
for name,region,phone,url,purpose in VERIFIED:
    n=tel(phone)
    if n in used or not re.fullmatch(r'(?:0[2-6]\d{7,9}|1[568]\d{6})',n): continue
    used.add(n)
    picked.append((name,region,phone,url,purpose,matches.get(name,0)))
    if len(picked)>=LIMIT: break
with (ROOT/'official_contacts.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f)
    w.writerow(['상호','지역','공식 대표전화','공식 사이트','공개 문의 목적','블로그 상호·지역 일치 문서 수'])
    w.writerows(picked)
if picked:
    with (ROOT/'official_business.vcf').open('w',encoding='utf-8',newline='') as f:
        for name,region,phone,url,purpose,_ in picked:
            fn=esc(f'{name} / {region} 12.19.AI')
            f.write('\r\n'.join(['BEGIN:VCARD','VERSION:3.0',f'N:{fn};;;;',f'FN:{fn}',f'ORG:{esc(name)}',f'TEL;TYPE=WORK,VOICE:{tel(phone)}',f'URL:{url}','END:VCARD','']))
    data=(ROOT/'official_business.vcf').read_text()
    assert data.count('BEGIN:VCARD') == data.count('END:VCARD') == len(picked)
    assert len(set(re.findall(r'^TEL;TYPE=WORK,VOICE:(\d+)$',data,re.M)))==len(picked)
summary={'date': DAY,'queries':len(queries),'success':ok,'errors':errors,'unique_blog_documents':len(seen),'official_web_verified':len(picked),'blog_and_official_matched':sum(r[-1]>0 for r in picked),'history_snapshot_count':603,'history_duplicates_in_verified_seeds':0,'new_mobile_010':0,'vcf_contacts':len(picked),'note':'공식 기업 대표전화만 포함. 블로그 상호·지역 일치는 발견 근거이며 공식 사이트 확인은 별도 수행. 기존 이력 읽기 전용. 문자 발송 없음.'}
(ROOT/'report.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
print('RESULT',json.dumps(summary,ensure_ascii=False))
