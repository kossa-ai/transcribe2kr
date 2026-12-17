# KOSSA 판 transcribe2kr — 윈도우용 한국어 받아쓰기 엔진

[KOSSA 영상 편집기](https://github.com/kossa-ai/videoedit)(사내 Windows 앱, 비공개)의 **고사양 엔진**이다.
[jayl930/transcribe2kr.cpp](https://github.com/jayl930/transcribe2kr.cpp)(Apache-2.0)를 가져와 윈도우·NVIDIA로
빌드하고, 원작자의 새 버전을 비교해 나을 때만 들인다.

이 폴더(`kossa/`)와 `NOTICE` 의 "(kossa)" 부분만 우리가 더한 것이다. 나머지는 원작자 그대로다.
Cohere나 원작자와 관계없고, 그쪽이 보증한 것도 아니다.

## 왜 이 엔진인가 (2026-12-17 실측)

세바시 강연 4개(78분), 사람이 올린 자막을 정답으로, RTX 4070 Ti.

| | 글자 오류율 (전체) | 그대로 적힌 자막 2개 | 78분 처리 | 그래픽카드 메모리 |
|---|---|---|---|---|
| Whisper large-v3-turbo (앱 기본 엔진) | 7.67% | 3.06% | 84초 | 약 2GB |
| Cohere Transcribe 2.0 공식 (PyTorch) | 7.59% | 2.56% | 21초 | 8.2GB |
| **이 엔진** (같은 모델 q8_0, CUDA) | **7.57%** | **2.57%** | **16초** | **약 2.8GB** |

- 그대로 적힌 자막에서 틀린 글자가 기본 엔진보다 16% 적다(3.06% → 2.57%).
- 공식판과 정확도가 같고, 받을 양(2.3GB vs 약 9GB)과 그래픽카드 메모리가 훨씬 적다.
- 전체 CER 차이가 작아 보이는 것은 자막을 줄여 적은 영상 둘이 모두를 9~14%로 끌어올리기 때문이다.
  뜻이 바뀌는 오류("포기해야" → "고개해야", "오기 전까지" → "어기천까지")가 실제로 줄었다.
- 기본 엔진만 맞은 곳은 숫자 표기("1급" vs "일급")뿐이었다. 뒤처리는 아직 없다(숙제).

## 빌드

`kossa\build-windows.bat` 하나로 `dist\transcribe2kr-win-cuda12.zip` 이 나온다. 준비물은 그 파일 머리에 있다.

- **경로에 한글이 없어야 한다.** nvcc가 한글 경로를 못 연다. 윈도우 사용자 이름이 한글이면 기본 TEMP
  (`C:\Users\이름\AppData\Local\Temp`)에서 `cannot open source file` 로 죽어서, 스크립트가 TEMP를 `tmp\` 로 돌린다.
- **zlib** 이 윈도우에는 없다(반복 루프 검사에 쓴다). 스크립트가 받아서 정적으로 넣는다.
- **CUDA 12.x 로 빌드한다.** 앱의 "그래픽카드 가속" 이 받는 `cublas64_12.dll`·`cublasLt64_12.dll` 을 그대로
  쓰기 위해서다. 그래서 zip에는 `cudart64_12.dll` 만 넣는다.
- 그래픽카드 세대: 61(GTX 10) · 75(GTX 16·RTX 20) · 86(RTX 30) · 89(RTX 40) · 120(RTX 50).
- `.bat` 안에는 영문만 쓴다 — cmd가 파일을 콘솔 코드페이지로 읽어 한글이 깨진다.
- 소스는 고치지 않았다. 애플 전용 코드(Accelerate·Metal)에는 원작자가 이미 일반 C++ 대체 경로를 둬서
  윈도우에서도 그대로 컴파일된다.

## 비교 (원작자 변경 받기)

```
git fetch upstream
git log --oneline main..upstream/main          # 무엇이 바뀌었나
git switch -c try-upstream && git merge upstream/main
kossa\build-windows.bat
python kossa\bench\bench.py run 새버전 build-cuda\bin\transcribe2-cli.exe <모델.gguf>
python kossa\bench\bench.py show              # 지난 결과와 한 표로
```

**그대로 적힌 자막 CER이 나빠지지 않고 속도가 비슷하거나 나을 때만** main에 합치고 새 Release를 만든다.
점수는 `kossa/bench/results/<tag>/meta.json` 에 남겨 커밋한다 — 다음 비교의 기준이다. 받아쓴 글(.txt)은 강연 내용 그대로라 공개 저장소에 올리지 않는다.
원작자 변경은 대부분 맥(Metal) 속도 작업이라(2026-12 기준) 윈도우에는 영향이 없는 경우가 많다.

## 배포

GitHub Releases 에 두 가지를 올린다. 앱은 받은 뒤 SHA-256으로 확인한다.

- `transcribe2kr-win-cuda12.zip` — 실행 파일 + cudart + 라이선스
- 모델 `cohere-transcribe-2.0-q8_0.gguf` (2.3GB) — Releases 는 파일당 2GB 까지라 두 조각(`.part1`, `.part2`)으로
  나눠 올리고 앱이 합친다. 원본: [Jayl930/cohere-transcribe-2.0-transcribe2kr-GGUF](https://huggingface.co/Jayl930/cohere-transcribe-2.0-transcribe2kr-GGUF)
  (SHA-256 `90a99ffab79ed550bfed674e493520d105e516be1cbc1fa34d27737587652dec`).
  HuggingFace 에서 바로 받지 않는 이유: 무인증 요청이 40KB/초까지 느려지는 것을 실측했다(앱 README 11번).

## 라이선스

엔진·모델 모두 Apache-2.0. `LICENSE`, `NOTICE`, `THIRD_PARTY_NOTICES.md` 를 배포 파일에 함께 넣는다.

## 단어장 힌트 (2026-12-17)

`bench.py run t2kr-4595d13-hot8 ... --hotword 곽윤기 --hotword 오굴굴 ...` — 강연에서 틀린 이름 5개와 강연과 무관한
조합 용어 10개를 넣었다. 전체 7.57% → 7.52%, 78분 15.8초 → 17.1초.
"곽윤기"(과균기 4번 → 0)와 "콘텐츠"(컨텐츠 7 → 5, `--hotword-bias 14` 면 1)는 고쳤고 무관한 용어가 끼어든 곳은 0.
자모가 많이 다른 이름(송길영 → 송길락, 오굴굴 → 어글글)은 못 고친다 — 엔진이 비슷한 낱말만 바꾸기 때문.

## 빌드 도구

cmake·ninja 는 VS 2022 Build Tools 에 들어 있는 것을 쓴다(`Common7\IDE\CommonExtensions\Microsoft\CMake`).
따로 설치할 것은 CUDA Toolkit 12.x 와 VS Build Tools(C++) 뿐이다.

