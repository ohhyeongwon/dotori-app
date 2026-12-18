"""Public food-business listing review. Never exports personal phone numbers."""
import html
import json
import os
import re
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

AREAS = "정자동 수내동 서현동 구미동 궁내동 야탑동 성남 분당 용인 처인구 모현읍 왕산리".split()
SITES = "findjob.co.kr alba.co.kr kyocar.co.kr daangn.com foodnjob.com".split()
FOOD = re.compile("식당|정육|갈비|한식|고기|음식점|주방|국밥|치킨|족발|분식|도시락|식육|삼겹살|돈까스|돈가스|김밥|뷔페|급식|피자|육가공")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def search(key, site, area):
    place = "분당 " + area if area.endswith("동") else "용인 " + area if area in ("왕산리","모현읍","처인구") else area
    query = urlencode({"query": f"site:{site} {place} 주방", "size": 50})
    req = Request("https://dapi.kakao.com/v2/search/web?" + query,
                  headers={"Authorization": "KakaoAK " + key})
    with build_opener(NoRedirect()).open(req, timeout=8) as response:
        docs = json.load(response)["documents"]
    if not isinstance(docs, list):
        raise ValueError("invalid response")
    return docs


def clean_title(title):
    title = re.sub(r'\(?\d+(?:[.,:~/-]\d+)*\)?\s*(?:만원|원|명|인|시간|시|분|일|개월|년|호|층|건|개|주|번|kg|km|m)?', ' ', title, flags=re.I)
    return ' '.join(re.findall('[가-힣a-zA-Z]+', title))


def candidate(doc, area, site):
    host = urlsplit(doc["url"]).hostname or ""
    if host != site and not host.endswith("." + site):
        return
    title, body = [html.unescape(re.sub("<[^>]+>", " ", doc[k]))
                   for k in ("title","contents")]
    text = title + " " + body
    if area not in text or not FOOD.search(text):
        return
    if area.endswith("동") and "성남" not in text and "분당" not in text:
        return
    label = clean_title(title.replace(area, " "))
    if label:
        return label


def main():
    key = os.getenv("KAKAO_REST_API_KEY","").strip()
    if not key:
        raise SystemExit("KAKAO_REST_API_KEY missing")
    found = {}
    ok = 0
    for site in SITES:
        before = len(found)
        success = errors = hits = 0
        for area in AREAS:
            try:
                docs = search(key, site, area)
                hits += len(docs)
                for doc in docs:
                    label = candidate(doc, area, site)
                    if label:
                        found.setdefault((area, label), site)
                success += 1
            except Exception as exc:
                errors += 1
                code = getattr(exc, "code", None)
                print(site, area, type(exc).__name__, code)
                if code in (401,403,429):
                    raise SystemExit("API authorization or quota error")
            time.sleep(.3)
        ok += success
        print(site, "success", success, "errors", errors, "hits", hits, "unique_added", len(found)-before)
    if not ok:
        raise SystemExit("all searches failed")
    lines = [f"{area} {title}" for area, title in found][:50]
    print("matched_unique", len(found), "review_titles", len(lines))
    for line in lines[:5]:
        print("PREVIEW", line)
    if lines:
        Path("review.txt").write_text("\n".join(lines)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
