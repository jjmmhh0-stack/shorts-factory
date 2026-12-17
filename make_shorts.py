import os, re, random, asyncio, subprocess
import edge_tts

def clean_str(val):
    return re.sub(r'[\r\n\t\x00-\x1f\x7f]', '', str(val)).strip()

TITLE = clean_str(os.environ.get("SHORTS_TITLE", "10초 퀴즈 #Shorts"))
QUESTION = clean_str(os.environ.get("SHORTS_QUESTION", "세상에서 가장 뜨거운 간식은?"))
ANSWER = clean_str(os.environ.get("SHORTS_ANSWER", "핫도그 (더워서 핫 뜸)"))

# 1. 성우 목소리 및 말하기 속도 미세 랜덤화
VOICE_KO = random.choice(["ko-KR-SunHiNeural", "ko-KR-InJoonNeural"])
RATE_Q = f"+{random.randint(8, 13)}%"

# 2. 상단 후킹 문구 및 컬러 테마 랜덤화 (중복 템플릿 필터링 회피)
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
    subprocess.run(["ffmpeg", "-y", "-i", raw_file, "-af", af, "-c:a", "libmp3lame", "-q:a", "2", final_file], check=True)

def get_duration(filename):
    cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", filename]
    return float(subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout)

def split_lines(text, max_chars=14, max_lines=3):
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

    # 3. 시청자가 문제를 읽고 생각할 수 있도록 여백 확보 (총 11~14초 구성)
    await generate_tts(QUESTION, VOICE_KO, "q_raw.mp3", "q.mp3", rate=RATE_Q, end_pad=0.6)
    await generate_tts("삼, 이, 일.", VOICE_KO, "c_raw.mp3", "c.mp3", rate="-5%", end_pad=0.4)
    await generate_tts(f"정답은, {tts_ans} 입니다!", VOICE_KO, "a_raw.mp3", "a.mp3", rate=RATE_Q, end_pad=1.2)

    d_q, d_c, d_a = get_duration("q.mp3"), get_duration("c.mp3"), get_duration("a.mp3")
    t_ans = d_q + d_c
    total_dur = t_ans + d_a

    # 4. 코드로 자체 효과음 생성 (카운트다운 틱 소리 + 정답 딩동 벨소리)
    # 틱(Tick) 효과음 (짧은 고음 비프)
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi", "-i", "sine=frequency=950:duration=0.06",
        "-af", "afade=t=out:st=0.01:d=0.05,volume=0.25", "tick.wav"
    ], check=True)
    # 정답(Ding-Dong) 벨소리
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi", "-i", "sine=frequency=1046.5:duration=0.18",
        "-f", "lavfi", "-i", "sine=frequency=1318.5:duration=0.35",
        "-filter_complex", "[0:a]afade=t=out:st=0.05:d=0.13[a1];[1:a]afade=t=out:st=0.05:d=0.30[a2];[a1][a2]concat=n=2:v=0:a=1,volume=0.3",
        "ding.wav"
    ], check=True)

    with open("concat.txt", "w") as f:
        f.write("file 'q.mp3'\nfile 'c.mp3'\nfile 'a.mp3'\n")
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "concat.txt", "-c", "copy", "voice_only.mp3"], check=True)

    # 카운트다운 구간(d_q 시점부터 0.75초 간격 3번)에 틱 소리, 정답 시점(t_ans)에 딩동 소리 믹싱
    t1 = int(d_q * 1000)
    t2 = int((d_q + 0.75) * 1000)
    t3 = int((d_q + 1.50) * 1000)
    ta = int(t_ans * 1000)

    audio_filter = (
        f"[1:a]adelay={t1}|{t1}[s1];"
        f"[1:a]adelay={t2}|{t2}[s2];"
        f"[1:a]adelay={t3}|{t3}[s3];"
        f"[2:a]adelay={ta}|{ta}[sa];"
        f"[0:a][s1][s2][s3][sa]amix=inputs=5:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[out]"
    )
    subprocess.run([
        "ffmpeg", "-y", "-i", "voice_only.mp3", "-i", "tick.wav", "-i", "ding.wav",
        "-filter_complex", audio_filter, "-map", "[out]", "-c:a", "aac", "-b:a", "192k", "full_audio.m4a"
    ], check=True)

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
        sub_lines = split_lines(f"({clean_str(sub_part)}", 15, 2)
        a2, a3 = sub_lines[0], sub_lines[1]
    else:
        a1, a2, a3 = split_lines(f"정답 : {ANSWER}", 14, 3)

    for name, val in [("q1.txt", q1), ("q2.txt", q2), ("q3.txt", q3), ("a1.txt", a1), ("a2.txt", a2), ("a3.txt", a3)]:
        write_line(name, val)

    # 5. 외부 파일 없이 수학 파동(geq)으로 실시간 움직이는 어두운 배경 자동 생성 (렌더링 속도를 위해 270x480 연산 후 1080x1920 업스케일)
    phase = random.uniform(0, 6.28)
    if theme["bg_mode"] == 0:
        bg_expr = f"r='18+12*sin(X/45+T*2+{phase})':g='24+14*cos(Y/55-T*1.8)':b='42+22*sin((X+Y)/60+T*2.2)'"
    elif theme["bg_mode"] == 1:
        bg_expr = f"r='15+10*cos(Y/50+T*2+{phase})':g='32+18*sin((X-Y)/55+T*1.9)':b='48+24*cos(X/45-T*2.1)'"
    else:
        bg_expr = f"r='34+18*sin((X+Y)/50+T*2+{phase})':g='16+10*cos(X/50-T*1.7)':b='44+22*sin(Y/50+T*2.3)'"

    vf = (
        f"color=c=black:s=270x480:r=30:d={total_dur},"
        f"geq={bg_expr},"
        f"scale=1080:1920:flags=bilinear,"
        # 상단 후킹 배너
        f"drawbox=x=80:y=160:w=920:h=120:color={theme['top']}:t=fill,"
        f"drawtext=fontfile={font_ko}:text='{hook_text}':fontcolor={theme['top_txt']}:fontsize=48:x=(w-text_w)/2:y=196,"
        # 중앙 반투명 퀴즈 카드
        f"drawbox=x=70:y=320:w=940:h=1160:color=black@0.68:t=fill,"
        f"drawbox=x=70:y=320:w=940:h=1160:color=white@0.25:t=4,"
        # 카운트다운 구간 동안 실시간으로 줄어드는 타이머 프로그레스 바
        f"drawbox=x=120:y=870:w=840:h=24:color=white@0.2:t=fill:enable='between(t,{d_q},{t_ans})',"
        f"drawbox=x=120:y=870:w='840*(1-(t-{d_q})/{d_c})':h=24:color={theme['bar']}:t=fill:enable='between(t,{d_q},{t_ans})',"
        # 질문 텍스트
        f"drawtext=fontfile={font_ko}:text='Q.':fontcolor=#FFB300:fontsize=85:x=(w-text_w)/2:y=380,"
        f"drawtext=fontfile={font_ko}:textfile=q1.txt:fontcolor=white:fontsize=64:x=(w-text_w)/2:y=510,"
        f"drawtext=fontfile={font_ko}:textfile=q2.txt:fontcolor=white:fontsize=64:x=(w-text_w)/2:y=600,"
        f"drawtext=fontfile={font_ko}:textfile=q3.txt:fontcolor=white:fontsize=64:x=(w-text_w)/2:y=690,"
        # 정답 텍스트
        f"drawtext=fontfile={font_ko}:textfile=a1.txt:fontcolor={theme['ans']}:fontsize=62:borderw=4:bordercolor=black:x=(w-text_w)/2:y=960:enable='gte(t,{t_ans})',"
        f"drawtext=fontfile={font_ko}:textfile=a2.txt:fontcolor={theme['ans']}:fontsize=62:borderw=4:bordercolor=black:x=(w-text_w)/2:y=1050:enable='gte(t,{t_ans})',"
        f"drawtext=fontfile={font_ko}:textfile=a3.txt:fontcolor={theme['ans']}:fontsize=62:borderw=4:bordercolor=black:x=(w-text_w)/2:y=1140:enable='gte(t,{t_ans})',"
        # 하단 안내 문구
        f"drawtext=fontfile={font_ko}:text='정답을 맞히셨다면 좋아요!':fontcolor=white@0.85:fontsize=40:x=(w-text_w)/2:y=1540"
    )

    crf_val = str(random.randint(20, 23))
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi", "-i", vf, "-i", "full_audio.m4a",
        "-t", f"{total_dur}", "-c:v", "libx264", "-crf", crf_val,
        "-pix_fmt", "yuv420p", "-c:a", "copy", "-map_metadata", "-1", "-shortest", "output.mp4"
    ], check=True)
    print(f"동적 배경 + 효과음 쇼츠 생성 완료 ({total_dur:.1f}초): output.mp4", flush=True)

if __name__ == "__main__":
    asyncio.run(main())
