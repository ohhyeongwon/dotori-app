"""Public food-business listing review. Never exports personal phone numbers."""
import html
import unicodedata
import json
import os
import re
import time
from datetime import datetime
from zoneinfo import ZoneInfo
import signal
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

AREAS = "정자동 수내동 서현동 구미동 궁내동 야탑동 성남 분당 용인 처인구 모현읍 왕산리".split()
SITES = "findjob.co.kr alba.co.kr kyocar.co.kr daangn.com foodnjob.com".split()
FOOD = re.compile("식당|고깃집|정육|갈비|한식|고기|음식점|주방|국밥|치킨|족발|분식|도시락|식육|삼겹살|돈까스|돈가스|김밥|뷔페|급식|피자|육가공")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def search(key, site, area, term):
    place = "분당 " + area if area.endswith("동") else "용인 " + area if area in ("왕산리","모현읍","처인구") else area
    query = urlencode({"query": f"site:{site} {place} {term}", "size": 50})
    req = Request("https://dapi.kakao.com/v2/search/web?" + query,
                  headers={"Authorization": "KakaoAK " + key})
    with build_opener(NoRedirect()).open(req, timeout=6) as response:
        docs = json.load(response)["documents"]
    if not isinstance(docs, list):
        raise ValueError("invalid response")
    return docs


def clean_title(title):
    title = re.sub(r'\(?\d+(?:[.,:~/-]\d+)*\)?\s*(?:만원|원|명|인|시간|시|분|일|개월|년|호|층|건|개|주|번|kg|km|m)?', ' ', title, flags=re.I)
    return ' '.join(re.findall('[가-힣a-zA-Z]+', title))


BLOCK = "공공기관 관공서 학교 어린이집 유치원 병원 요양원 요양병원 편의점 물류센터 택배 배달대행 사무직 경리 청소 미화 경비".split()
EXTRA = {"findjob.co.kr": ["식당", "삼겹살"], "alba.co.kr": ["정육", "식육점"],
         "foodnjob.com": ["고깃집", "갈비"]}
ROLE = re.compile(r'가족같|주방|직원|채용|모집|구함|구인|홀서빙|홀전담|서빙|설거지|설겆이|조리사|알바|파트타임|아르바이트|매니저|직영점에서|일하실|함께할|함께하실|정규직|급구|근무|찬모|시급|월급|급여|보조|직원을|카운터|홀직원|홀담당|배우실|주말|평일')
GENERIC = set("한식 식당 정육점 정육 고깃집 고기집 갈비 삼겹살 식육점 한식당 일반음식점 음식점 맛집 본점 홀 홀매장 매장 전문점 신규 오픈 신규오픈 남 여 남녀 종일 오전 오후 야간 초보 가능 경력 무관 경기 경기도 용인시 성남시 분당구 분당 성남 용인 정자 수내 미금 판교 야탑 서현 정자역 수내역 서현역 야탑역 분당점 정자점 구미점 야탑점 판교점 서현점 수내점".split()+AREAS)


HEAD = re.compile(r'^(?:(?:경기도?|성남시?|용인시?|분당구?|'+ '|'.join(AREAS) +
                  r')(?=\s)|초보\s*(?:부터|가능|환영|우대)?|경력\s*(?:무관|자우대|우대)|신규\s*오픈|급구|긴급|남녀무관|나이무관|학력무관|최고대우)\s*')


def strip_head(label):
    while True:
        short = HEAD.sub('', label, count=1).strip()
        if short == label:
            return short
        label = short


def rank(label):
    label = strip_head(label)
    prefix = ROLE.split(label, 1)[0].strip()
    prefix = re.sub(r'에서$|에서는$', '', prefix).strip()
    tokens = [s for s in prefix.split() if len(s)>1 and s not in GENERIC
              and not s.endswith(('동','역','구에서','요일','환영','우대','지점'))]
    if not tokens:
        return 0, label
    branch = re.search(r'\S{2,}점(?=\s|$)', prefix)
    if branch and branch.start()>0 and any(t in prefix[:branch.start()] for t in tokens) and len(prefix)<=32:
        return 3, prefix[:branch.end()]
    if any(re.search(r'.+(갈비|정육점|식당|국밥|삼겹살|치킨|고깃집|한우|돈까스|분식|족발|김밥|식육점)$', s) for s in tokens):
        return 2, prefix
    return 1, prefix


