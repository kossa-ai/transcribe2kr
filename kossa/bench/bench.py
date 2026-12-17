"""(kossa) 한국어 정확도·속도 비교.

세바시 강연 4개(약 78분)를 사람이 올린 자막을 정답으로 삼아 글자 오류율(CER)을 잰다.
원작자 새 버전을 들일지 정할 때 이 표로 판단한다 — kossa/README.md "원작자 변경 받기".

    python kossa/bench/bench.py run  <tag> <transcribe2-cli.exe> <model.gguf> [추가 옵션...]
    python kossa/bench/bench.py show [tag ...]

필요: yt_dlp, av, numpy (videoedit 앱의 .venv 에 다 있다).
자막에 없는 앞부분 예고 장면은 잘라 낸다 — 안 자르면 모든 엔진이 그만큼 똑같이 틀려
차이가 묻힌다(2026-12-17, 자르기 전 Whisper 10.07% → 자른 뒤 7.67%).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
import unicodedata
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"            # 내려받은 음성·자막 (git 에 안 올린다)
RESULTS = HERE / "results"      # 엔진별 점수(meta.json)는 git 에 올린다. 받아쓴 글(.txt)은
                                # 강연 내용 그대로라 공개 저장소에 올리지 않는다(.gitignore).
VIDEOS = ["zw24Dwh9GZQ", "kRHOIkr0Fj4", "sL0R_xMVZlA", "Eh3bI_76830"]
# 자막이 말을 줄이지 않고 그대로 적은 영상 — 엔진 차이가 가장 잘 보인다.
VERBATIM = ["zw24Dwh9GZQ", "kRHOIkr0Fj4"]


# ── 정답 자막 ────────────────────────────────────────────────
def vtt_cues(path: Path) -> list[tuple[float, float, str]]:
    def sec(t: str) -> float:
        parts = [float(p) for p in t.split(":")]
        while len(parts) < 3:
            parts.insert(0, 0.0)
        return parts[0] * 3600 + parts[1] * 60 + parts[2]

    cues, lines, span = [], [], None
    for ln in path.read_text(encoding="utf-8").splitlines() + [""]:
        ln = ln.strip()
        m = re.match(r"([\d:.]+) --> ([\d:.]+)", ln)
        if m:
            span, lines = (sec(m.group(1)), sec(m.group(2))), []
        elif ln and span:
            lines.append(re.sub(r"<[^>]+>", "", ln))
        elif not ln and span:
            cues.append((span[0], span[1], " ".join(lines)))
            span = None
    return cues


def norm(s: str) -> str:
    s = unicodedata.normalize("NFC", s)
    s = re.sub(r"\[[^\]]*\]|\([^)]*\)", "", s)      # [음악] (웃음) 같은 표시
    return "".join(ch for ch in s if ch.isalnum()).lower()


def edits(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def reference(vid: str) -> str:
    cues, out, last = vtt_cues(DATA / f"{vid}.ko.vtt"), [], None
    for _a, _b, text in cues:
        if text != last:
            out.append(text)
        last = text
    return " ".join(out)


# ── 시험 자료 내려받기 ───────────────────────────────────────
def prepare() -> None:
    DATA.mkdir(exist_ok=True)
    need = [v for v in VIDEOS if not (DATA / f"{v}.cut.wav").exists()]
    if not need:
        return
    import av
    import numpy as np
    import yt_dlp

    opts = {"quiet": True, "no_warnings": True, "format": "bestaudio",
            "outtmpl": str(DATA / "%(id)s.%(ext)s"), "writesubtitles": True,
            "subtitleslangs": ["ko"], "subtitlesformat": "vtt"}
    with yt_dlp.YoutubeDL(opts) as y:
        y.download([f"https://www.youtube.com/watch?v={v}" for v in need])
    for v in need:
        src = next(p for p in DATA.glob(v + ".*") if p.suffix not in (".vtt", ".wav"))
        cues = vtt_cues(DATA / f"{v}.ko.vtt")
        start, end = cues[0][0], cues[-1][1]
        res = av.AudioResampler(format="s16", layout="mono", rate=16000)
        pcm = []
        with av.open(str(src)) as c:
            for fr in c.decode(audio=0):
                pcm += [o.to_ndarray().ravel() for o in res.resample(fr)]
        pcm += [o.to_ndarray().ravel() for o in res.resample(None)]
        a = np.concatenate(pcm).astype(np.int16)[int(start * 16000):int(end * 16000) + 16000]
        with wave.open(str(DATA / f"{v}.cut.wav"), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(16000)
            w.writeframes(a.tobytes())
        print(f"  {v}: {start:.0f}s ~ {end:.0f}s", flush=True)


# ── 실행·채점 ────────────────────────────────────────────────
def run(tag: str, exe: str, model: str, extra: list[str]) -> None:
    prepare()
    out = RESULTS / tag
    out.mkdir(parents=True, exist_ok=True)
    total = 0.0
    for v in VIDEOS:
        t = time.perf_counter()
        r = subprocess.run([exe, "-m", model, "-l", "ko", "--guard", "--max-tps", "8",
                            *extra, "-np", "-of", str(out / v), "-otxt",
                            str(DATA / f"{v}.cut.wav")], capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        total += time.perf_counter() - t
        if r.returncode != 0:
            sys.exit(f"{v}: 실패 (종료 코드 {r.returncode})\n{r.stderr[-2000:]}")
    meta = {"sec": round(total, 1), "exe": Path(exe).name,  # 경로에 PC 사용자 이름이 들어갈 수 있다
            "model": Path(model).name, "extra": extra}
    save_scores(tag, meta)
    show([tag])


def cer(tag: str, vids: list[str]) -> float:
    e = n = 0
    for v in vids:
        ref = norm(reference(v))
        hyp = norm((RESULTS / tag / f"{v}.txt").read_text(encoding="utf-8"))
        e, n = e + edits(ref, hyp), n + len(ref)
    return 100 * e / n


def save_scores(tag: str, meta: dict) -> None:
    meta["cer"] = round(cer(tag, VIDEOS), 2)
    meta["cer_verbatim"] = round(cer(tag, VERBATIM), 2)
    (RESULTS / tag / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")


def show(tags: list[str]) -> None:
    tags = tags or sorted(p.name for p in RESULTS.iterdir() if (p / "meta.json").exists())
    print(f"{'tag':<28}{'전체 CER':>10}{'그대로 자막 CER':>16}{'시간(초)':>10}")
    for tag in tags:
        m = json.loads((RESULTS / tag / "meta.json").read_text(encoding="utf-8"))
        print(f"{tag:<28}{m['cer']:>9.2f}%{m['cer_verbatim']:>15.2f}%{m['sec']:>10}")


if __name__ == "__main__":
    if len(sys.argv) >= 5 and sys.argv[1] == "run":
        run(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5:])
    elif len(sys.argv) >= 3 and sys.argv[1] == "rescore":   # 채점 방식을 바꿨을 때
        for t in sys.argv[2:]:
            save_scores(t, json.loads((RESULTS / t / "meta.json").read_text(encoding="utf-8")))
    elif len(sys.argv) >= 2 and sys.argv[1] == "show":
        show(sys.argv[2:])
    else:
        sys.exit(__doc__)
