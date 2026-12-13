from flask import Flask, render_template_string, request, send_file, jsonify
import requests
import io
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
import base64
import os

app = Flask(__name__)

HTML = """
<!DOCTYPE html>
<html>
<head>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Flow Proto</title>
    <style>
        body { font-family: system-ui; background: #0f0f0f; color: #eee; margin: 0; padding: 16px; }
        h1 { font-size: 22px; margin-bottom: 8px; }
        .tabs { display: flex; gap: 8px; margin-bottom: 16px; }
        .tab { padding: 10px 16px; background: #222; border-radius: 8px; cursor: pointer; }
        .tab.active { background: #4f46e5; }
        textarea, input { width: 100%; padding: 12px; background: #1a1a1a; border: 1px solid #333; color: #fff; border-radius: 8px; margin-bottom: 12px; box-sizing: border-box; }
        button { background: #4f46e5; color: white; border: none; padding: 12px 20px; border-radius: 8px; font-size: 16px; width: 100%; margin-bottom: 12px; }
        button:disabled { opacity: 0.5; }
        img, video { max-width: 100%; border-radius: 8px; margin-top: 12px; }
        .filters { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
        .filters button { width: auto; padding: 8px 12px; font-size: 14px; }
        #status { color: #aaa; font-size: 14px; margin-bottom: 12px; }
        .hidden { display: none; }
    </style>
</head>
<body>
    <h1>Flow Proto</h1>
    <div class="tabs">
        <div class="tab active" onclick="showTab('image')">Image</div>
        <div class="tab" onclick="showTab('video')">Video</div>
    </div>

    <div id="image-tab">
        <textarea id="prompt" rows="3" placeholder="Describe the image you want..."></textarea>
        <button onclick="generateImage()">Generate Image</button>
        <div id="status"></div>
        <img id="result" class="hidden">
        <div class="filters hidden" id="filters">
            <button onclick="applyFilter('brighten')">Brighten</button>
            <button onclick="applyFilter('contrast')">Contrast</button>
            <button onclick="applyFilter('bw')">B&W</button>
            <button onclick="applyFilter('sepia')">Sepia</button>
            <button onclick="applyFilter('blur')">Blur</button>
            <button onclick="downloadImage()">Download</button>
        </div>
    </div>

    <div id="video-tab" class="hidden">
        <textarea id="video-prompt" rows="3" placeholder="Describe the video you want..."></textarea>
        <button onclick="generateVideo()">Generate Video</button>
        <div id="video-status"></div>
        <video id="video-result" controls class="hidden"></video>
    </div>

<script>
let currentImageBase64 = null;

function showTab(name) {
    document.getElementById('image-tab').classList.toggle('hidden', name !== 'image');
    document.getElementById('video-tab').classList.toggle('hidden', name !== 'video');
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    event.target.classList.add('active');
}

async function generateImage() {
    const prompt = document.getElementById('prompt').value;
    if (!prompt) return alert('Please enter a prompt');
    document.getElementById('status').innerText = 'Generating... (can take 20-40 seconds)';
    document.getElementById('result').classList.add('hidden');
    document.getElementById('filters').classList.add('hidden');

    const res = await fetch('/generate-image', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({prompt})
    });
    const data = await res.json();
    if (data.error) {
        document.getElementById('status').innerText = data.error;
        return;
    }
    currentImageBase64 = data.image;
    document.getElementById('result').src = 'data:image/png;base64,' + data.image;
    document.getElementById('result').classList.remove('hidden');
    document.getElementById('filters').classList.remove('hidden');
    document.getElementById('status').innerText = 'Done';
}

async function applyFilter(type) {
    if (!currentImageBase64) return;
    document.getElementById('status').innerText = 'Applying filter...';
    const res = await fetch('/filter', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({image: currentImageBase64, filter: type})
    });
    const data = await res.json();
    currentImageBase64 = data.image;
    document.getElementById('result').src = 'data:image/png;base64,' + data.image;
    document.getElementById('status').innerText = 'Filter applied';
}

function downloadImage() {
    if (!currentImageBase64) return;
    const a = document.createElement('a');
    a.href = 'data:image/png;base64,' + currentImageBase64;
    a.download = 'flow-image.png';
    a.click();
}

async function generateVideo() {
    const prompt = document.getElementById('video-prompt').value;
    if (!prompt) return alert('Please enter a prompt');
    document.getElementById('video-status').innerText = 'Video generation is limited on free servers. Trying...';
    document.getElementById('video-result').classList.add('hidden');

    const res = await fetch('/generate-video', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({prompt})
    });
    const data = await res.json();
    if (data.error) {
        document.getElementById('video-status').innerText = data.error;
        return;
    }
    document.getElementById('video-result').src = data.video_url;
    document.getElementById('video-result').classList.remove('hidden');
    document.getElementById('video-status').innerText = 'Done (or demo)';
}
</script>
</body>
</html>
"""

@app.route("/")
def home():
    return render_template_string(HTML)

@app.route("/generate-image", methods=["POST"])
def generate_image():
    data = request.json
    prompt = data.get("prompt", "")
    try:
        # Using Hugging Face free Inference API (Stable Diffusion)
        API_URL = "https://api-inference.huggingface.co/models/stabilityai/stable-diffusion-xl-base-1.0"
        headers = {"Authorization": f"Bearer {os.environ.get('HF_TOKEN', '')}"}
        response = requests.post(API_URL, headers=headers, json={"inputs": prompt}, timeout=60)
        
        if response.status_code != 200:
            return jsonify({"error": f"Model error: {response.text[:200]}"})
        
        img = Image.open(io.BytesIO(response.content))
        buffered = io.BytesIO()
        img.save(buffered, format="PNG")
        img_str = base64.b64encode(buffered.getvalue()).decode()
        return jsonify({"image": img_str})
    except Exception as e:
        return jsonify({"error": str(e)})

@app.route("/filter", methods=["POST"])
def apply_filter():
    data = request.json
    img_data = base64.b64decode(data["image"])
    img = Image.open(io.BytesIO(img_data))
    f = data.get("filter")

    if f == "brighten":
        img = ImageEnhance.Brightness(img).enhance(1.4)
    elif f == "contrast":
        img = ImageEnhance.Contrast(img).enhance(1.5)
    elif f == "bw":
        img = ImageOps.grayscale(img).convert("RGB")
    elif f == "sepia":
        img = ImageOps.colorize(ImageOps.grayscale(img), "#704214", "#C0A080")
    elif f == "blur":
        img = img.filter(ImageFilter.GaussianBlur(radius=2))

    buffered = io.BytesIO()
    img.save(buffered, format="PNG")
    img_str = base64.b64encode(buffered.getvalue()).decode()
    return jsonify({"image": img_str})

@app.route("/generate-video", methods=["POST"])
def generate_video():
    # Free video generation is very limited.
    # For now we return a friendly message.
    return jsonify({
        "error": "Free video generation needs a paid GPU. Image generation works. Video can be added later with better hosting."
    })

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