def check(doc, area, site):
    host = urlsplit(doc["url"]).hostname or ""
    if host != site and not host.endswith("." + site):
        return "irrelevant", ""
    title, body = [html.unescape(re.sub("<[^>]*>", "", doc[k]))
                   for k in ("title","contents")]
    text = title + " " + body
    if area not in text or not FOOD.search(text):
        return "irrelevant", ""
    if area.endswith("동") and "성남" not in text and "분당" not in text:
        return "irrelevant", ""
    compact = re.sub(r'\s+', '', text)
    if any(s in compact for s in BLOCK):
        return "blocked", ""
    return "eligible", clean_title(unicodedata.normalize("NFKC", title))


def interrupt(signum, frame):
    raise TimeoutError("request time budget exhausted")


def display_count(doc):
    """Count complete mobile-shaped occurrences without retaining contact values."""
    pattern = r'(?<!\d)010[-\s.]?[0-9]{4}[-\s.]?[0-9]{4}(?!\d)'
    return sum(1 for field in ('title', 'contents')
               for _ in re.finditer(pattern, html.unescape(re.sub('<[^>]*>', '', doc[field]))))


def allowed(url, site):
    u = urlsplit(url)
    return (u.scheme in ('http','https') and not u.username and not u.password
            and u.port in (None,80,443) and (u.hostname==site or (u.hostname or '').endswith('.'+site))
            and '\\' not in u.netloc)


def inspect_page(site, url):
    from urllib.error import HTTPError
    class LocalRedirect(HTTPRedirectHandler):
        max_redirections = 3
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            if allowed(newurl,site) and not re.search('login|signin',newurl,re.I):
                return super().redirect_request(req,fp,code,msg,headers,newurl)
            return None
    if not allowed(url,site):
        return 'invalid_url'
    try:
        with build_opener(LocalRedirect()).open(url,timeout=5) as response:
            if 'html' not in response.headers.get_content_type():
                return 'non_html'
            buf = response.read(3000001)
            if len(buf)>3000000:
                return 'oversize'
            enc = response.headers.get_content_charset() or ('cp949' if re.search(b'euc-kr|cp949',buf[:4096],re.I) else 'utf8')
            page = response.status
            raw = buf.decode(enc,'replace')
    except HTTPError as e:
        if 300<=e.code<400 and re.search('login|signin',e.headers.get('Location',''),re.I):
            return 'login_redirect'
        return 'http_'+str(e.code)
    text = html.unescape(re.sub('<[^>]+>', ' ', re.sub(r'(?is)<!--.*?-->|<(script|style)\b.*?</\1>', ' ', raw)))
    def has(prefix):
        return bool(re.search(r'(?<!\d)'+prefix+r'[-. \t]?\d{3,4}[-. \t]?\d{4}(?!\d)',html.unescape(raw)))
    flags = [str(page)]
    if has('010'):
        flags.append('010')
    if has('050[0-9]?'):
        flags.append('050')
    if re.search('안심번호|안심전화',text):
        flags.append('relay_label')
    if re.search(r'로그인\s*(후|이 필요|해야|하셔야)',text):
        flags.append('login_hint')
    if re.search('마감된 공고|삭제된 공고|종료된 공고|존재하지 않는 공고',text):
        flags.append('expired_hint')
    if re.search(r'(?i)enable javascript|javascript is required|자바스크립트.{0,12}활성화',raw):
        flags.append('js_hint')
    if re.search(r'전화번호\s*(보기|확인)|연락처\s*(보기|확인)',text):
        flags.append('reveal_button')
    if re.search(r'(?i)JobPosting|채용상세|공고상세|모집.?근무조건|근무환경|모집조건',raw):
        flags.append('detail_hint')
    return '+'.join(flags)


def audit(ordered, links):
    from collections import Counter
    counts = Counter()
    seen = set()
    for key in ordered[:20]:
        site,url = links[key]
        if url in seen:
            continue
        seen.add(url)
        try:
            signal.setitimer(signal.ITIMER_REAL,5)
            status = inspect_page(site,url)
        except Exception as exc:
            status = type(exc).__name__
        finally:
            signal.setitimer(signal.ITIMER_REAL,0)
        counts[status] += 1
        time.sleep(.35)
    print('AUDIT',len(seen),dict(counts),flush=True)


