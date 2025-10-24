# Tucano-Intergravity GitHub 업로드 명령어

## 🚀 GitHub에 업로드하는 방법

### 방법 1: Git 명령어 사용 (권장)

```bash
# 1. Git 저장소 초기화
git init

# 2. 모든 파일 추가
git add .

# 3. 첫 번째 커밋 생성
git commit -m "Initial commit: Tucano-Intergravity - RockBLOCK 9603 GUI"

# 4. 메인 브랜치로 설정
git branch -M main

# 5. GitHub 원격 저장소 추가 (yourusername을 실제 GitHub 사용자명으로 변경)
git remote add origin https://github.com/yourusername/Tucano-Intergravity.git

# 6. GitHub에 푸시
git push -u origin main
```

### 방법 2: GitHub Desktop 사용

1. [GitHub Desktop](https://desktop.github.com/) 다운로드 및 설치
2. GitHub에서 새 저장소 생성:
   - Repository name: `Tucano-Intergravity`
   - Description: `RockBLOCK 9603 Satellite Communication GUI Application`
   - Public/Private 선택
   - README, .gitignore, license는 체크하지 않음 (이미 있음)
3. GitHub Desktop에서 "Clone a repository from the Internet" 선택
4. 생성한 저장소 URL 입력: `https://github.com/yourusername/Tucano-Intergravity.git`
5. 로컬 폴더 선택: `C:\Users\USER\Desktop\Work\2025\_iridium\Rockblock9603_testcode`
6. 파일들을 스테이징하고 커밋 메시지 입력
7. "Push origin" 클릭

### 방법 3: GitHub 웹사이트에서 직접 업로드

1. [GitHub.com](https://github.com)에서 새 저장소 생성:
   - Repository name: `Tucano-Intergravity`
   - Description: `RockBLOCK 9603 Satellite Communication GUI Application`
   - Public/Private 선택
   - README, .gitignore, license는 체크하지 않음
2. "uploading an existing file" 선택
3. 다음 파일들을 드래그 앤 드롭으로 업로드:
   - `rockblock9603.py`
   - `requirements.txt`
   - `README.md`
   - `LICENSE`
   - `.gitignore`
4. 커밋 메시지 입력: "Initial commit: Tucano-Intergravity - RockBLOCK 9603 GUI"
5. "Commit changes" 클릭

## 📋 GitHub 저장소 설정 권장사항

**저장소 이름**: `Tucano-Intergravity`
**설명**: "RockBLOCK 9603 Satellite Communication GUI Application"
**태그**: `python`, `gui`, `satellite`, `rockblock`, `iridium`, `tkinter`, `tucano`, `intergravity`
**라이선스**: MIT License
**언어**: Python

## 🔧 주의사항

- `yourusername`을 실제 GitHub 사용자명으로 변경해주세요
- GitHub 저장소를 먼저 생성한 후 명령어를 실행하세요
- 첫 번째 업로드 후에는 `git add .`, `git commit -m "메시지"`, `git push`로 업데이트할 수 있습니다
