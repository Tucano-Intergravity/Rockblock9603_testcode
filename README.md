# Rockblock9603_testcode

RockBLOCK 9603 위성 통신 모듈을 위한 Python GUI 애플리케이션입니다.

## 🚀 주요 기능

- **GUI 인터페이스**: 사용자 친화적인 그래픽 인터페이스
- **COM 포트 설정**: 자동 포트 감지 및 연결 관리
- **AT 명령 지원**: 실시간 AT 명령 전송 및 응답 확인
- **신호 품질 모니터링**: RSSI 실시간 모니터링
- **메시지 전송**: GUI에서 직접 메시지 전송
- **명령줄 모드**: 기존 명령줄 인터페이스도 지원

## 📋 시스템 요구사항

- Python 3.8+
- Windows 10/11 (64-bit)
- COM 포트 (USB-Serial 어댑터)
- RockBLOCK 9603 모듈

## 🛠️ 설치

1. 저장소 클론:
```bash
git clone https://github.com/Tucano_Intergravity/Rockblock9603_testcode.git
cd Rockblock9603_testcode
```

2. 의존성 설치:
```bash
pip install -r requirements.txt
```

## 🎯 사용법

### GUI 모드 (권장)
```bash
python rockblock9603.py --gui
```

### 명령줄 모드
```bash
# 터미널 모드
python rockblock9603.py --port COM3 --terminal

# 메시지 전송
python rockblock9603.py --port COM3 --msg "Hello World"

# 신호 품질 모니터링
python rockblock9603.py --port COM3 --csq-poll
```

## 📱 GUI 기능

### 연결 설정
- COM 포트 자동 감지
- 보드레이트 설정 (9600, 19200, 38400, 57600, 115200)
- 타임아웃 설정
- 실시간 연결 상태 표시

### AT 명령 인터페이스
- AT 명령 입력창
- 실시간 응답 표시
- Enter 키로 명령 전송
- 화면 지우기 기능

### 신호 품질 모니터링
- RSSI 값 실시간 확인
- 연속 모니터링 기능
- 신호 품질 상태 표시

### 메시지 전송
- GUI에서 직접 메시지 전송
- 전송 과정 실시간 표시
- 수신 메시지 자동 확인

## 🔧 주요 AT 명령어

| 명령어 | 설명 | 예시 |
|--------|------|------|
| `AT` | 연결 확인 | `AT` |
| `ATI` | 모듈 정보 | `ATI` |
| `AT+CSQ` | 신호 품질 | `AT+CSQ` |
| `AT+SBDWT` | 텍스트 메시지 작성 | `AT+SBDWT` |
| `AT+SBDIX` | SBD 세션 시작 | `AT+SBDIX` |
| `AT+SBDRT` | 수신 메시지 읽기 | `AT+SBDRT` |

## ⚠️ 주의사항

- **신호 품질**: RSSI가 2 이상일 때 메시지 전송 권장
- **야외 사용**: 실내에서는 신호가 약할 수 있음
- **전원 관리**: 안정적인 전원 공급 필요
- **세션 간격**: 연속 세션은 20초 이상 간격 권장

## 📊 출력 값 설명

- **MO status**: 모바일 발신 결과 코드 (0, 1, 2 등 정상 값, 32/35 오류 등)
- **MT status**: 모바일 수신 상태 코드 (0 수신 없음, 1 수신 있음 등)
- **MT text**: 수신 텍스트(있을 경우)

## 🤝 기여하기

1. Fork the Project
2. Create your Feature Branch (`git checkout -b feature/AmazingFeature`)
3. Commit your Changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the Branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## 📄 라이선스

이 프로젝트는 MIT 라이선스 하에 배포됩니다. 자세한 내용은 `LICENSE` 파일을 참조하세요.

## 📞 지원

문제가 있거나 질문이 있으시면 [Issues](https://github.com/Tucano_Intergravity/Rockblock9603_testcode/issues)를 통해 문의해주세요.
