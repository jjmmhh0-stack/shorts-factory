import os, re, random, asyncio, subprocess
import edge_tts

def clean_str(val):
    return re.sub(r'[\r\n\t\x00-\x1f\x7f]', '', str(val)).strip()

TITLE = clean_str(os.environ.get("SHORTS_TITLE", "10초 퀴즈 #Shorts"))
QUESTION = clean_str(os.environ.get("SHORTS_QUESTION", "글자 '우유'가 옆으로 휙 넘어지면?"))
ANSWER = clean_str(os.environ.get("SHORTS_ANSWER", "아야 (글자 '우유'를 옆으로 90도 돌리면 '아야'가 됩니다)"))

# 1. 성우 목소리 및 속도 랜덤화
VOICE_KO = random.choice(["ko-KR-SunHiNeural", "ko-KR-InJoonNeural"])
RATE_Q = f"+{random.randint(8, 12)}%"

# 2. 상단 후킹 문구 및 컬러 테마 랜덤화
HOOKS = [
    "어른들도 헷갈리는 10초 퀴즈",
    "3초 안에 맞히면 천재!",
    "순발력 테스트! 정답은?",
    "은근히 헷갈리는 상식 퀴즈",
    "뇌 풀가동! 10초 퀴즈"
]
THEMES = [
    {"top": "#FFD600", "top_txt": "#111111", "ans": "#00E676", "bar": "#FF5252", "bg_mode": 0},
    {"top": "#00E5FF", "top_txt": "#111111", "ans": "#FFEA00", "bar": "#00E5FF", "bg_mode": 1},
    {"top": "#FF4081", "top_txt": "#FFFFFF", "ans": "#69F0AE", "bar": "#FFD740", "bg_mode": 2},
]
theme = random.choice(THEMES)
hook_text = random.choice(HOOKS)

async def generate_tts(text, voice, raw_file, final_file, rate="+10%", end_pad=0.3):
    await edge_tts.Communicate(text, voice, rate=rate, volume="+15%").save(raw_file)
    af = (
        f"silenceremove=start_periods=1:start_silence=0.05:start_threshold=-45dB,"
        f"areverse,silenceremove=start_periods=1:start_silence=0.05:start_threshold=-45dB,"
        f"areverse,apad=pad_dur={end_pad}"
    )
    # 모든 오디오의 샘플레이트(44100Hz)와 채널(스테레오)을 통일하여 소리 누락 원천 차단
    subprocess.run([
        "ffmpeg", "-y", "-i", raw_file, "-af", af,
        "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", final_file
    ], check=True)

def get_duration(filename):
    cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", filename]
    return float(subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout)

def split_lines(text, max_chars=15, max_lines=3):
    clean = " ".join(clean_str(text).split())
    if not clean:
        return [""] * max_lines
    words, lines, current = clean.split(" "), [], ""
    for w in words:
        if len(current) + len(w) + 1 <= max_chars:
            current = (current + " " + w).strip()
        else:
            if current:
                lines.append(current)
            current = w
            if len(lines) >= max_lines:
                break
    if current and len(lines) < max_lines:
        lines.append(current)
    while len(lines) < max_lines:
        lines.append("")
    return lines[:max_lines]

def write_line(filename, text):
    with open(filename, "w", encoding="utf-8") as f:
        f.write(clean_str(text))