def main():
    key = os.getenv("KAKAO_REST_API_KEY","").strip()
    if not key:
        raise SystemExit("KAKAO_REST_API_KEY missing")
    found = {}
    links = {}
    with_display = set()
    occurrences = kept_occurrences = 0
    stamp = datetime.now(ZoneInfo('Asia/Seoul')).strftime('%m.%d.AI')
    local_keys = set()
    exclude = os.getenv("EXCLUDE_GENERIC","true").lower() != "false"
    total = [0]*5
    ok = 0
    deadline = time.monotonic() + 480
    signal.signal(signal.SIGALRM, interrupt)
    attempts = 0
    visited = set()
    for site in EXTRA:
        if time.monotonic() >= deadline:
            print("SKIPPED",site,flush=True)
            continue
        before = len(found)
        success = errors = 0
        counts = [0]*5
        for term in ["주방"] + EXTRA.get(site, []):
            areas = (AREAS[:6] if site == "daangn.com" else AREAS) if term == "주방" else ["분당","용인"]
            for area in areas:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or attempts >= 54:
                    break
                try:
                    attempts += 1
                    visited.add(site)
                    signal.setitimer(signal.ITIMER_REAL, min(6, remaining))
                    try:
                        docs = search(key, site, area, term)
                    finally:
                        signal.setitimer(signal.ITIMER_REAL, 0)
                    for doc in docs:
                        n = display_count(doc)
                        occurrences += n
                        state, label = check(doc, area, site)
                        counts[0] += 1
                        if state == "irrelevant":
                            counts[1] += 1
                            continue
                        if state == "blocked":
                            counts[2] += 1
                            continue
                        score, name = rank(label)
                        if not name or (exclude and not score):
                            counts[3] += 1
                            continue
                        counts[4] += 1
                        ident = name.replace(" ", "").casefold()
                        local_keys.add((area, ident))
                        if not ident:
                            continue
                        if n:
                            kept_occurrences += n
                            with_display.add(ident)
                        if ident not in found or score > found[ident][0]:
                            links[ident] = (site, doc["url"])
                            found[ident] = score, f"{name} / {area} {stamp}"
                    success += 1
                except Exception as exc:
                    errors += 1
                    code = getattr(exc, "code", None)
                    print(site, area, term, type(exc).__name__, code, flush=True)
                    if code in (401,403,429):
                        deadline = 0
                        break
                time.sleep(max(0, min(.25, deadline - time.monotonic())))
        ok += success
        total = [a+b for a,b in zip(total,counts)]
        print(site, "success", success, "errors", errors, "raw irrelevant blocked generic kept", *counts, "added",len(found)-before, flush=True)
    if time.monotonic() >= deadline:
        print("PARTIAL search interrupted; counts cover processed responses only", flush=True)
    print("ATTEMPTS", attempts, "UNQUERIED", sorted(set(SITES)-visited), flush=True)
    if not ok:
        raise SystemExit("all searches failed")
    ordered = sorted(found, key=lambda k: -found[k][0])
    if os.getenv("DETAIL_CHECK") == "once":
        audit(ordered,links)
    lines = [found[k][1] for k in ordered[:50]]
    missing = [found[k][1] for k in ordered if k not in with_display]
    print("DISPLAY raw_occurrences", occurrences, "kept_occurrences", kept_occurrences,
          "titles_with_display",len(with_display),"no_display",len(missing))
    Path("review_no_phone.txt").write_text("".join(x+"\n" for x in missing),encoding="utf-8")
    print("MERGE area_keys",len(local_keys),"cross_area_removed",len(local_keys)-len(found))
    print("TOTAL raw irrelevant blocked generic kept", *total, "unique",len(found),"review",len(lines))
    if lines:
        out = Path("review.txt")
        out.write_text("\n".join(lines)+"\n", encoding="utf-8")
        for line in out.read_text(encoding="utf-8").splitlines()[:5]:
            print("PREVIEW",line)


if __name__ == "__main__":
    main()
