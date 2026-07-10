"""
YouTube Video Downloader
A small Flask web application that downloads a YouTube video given its URL.

Usage:
    export FLASK_DEBUG=false   # optional, defaults to false
    python app.py
"""

import logging
import os
import shutil
import tempfile
from urllib.parse import urlparse

import yt_dlp
from flask import Flask, render_template_string, request, send_file
from werkzeug.utils import secure_filename

# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #

ALLOWED_HOSTS = {"youtube.com", "www.youtube.com", "youtu.be", "m.youtube.com"}
MAX_FILESIZE_MB = int(os.environ.get("MAX_FILESIZE_MB", 500))
DEBUG = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
HOST = os.environ.get("FLASK_HOST", "127.0.0.1")
PORT = int(os.environ.get("FLASK_PORT", 5000))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

HTML_TEMPLATE = """
<!doctype html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <title>YouTube Video Downloader</title>
</head>
<body>
    <h1>Download YouTube Video by Link</h1>
    <form method="post">
        <label for="url">YouTube URL:</label>
        <input type="text" name="url" id="url" style="width: 400px;" required>
        <input type="submit" value="Download">
    </form>
    {% if error %}
        <p style="color:red;">{{ error }}</p>
    {% endif %}
</body>
</html>
"""


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def is_valid_youtube_url(url: str) -> bool:
    """Return True if the URL points to a recognized YouTube domain."""
    try:
        parsed = urlparse(url)
        return parsed.scheme in ("http", "https") and parsed.netloc.lower() in ALLOWED_HOSTS
    except ValueError:
        return False


def download_video(url: str, dest_dir: str) -> str:
    """
    Download a single video from `url` into `dest_dir`.

    Returns the path to the downloaded file.
    Raises yt_dlp.utils.DownloadError on failure.
    """
    ydl_opts = {
        "outtmpl": os.path.join(dest_dir, "%(title).100s.%(ext)s"),
        "format": "best",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "max_filesize": MAX_FILESIZE_MB * 1024 * 1024,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        return ydl.prepare_filename(info)


# --------------------------------------------------------------------------- #
# Routes
# --------------------------------------------------------------------------- #

@app.route("/", methods=["GET", "POST"])
def index():
    if request.method != "POST":
        return render_template_string(HTML_TEMPLATE)

    url = request.form.get("url", "").strip()

    if not url:
        return render_template_string(HTML_TEMPLATE, error="Please enter a URL.")

    if not is_valid_youtube_url(url):
        return render_template_string(HTML_TEMPLATE, error="Please enter a valid YouTube URL.")

    temp_dir = tempfile.mkdtemp(prefix="ytdl_")
    try:
        filename = download_video(url, temp_dir)
        safe_name = secure_filename(os.path.basename(filename))
        logger.info("Downloaded '%s' successfully.", safe_name)
        return send_file(filename, as_attachment=True, download_name=safe_name)
    except yt_dlp.utils.DownloadError as exc:
        logger.warning("Download failed for %s: %s", url, exc)
        return render_template_string(HTML_TEMPLATE, error="Could not download that video. Please check the URL and try again.")
    except Exception:
        logger.exception("Unexpected error while processing %s", url)
        return render_template_string(HTML_TEMPLATE, error="An unexpected error occurred. Please try again.")
    finally:
        # Clean up the temp directory once the response has been prepared.
        shutil.rmtree(temp_dir, ignore_errors=True)


@app.errorhandler(404)
def not_found(_):
    return render_template_string(HTML_TEMPLATE, error="Page not found."), 404


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #

if __name__ == "__main__":
    app.run(host=HOST, port=PORT, debug=DEBUG)
