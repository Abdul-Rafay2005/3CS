import os
import shutil
import zipfile
from pathlib import Path
from flask import Flask, render_template, request, jsonify, send_file, redirect, url_for, session
from werkzeug.utils import secure_filename

# --- Import your analysis function ---
from bashfile.bashfile import main_function  

# --- Flask setup ---
app = Flask(__name__)

app.secret_key = "super_secret_key_change_me"  

# --- Define directories ---
BASE_DIR = Path(__file__).resolve().parent
UPLOAD_FOLDER = BASE_DIR / "uploads"
OUTPUT_FOLDER = BASE_DIR / "output"
TEMP_EXTRACT = BASE_DIR / "temp"

for folder in [UPLOAD_FOLDER, OUTPUT_FOLDER, TEMP_EXTRACT]:
    folder.mkdir(exist_ok=True)

# --- Secure credentials (set via environment variables) ---
VALID_USERNAME = os.environ.get("AKU_USER")
VALID_PASSWORD = os.environ.get("AKU_PASS")

if not VALID_USERNAME or not VALID_PASSWORD:
    raise ValueError("❌ Environment variables AKU_USER and AKU_PASS must be set before running the app.")


# ----------------------------
# 🔐 LOGIN ROUTES
# ----------------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        if username == VALID_USERNAME and password == VALID_PASSWORD:
            session["user"] = username
            return redirect(url_for("index"))
        else:
            return render_template("login.html", error="Invalid username or password")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("login"))


# ----------------------------
# 📂 MAIN UPLOAD / ANALYSIS PAGE
# ----------------------------
@app.route("/", methods=["GET", "POST"])
def index():
    if "user" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        try:
            uploaded_file = request.files.get("input_folder")
            if not uploaded_file:
                return jsonify({"status": "error", "message": "No file uploaded."})

            filename = secure_filename(uploaded_file.filename)
            file_path = UPLOAD_FOLDER / filename
            uploaded_file.save(file_path)

            # --- Determine input folder for main_function ---
            if zipfile.is_zipfile(file_path):
                extract_folder = TEMP_EXTRACT / Path(filename).stem
                if extract_folder.exists():
                    shutil.rmtree(extract_folder)
                extract_folder.mkdir(parents=True, exist_ok=True)
                shutil.unpack_archive(str(file_path), str(extract_folder))
                input_folder = extract_folder
            else:
                input_folder = UPLOAD_FOLDER  # assume folder upload

            # --- Clean old outputs ---
            for item in OUTPUT_FOLDER.iterdir():
                if item.is_file():
                    item.unlink()
                elif item.is_dir():
                    shutil.rmtree(item)

            # --- Run your analysis safely ---
            try:
                main_function(str(input_folder), str(OUTPUT_FOLDER))
            except Exception as e:
                return jsonify({"status": "error", "message": f"Processing error: {e}"})

            # --- Create result zip ---
            output_zip = OUTPUT_FOLDER / f"{Path(filename).stem}_results.zip"
            if output_zip.exists():
                output_zip.unlink()
            shutil.make_archive(str(output_zip).replace(".zip", ""), 'zip', OUTPUT_FOLDER)

            return jsonify({
                "status": "success",
                "download_filename": output_zip.name
            })

        except Exception as e:
            return jsonify({"status": "error", "message": f"Server error: {e}"})

    return render_template("index.html")


# ----------------------------
# ⬇️ DOWNLOAD ROUTE
# ----------------------------
@app.route("/download/<filename>")
def download_file(filename):
    if "user" not in session:
        return redirect(url_for("login"))

    file_path = OUTPUT_FOLDER / filename
    if not file_path.exists():
        return jsonify({"status": "error", "message": "File not found."})
    return send_file(file_path, as_attachment=True)


# ----------------------------
# 🚀 RUN APP
# ----------------------------
if __name__ == "__main__":
    app.run(debug=True)
