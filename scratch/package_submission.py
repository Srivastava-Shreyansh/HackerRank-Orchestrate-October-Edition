import zipfile, os

zip_path = "code.zip"
if os.path.exists(zip_path):
    os.remove(zip_path)

with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
    # Add README.md
    zipf.write("README.md", "README.md")
    
    # Add files in code/
    for root, dirs, files in os.walk("code"):
        # Skip __pycache__ and hidden dirs
        if "__pycache__" in root or ".venv" in root:
            continue
        for file in files:
            if file.endswith((".pyc", ".pyo")):
                continue
            full_path = os.path.join(root, file)
            rel_path = os.path.relpath(full_path, ".")
            zipf.write(full_path, rel_path)

print(f"Created {zip_path} successfully. Contents:")
with zipfile.ZipFile(zip_path, "r") as zipf:
    for info in zipf.infolist():
        print(f"  {info.filename} ({info.file_size} bytes)")
