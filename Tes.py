import streamlit as st
import subprocess
import sys
import os
import tempfile

# --- Fungsi auto-install ---
def ensure_and_upgrade(pkg, version=None):
    try:
        __import__(pkg)
    except:
        pass
    if version:
        subprocess.check_call([sys.executable, "-m", "pip", "install", f"{pkg}=={version}"])
    else:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", pkg])

ensure_and_upgrade("streamlit")
ensure_and_upgrade("groq")
for p in ["faster_whisper", "reportlab", "docx", "moviepy"]:
    ensure_and_upgrade(p)

from groq import Groq
from faster_whisper import WhisperModel


# ================================
# API KEY VIA ENV VARIABLE
# ================================
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

if not GROQ_API_KEY:
    st.error("❌ Environment variable 'GROQ_API_KEY' tidak ditemukan!\n\n"
             "Set melalui CMD:\n"
             "setx GROQ_API_KEY \"your_api_key\"\n\n"
             "Lalu restart terminal.")
    st.stop()

client = Groq(api_key=GROQ_API_KEY)

# ================================
# STREAMLIT UI
# ================================
st.set_page_config(page_title="Aplikasi Ringkas & Soal", layout="centered")
st.title("🎧 Aplikasi Ringkas Audio/Video + Latihan Soal")

model = WhisperModel("small", device="cpu")  # gunakan "cuda" jika ada GPU


uploaded_file = st.file_uploader("Upload file MP3 / MP4", type=["mp3", "mp4"])

if uploaded_file:

    # save file
    with tempfile.NamedTemporaryFile(delete=False, suffix=uploaded_file.name) as tmp:
        tmp.write(uploaded_file.read())
        temp_path = tmp.name

    st.info("⏳ Memulai proses transkripsi dan ringkasan...")

    progress = st.progress(15)

    # ================================
    # TRANSKRIPSI
    # ================================
    segments, info = model.transcribe(temp_path)
    text = " ".join([seg.text for seg in segments])

    progress.progress(60)
    st.success("✔ Transkripsi selesai!")

    st.write("### 📄 Hasil Transkripsi")
    st.text_area("Transkrip", text, height=200)

    # ================================
    # RINGKASAN OTOMATIS
    # ================================
    st.info("⏳ Membuat ringkasan...")

    if len(text) < 50:
        summary = text
    else:
        resp = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": "Ringkas teks berikut dengan jelas dan padat."},
                {"role": "user", "content": text}
            ]
        )
        summary = resp.choices[0].message.content

    progress.progress(100)
    st.success("✔ Ringkasan selesai!")

    st.write("### 📝 Ringkasan")
    st.text_area("Ringkasan", summary, height=200)

    # ================================
    # HITUNG DURASI → JUMLAH SOAL
    # ================================
    duration_min = info.duration / 60

    if duration_min <= 5:
        jumlah_soal = 5
    elif duration_min <= 10:
        jumlah_soal = 15
    elif duration_min <= 20:
        jumlah_soal = 20
    elif duration_min <= 40:
        jumlah_soal = 25
    else:
        jumlah_soal = 30

    st.write(f"Durasi: **{duration_min:.2f} menit** → Soal yang akan dibuat: **{jumlah_soal}**")

    # ================================
    # PILIH KESULITAN + GENERATE SOAL
    # ================================
    difficulty = st.selectbox("Pilih tingkat kesulitan soal", ["Easy", "Medium", "Hard"])

    if st.button("📝 Generate Latihan Soal"):

        st.info("⏳ Membuat soal latihan...")

        prompt = (
            f"Berdasarkan ringkasan berikut: '{summary}', buatlah {jumlah_soal} latihan soal "
            f"pilihan ganda tingkat {difficulty}. "
            f"Setiap soal memiliki 4 opsi (A, B, C, D) dan sertakan kunci jawabannya."
        )

        resp2 = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": "Buat soal pilihan ganda yang rapi dan terstruktur."},
                {"role": "user", "content": prompt}
            ]
        )
        soal = resp2.choices[0].message.content

        st.success("✔ Soal latihan selesai dibuat!")

        st.write("### 📘 Latihan Soal")
        st.text_area("Soal", soal, height=400)

        # ================================
        # DOWNLOAD PDF & WORD
        # ================================
        from reportlab.platypus import SimpleDocTemplate, Paragraph
        from reportlab.lib.styles import getSampleStyleSheet
        from docx import Document

        tmpdir = tempfile.gettempdir()

        # PDF
        pdf_path = os.path.join(tmpdir, "soal.pdf")
        styles = getSampleStyleSheet()
        pdf = SimpleDocTemplate(pdf_path)
        pdf_story = [Paragraph(line, styles['Normal']) for line in soal.split("\n")]
        pdf.build(pdf_story)

        # DOCX
        docx_path = os.path.join(tmpdir, "soal.docx")
        doc = Document()
        for line in soal.split("\n"):
            doc.add_paragraph(line)
        doc.save(docx_path)

        st.write("### 📥 Download")
        with open(pdf_path, "rb") as f:
            st.download_button("Download PDF", f, file_name="soal.pdf")

        with open(docx_path, "rb") as f:
            st.download_button("Download Word", f, file_name="soal.docx")
