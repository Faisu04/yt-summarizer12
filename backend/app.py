import os
import tempfile
import shutil
from flask import Flask, request, jsonify
from flask_cors import CORS
from yt_dlp import YoutubeDL
import whisper
import torch
from transformers import pipeline
from moviepy.editor import AudioFileClip

app = Flask(__name__)
CORS(app)

# -----------------------------
# ⚙️ MODEL CONFIG (Fast + Efficient)
# -----------------------------
WHISPER_MODEL = os.environ.get("WHISPER_MODEL", "tiny")  # smaller, faster
SUMMARIZER_MODEL = os.environ.get("SUMMARIZER_MODEL", "sshleifer/distilbart-cnn-12-6")

print(f"Loading Whisper model: {WHISPER_MODEL}")
device = "cuda" if torch.cuda.is_available() else "cpu"
whisper_model = whisper.load_model(WHISPER_MODEL, device=device)

print(f"Loading Summarizer: {SUMMARIZER_MODEL}")
summarizer = pipeline(
    "summarization",
    model=SUMMARIZER_MODEL,
    device=0 if torch.cuda.is_available() else -1
)

# -----------------------------
# ✅ HEALTH CHECK
# -----------------------------
@app.route('/api/health')
def health():
    return jsonify({"status": "ok", "device": device})

# -----------------------------
# 🧠 SUMMARIZATION ENDPOINT
# -----------------------------
@app.route('/api/summarize', methods=['POST'])
def summarize():
    try:
        data = request.get_json(force=True)
        youtube_url = data.get('youtube_url')
        if not youtube_url:
            return jsonify({"error": "YouTube URL is required"}), 400

        max_summary_length = data.get('max_length', 150)
        min_summary_length = data.get('min_length', 40)

        workdir = tempfile.mkdtemp(prefix='ytfast_')
        print(f"Working directory: {workdir}")

        # -----------------------------
        # 🎥 STEP 1: Download YouTube Audio (using yt-dlp)
        # -----------------------------
        print(f"Downloading audio: {youtube_url}")
        ydl_opts = {
            'format': 'bestaudio/best',
            'outtmpl': os.path.join(workdir, '%(id)s.%(ext)s'),
            'noplaylist': True,
            'quiet': True,
            'no_warnings': True,
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '192',
            }],
        }

        # Optionally accept cookies (either a server-side cookiefile path or raw cookies string)
        cookiefile_provided = data.get('cookiefile') if data else None
        raw_cookies = data.get('cookies') if data else None

        # First attempt (default)
        try:
            with YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(youtube_url, download=True)
        except Exception as e:
            # If we hit a 403, retry with a desktop user-agent and geo-bypass
            err_str = str(e)
            print('Initial download attempt failed:', err_str)
            if 'HTTP Error 403' in err_str or '403' in err_str:
                print('403 detected — retrying with desktop user-agent and geo-bypass')
                retry_opts = ydl_opts.copy()
                retry_opts.update({
                    'quiet': True,
                    'no_warnings': True,
                    'geo_bypass': True,
                    'nocheckcertificate': True,
                    'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36',
                })
                # If the caller provided cookies or a cookiefile, pass it to yt-dlp
                if raw_cookies:
                    cookie_path = os.path.join(workdir, 'cookies.txt')
                    with open(cookie_path, 'w', encoding='utf-8') as cf:
                        cf.write(raw_cookies)
                    retry_opts['cookiefile'] = cookie_path
                elif cookiefile_provided:
                    retry_opts['cookiefile'] = cookiefile_provided
                try:
                    with YoutubeDL(retry_opts) as ydl:
                        info = ydl.extract_info(youtube_url, download=True)
                except Exception as e2:
                    print('Retry download failed:', e2)
                    return jsonify({
                        "error": (
                            f"Failed to download audio (403). Common causes: private/age-restricted/geo-restricted video. "
                            "If the video is age-restricted or private, export your YouTube cookies and provide the path via the 'cookiefile' option, or use a public video. "
                            f"Underlying error: {e2}"
                        )
                    }), 400
            else:
                print('Download error:', err_str)
                return jsonify({"error": f"Failed to download audio: {e}"}), 400

        video_id = info.get('id')
        title = info.get('title')
        filename = f"{video_id}.mp3"
        out_path = os.path.join(workdir, filename)
        if not os.path.exists(out_path):
            print('Downloaded file not found at expected path:', out_path)
            return jsonify({"error": "Downloaded file not found"}), 500

        # -----------------------------
        # 🎧 STEP 2: Split audio into chunks (for speed)
        # -----------------------------
        audio_clip = AudioFileClip(out_path)
        duration = audio_clip.duration
        print(f"Audio duration: {duration/60:.2f} minutes")

        chunk_size = 300  # 5 minutes per chunk
        temp_chunks = []
        for start in range(0, int(duration), chunk_size):
            end = min(start + chunk_size, duration)
            chunk_path = os.path.join(workdir, f"chunk_{start}.mp3")
            audio_clip.subclip(start, end).write_audiofile(chunk_path, logger=None)
            temp_chunks.append(chunk_path)

        # -----------------------------
        # 📝 STEP 3: Transcribe each chunk (parallel-friendly)
        # -----------------------------
        print(f"Transcribing {len(temp_chunks)} chunks with Whisper ({WHISPER_MODEL})")
        all_text = ""
        for idx, chunk_file in enumerate(temp_chunks, 1):
            print(f"→ Transcribing chunk {idx}/{len(temp_chunks)}")
            result = whisper_model.transcribe(chunk_file)
            all_text += result.get('text', '') + " "

        text = all_text.strip()
        if not text:
            return jsonify({"error": "Transcription returned empty text"}), 500

        # -----------------------------
        # 🧩 STEP 4: Summarize in smaller batches
        # -----------------------------
        print("Summarizing transcript...")
        MAX_CHUNK_LEN = 4000
        sentences = text.split('. ')
        chunks, current = [], ""
        for s in sentences:
            if len(current) + len(s) > MAX_CHUNK_LEN:
                chunks.append(current)
                current = s + ". "
            else:
                current += s + ". "
        if current:
            chunks.append(current)

        summaries = []
        for i, c in enumerate(chunks, 1):
            print(f"→ Summarizing chunk {i}/{len(chunks)}")
            summary = summarizer(
                c,
                max_length=max_summary_length,
                min_length=min_summary_length,
                do_sample=False
            )[0]['summary_text']
            summaries.append(summary.strip())

        final_summary = " ".join(summaries)
        print("✅ Summary complete.")

        # -----------------------------
        # 🧹 CLEANUP
        # -----------------------------
        audio_clip.close()
        shutil.rmtree(workdir, ignore_errors=True)

        return jsonify({
            "title": title,
            "video_id": video_id,
            "summary": final_summary,
            "transcript": text[:10000]
        })

    except Exception as e:
        print("❌ Error:", e)
        return jsonify({"error": str(e)}), 500


# -----------------------------
# 🏁 RUN APP
# -----------------------------
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8000, debug=False)
