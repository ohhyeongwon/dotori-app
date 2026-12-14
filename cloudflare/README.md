# 무료 커스텀 도메인 운영

목표:
- Streamlit Community Cloud는 그대로 사용
- GitHub Actions가 6시간마다 앱을 방문해 12시간 무트래픽 휴면을 피함
- Cloudflare Workers Free가 dotoridapanda.co.kr 요청을 Streamlit 원본으로 프록시
- 방문자 주소창에는 dotoridapanda.co.kr 유지

## 1. Cloudflare에 도메인 추가
Cloudflare Free 플랜으로 dotoridapanda.co.kr을 추가하고 안내되는 두 개의 네임서버를 확인한다.

## 2. 가비아 네임서버 변경
가비아 > My가비아 > 서비스 관리 > 도메인 통합 관리툴 > dotoridapanda.co.kr > 네임서버에서
기존 값을 Cloudflare가 안내한 두 개의 네임서버 호스트명으로 교체한다.

## 3. Worker 생성
Cloudflare Workers & Pages에서 새 Worker를 만들고 `cloudflare/worker.js` 내용을 배포한다.

## 4. 커스텀 도메인 연결
Worker > Settings > Domains & Routes > Add > Custom Domain에서
`dotoridapanda.co.kr`을 연결한다.

## 5. 확인
- https://dotoridapanda.co.kr 접속
- 주소창이 dotoridapanda.co.kr로 유지되는지 확인
- 시세표 열기, 다운로드, 카카오톡 버튼, 방문수/좋아요 기능 확인

주의:
- GitHub public repo의 scheduled workflow는 저장소 활동이 60일 없으면 GitHub가 자동 비활성화할 수 있다.
