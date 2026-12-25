# -*- coding: utf-8 -*-
"""微信语音条 .silk → 文字（全程本地，不上传云端）

用法:
    python asr_silk_voice.py <xx.silk>
    python asr_silk_voice.py <xx.silk> --prompt "术语表" --out D:/out/voice.txt

依赖:
    pip install silk-python        # import pysilk；pilk 要 MSVC 编译，装不上就用这个
    ffmpeg 在 PATH 里
    faster-whisper + 本地 large-v3（D:/Hermes/models/faster-whisper-large-v3）
"""
import argparse
import io
import os
import subprocess
import sys
import tempfile


def silk_to_wav(silk_path: str, wav_path: str, sample_rate: int = 24000) -> None:
    import pysilk

    data = open(silk_path, "rb").read()
    if data[:1] == b"\x02":          # 微信会在 #!SILK_V3 头前多一个 0x02
        data = data[1:]
    out = io.BytesIO()
    pysilk.decode(io.BytesIO(data), out, sample_rate)
    pcm = out.getvalue()

    pcm_path = wav_path + ".pcm"
    with open(pcm_path, "wb") as f:
        f.write(pcm)
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", str(sample_rate),
         "-ac", "1", "-i", pcm_path, wav_path],
        check=True,
    )
    os.remove(pcm_path)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("silk")
    ap.add_argument("-p", "--prompt",
                    default="以下是凡哥的语音消息，涉及：待办、待做、待设计、考核表、浪浪椰、陈宁总、姚总")
    ap.add_argument("--model", default=r"D:/Hermes/models/faster-whisper-large-v3")
    ap.add_argument("--out", default=None, help="把转写文字另存为 txt")
    a = ap.parse_args()

    with tempfile.TemporaryDirectory() as td:
        wav = os.path.join(td, "voice.wav")
        silk_to_wav(a.silk, wav)

        from faster_whisper import WhisperModel
        model = WhisperModel(a.model, device="cuda", compute_type="float16")
        segs, info = model.transcribe(
            wav, language="zh", beam_size=5, vad_filter=True,
            initial_prompt=a.prompt, condition_on_previous_text=False,
        )
        text = "".join(s.text.strip() for s in segs)
        print(f"[时长 {info.duration:.1f}s] {text}")
        if a.out:
            open(a.out, "w", encoding="utf-8").write(text + "\n")
            print(f"-> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