async def main():
    tts_ans = re.sub(r'\(.*?\)', '', ANSWER).strip() or ANSWER

    # 3. TTS 음성 생성 (WAV 포맷으로 통일해 합칠 때 싱크/소리 오류 방지)
    await generate_tts(QUESTION, VOICE_KO, "q_raw.mp3", "q.wav", rate=RATE_Q, end_pad=0.6)
    await generate_tts("삼, 이, 일.", VOICE_KO, "c_raw.mp3", "c.wav", rate="-5%", end_pad=0.4)
    await generate_tts(f"정답은, {tts_ans} 입니다!", VOICE_KO, "a_raw.mp3", "a.wav", rate=RATE_Q, end_pad=1.2)

    d_q, d_c, d_a = get_duration("q.wav"), get_duration("c.wav"), get_duration("a.wav")
    t_ans = d_q + d_c
    total_dur = t_ans + d_a

        # 4. 효과음 생성 (44100Hz 스테레오 통일 + 볼륨 및 타격감 보강)
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi", "-i", "sine=frequency=950:duration=0.10:sample_rate=44100",
        "-af", "afade=t=out:st=0.02:d=0.08,volume=1.4", "-ac", "2", "tick.wav"
    ], check=True)

    subprocess.run([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", "sine=frequency=1046.5:duration=0.20:sample_rate=44100",
        "-f", "lavfi", "-i", "sine=frequency=1318.5:duration=0.40:sample_rate=44100",
        "-filter_complex", "[0:a]afade=t=out:st=0.05:d=0.15[a1];[1:a]afade=t=out:st=0.05:d=0.35[a2];[a1][a2]concat=n=2:v=0:a=1,volume=1.8[out]",
        "-map", "[out]", "-ac", "2", "ding.wav"
    ], check=True)

    # 음성 이어붙이기
    subprocess.run([
        "ffmpeg", "-y", "-i", "q.wav", "-i", "c.wav", "-i", "a.wav",
        "-filter_complex", "[0:a][1:a][2:a]concat=n=3:v=0:a=1[voice]",
        "-map", "[voice]", "voice_only.wav"
    ], check=True)

    # 효과음 믹싱 (호환성 높은 amix 표준 문법 사용 + 볼륨 밸런스 보정)
    t1 = int(d_q * 1000)
    t2 = int((d_q + (d_c / 3)) * 1000)
    t3 = int((d_q + (d_c * 2 / 3)) * 1000)
    ta = int(t_ans * 1000)

    audio_filter = (
        f"[0:a]volume=1.2[v0];"
        f"[1:a]adelay={t1}|{t1}[s1];"
        f"[1:a]adelay={t2}|{t2}[s2];"
        f"[1:a]adelay={t3}|{t3}[s3];"
        f"[2:a]adelay={ta}|{ta}[sa];"
        f"[v0][s1][s2][s3][sa]amix=inputs=5:duration=first:dropout_transition=0,volume=3.0,alimiter=limit=0.95[out]"
    )
    subprocess.run([
        "ffmpeg", "-y", "-i", "voice_only.wav", "-i", "tick.wav", "-i", "ding.wav",
        "-filter_complex", audio_filter, "-map", "[out]",
        "-ar", "44100", "-ac", "2", "-c:a", "aac", "-b:a", "192k", "full_audio.m4a"
    ], check=True)

    # 5. 텍스트 줄바꿈 처리 (정답 설명이 3줄까지 절대 안 잘리도록 여유 있게 배분)
    font_candidates = [
        "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
        "/usr/share/fonts/truetype/nanum/NanumBarunGothicBold.ttf",
        "/usr/share/fonts/truetype/nanum/NanumSquareB.ttf"
    ]
    font_ko = next((p for p in font_candidates if os.path.exists(p)), "")

    q1, q2, q3 = split_lines(QUESTION, 13, 3)

    if "(" in ANSWER:
        main_part, sub_part = ANSWER.split("(", 1)
        a1 = f"정답 : {clean_str(main_part)}"
        # 괄호 안의 부연 설명을 최대 3줄(총 4줄 구성)까지 넉넉하게 분할
        sub_lines = split_lines(f"({clean_str(sub_part)}", 16, 3)
        a2, a3, a4 = sub_lines[0], sub_lines[1], sub_lines[2]
    else:
        ans_lines = split_lines(f"정답 : {ANSWER}", 14, 4)
        a1, a2, a3, a4 = ans_lines[0], ans_lines[1], ans_lines[2], ans_lines[3]

    for name, val in [("q1.txt", q1), ("q2.txt", q2), ("q3.txt", q3), ("a1.txt", a1), ("a2.txt", a2), ("a3.txt", a3), ("a4.txt", a4)]:
        write_line(name, val)

    # 6. 동적 배경 + 부드럽게 줄어드는 타이머 바(overlay 이동 방식) 렌더링
    phase = random.uniform(0, 6.28)
    if theme["bg_mode"] == 0:
        bg_expr = f"r='18+12*sin(X/45+T*2+{phase})':g='24+14*cos(Y/55-T*1.8)':b='42+22*sin((X+Y)/60+T*2.2)'"
    elif theme["bg_mode"] == 1:
        bg_expr = f"r='15+10*cos(Y/50+T*2+{phase})':g='32+18*sin((X-Y)/55+T*1.9)':b='48+24*cos(X/45-T*2.1)'"
    else:
        bg_expr = f"r='34+18*sin((X+Y)/50+T*2+{phase})':g='16+10*cos(X/50-T*1.7)':b='44+22*sin(Y/50+T*2.3)'"

    # [0:v] 움직이는 배경 생성 및 카드/텍스트 그리기
    # [1:v] 타이머 바(840x24)를 별도 레이어로 만들어 카운트다운 동안 왼쪽으로 스르륵 이동시키며 잘라냄(crop)
    filter_complex = (
        f"color=c=black:s=270x480:r=30:d={total_dur},geq={bg_expr},scale=1080:1920:flags=bilinear,"
        # 상단 후킹 배너
        f"drawbox=x=80:y=160:w=920:h=120:color={theme['top']}:t=fill,"
        f"drawtext=fontfile={font_ko}:text='{hook_text}':fontcolor={theme['top_txt']}:fontsize=48:x=(w-text_w)/2:y=196,"
        # 중앙 반투명 퀴즈 카드
        f"drawbox=x=70:y=320:w=940:h=1180:color=black@0.72:t=fill,"
        f"drawbox=x=70:y=320:w=940:h=1180:color=white@0.25:t=4,"
        # 타이머 바 배경 트랙 (회색 반투명)
        f"drawbox=x=120:y=850:w=840:h=24:color=white@0.2:t=fill:enable='between(t,{d_q},{t_ans})',"
        # 질문 텍스트
        f"drawtext=fontfile={font_ko}:text='Q.':fontcolor=#FFB300:fontsize=85:x=(w-text_w)/2:y=375,"
        f"drawtext=fontfile={font_ko}:textfile=q1.txt:fontcolor=white:fontsize=64:x=(w-text_w)/2:y=500,"
        f"drawtext=fontfile={font_ko}:textfile=q2.txt:fontcolor=white:fontsize=64:x=(w-text_w)/2:y=590,"
        f"drawtext=fontfile={font_ko}:textfile=q3.txt:fontcolor=white:fontsize=64:x=(w-text_w)/2:y=680,"
        # 정답 텍스트 (최대 4줄까지 안 잘리고 깔끔하게 배치)
        f"drawtext=fontfile={font_ko}:textfile=a1.txt:fontcolor={theme['ans']}:fontsize=64:borderw=4:bordercolor=black:x=(w-text_w)/2:y=930:enable='gte(t,{t_ans})',"
        f"drawtext=fontfile={font_ko}:textfile=a2.txt:fontcolor=white:fontsize=54:borderw=3:bordercolor=black:x=(w-text_w)/2:y=1030:enable='gte(t,{t_ans})',"
        f"drawtext=fontfile={font_ko}:textfile=a3.txt:fontcolor=white:fontsize=54:borderw=3:bordercolor=black:x=(w-text_w)/2:y=1110:enable='gte(t,{t_ans})',"
        f"drawtext=fontfile={font_ko}:textfile=a4.txt:fontcolor=white:fontsize=54:borderw=3:bordercolor=black:x=(w-text_w)/2:y=1190:enable='gte(t,{t_ans})',"
        # 하단 안내 문구
        f"drawtext=fontfile={font_ko}:text='정답을 맞히셨다면 좋아요!':fontcolor=white@0.85:fontsize=40:x=(w-text_w)/2:y=1550[base];"
        # 실제 줄어드는 타이머 게이지 생성 (overlay의 x좌표 이동으로 100% 부드럽게 줄어듦)
        f"color=c={theme['bar']}:s=840x24:r=30:d={total_dur}[bar];"
        f"[base][bar]overlay=x='120 - 840*((t-{d_q})/{d_c})':y=850:enable='between(t,{d_q},{t_ans})'[with_bar];"
        # 왼쪽으로 밀려나간 타이머 바 부분을 덮어 가리는 마스킹 처리 (카드 왼쪽 여백 복원)
        f"[with_bar]drawbox=x=0:y=845:w=120:h=34:color=black:t=fill:enable='between(t,{d_q},{t_ans})'[outv]"
    )

    crf_val = str(random.randint(20, 23))
    subprocess.run([
        "ffmpeg", "-y", "-filter_complex", filter_complex, "-i", "full_audio.m4a",
        "-map", "[outv]", "-map", "0:a",
        "-t", f"{total_dur}", "-c:v", "libx264", "-crf", crf_val,
        "-pix_fmt", "yuv420p", "-c:a", "copy", "-map_metadata", "-1", "-shortest", "output.mp4"
    ], check=True)
    print(f"최종 쇼츠 생성 완료 ({total_dur:.1f}초): output.mp4", flush=True)

if __name__ == "__main__":
    asyncio.run(main())

