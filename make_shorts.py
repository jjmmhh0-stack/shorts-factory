import os, re, asyncio, subprocess
from PIL import Image
import edge_tts

def clean_str(val):
    return re.sub(r'[\r\n\t\x00-\x1f\x7f]', '', str(val)).strip()

TITLE = clean_str(os.environ.get("SHORTS_TITLE", "10초 퀴즈 #Shorts"))
QUESTION = clean_str(os.environ.get("SHORTS_QUESTION", "세상에서 가장 뜨거운 간식은?"))
ANSWER = clean_str(os.environ.get("SHORTS_ANSWER", "핫도그 (더워서 핫 뜸)"))

VOICE_KO = "ko-KR-SunHiNeural"

async def generate_tts(text, voice, raw_file, final_file, rate="+12%", end_pad=0.15):
    await edge_tts.Communicate(text, voice, rate=rate, volume="+12%").save(raw_file)
    af = f"silenceremove=start_periods=1:start_silence=0.05:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_silence=0.05:start_threshold=-45dB,areverse,apad=pad_dur={end_pad}"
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
    Image.new("RGB", (1080, 1920), color=(13, 17, 23)).save("bg_card.jpg")

    tts_ans = re.sub(r'\(.*?\)', '', ANSWER).strip()
    if not tts_ans:
        tts_ans = ANSWER

    tts_ans = ANSWER.split("(")[0].strip()
    await generate_tts(QUESTION, VOICE_KO, "q_raw.mp3", "q.mp3", rate="+12%", end_pad=0.25)
    await generate_tts("삼, 이, 일.", VOICE_KO, "c_raw.mp3", "c.mp3", rate="+10%", end_pad=0.20)
    await generate_tts(f"정답은, {tts_ans} 입니다.", VOICE_KO, "a_raw.mp3", "a.mp3", rate="+12%", end_pad=0.35)

    d_q, d_c, d_a = get_duration("q.mp3"), get_duration("c.mp3"), get_duration("a.mp3")
    t_ans = d_q + d_c
    total_dur = t_ans + d_a

    with open("concat.txt", "w") as f:
        f.write("file 'q.mp3'\nfile 'c.mp3'\nfile 'a.mp3'\n")
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "concat.txt", "-c", "copy", "raw_audio.mp3"], check=True)
    subprocess.run(["ffmpeg", "-y", "-i", "raw_audio.mp3", "-filter:a", "loudnorm=I=-15:TP=-1.5:LRA=11", "full_audio.mp3"], check=True)

    font_candidates = [
        "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
        "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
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

    write_line("q1.txt", q1)
    write_line("q2.txt", q2)
    write_line("q3.txt", q3)
    write_line("a1.txt", a1)
    write_line("a2.txt", a2)
    write_line("a3.txt", a3)

    vf = (
        f"drawbox=x=80:y=160:w=920:h=130:color=#FFD600:t=fill,"
        f"drawtext=fontfile={font_ko}:text='어른들도 헷갈리는 10초 퀴즈':fontcolor=#111111:fontsize=50:x=(w-text_w)/2:y=198,"
        f"drawbox=x=70:y=340:w=940:h=1120:color=#161B22:t=fill,"
        f"drawbox=x=70:y=340:w=940:h=1120:color=#30363D:t=4,"
        f"drawtext=fontfile={font_ko}:text='Q.':fontcolor=#FFB300:fontsize=90:x=(w-text_w)/2:y=410,"
        f"drawtext=fontfile={font_ko}:textfile=q1.txt:fontcolor=white:fontsize=66:x=(w-text_w)/2:y=550,"
        f"drawtext=fontfile={font_ko}:textfile=q2.txt:fontcolor=white:fontsize=66:x=(w-text_w)/2:y=640,"
        f"drawtext=fontfile={font_ko}:textfile=q3.txt:fontcolor=white:fontsize=66:x=(w-text_w)/2:y=730,"
        f"drawtext=fontfile={font_ko}:textfile=a1.txt:fontcolor=#00E676:fontsize=62:borderw=4:bordercolor=black:x=(w-text_w)/2:y=960:enable='gte(t,{t_ans})',"
        f"drawtext=fontfile={font_ko}:textfile=a2.txt:fontcolor=#00E676:fontsize=62:borderw=4:bordercolor=black:x=(w-text_w)/2:y=1050:enable='gte(t,{t_ans})',"
        f"drawtext=fontfile={font_ko}:textfile=a3.txt:fontcolor=#00E676:fontsize=62:borderw=4:bordercolor=black:x=(w-text_w)/2:y=1140:enable='gte(t,{t_ans})',"
        f"drawbox=x=80:y=1510:w=920:h=110:color=#E53935:t=fill,"
        f"drawtext=fontfile={font_ko}:text='재밌었다면 구독 & 좋아요 부탁드려요!':fontcolor=white:fontsize=42:x=(w-text_w)/2:y=1542"
    )
    subprocess.run(["ffmpeg", "-y", "-loop", "1", "-i", "bg_card.jpg", "-i", "full_audio.mp3", "-vf", vf, "-t", f"{total_dur}", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", "output.mp4"], check=True)
    print("괄호 줄바꿈 고정 완료: output.mp4", flush=True)

if __name__ == "__main__":
    asyncio.run(main())
