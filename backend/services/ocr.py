"""English OCR on bounded raster buffers. No filenames or shell commands from users."""
import os
import subprocess
import pymupdf


def recognize(page, command):
    scale = min(3, 3200 / max(page.rect.width, page.rect.height, 1))
    pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csGRAY)
    proc = subprocess.run([command, "stdin", "stdout", "-l", "eng", "tsv"],
                          env={k: v for k, v in os.environ.items() if k.upper() in {
                              "PATH", "SYSTEMROOT", "TEMP", "TMP", "TMPDIR", "TESSDATA_PREFIX", "OMP_THREAD_LIMIT"}},
                          input=pix.tobytes("png"), stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, check=True, timeout=12)
    lines, scores = {}, []
    for line in proc.stdout.decode("utf8", "replace").splitlines()[1:]:
        row = line.split("\t", 11)
        if len(row) == 12 and row[0] == "5" and row[11].strip():
            lines.setdefault(tuple(row[2:5]), []).append(row[11])
            scores.append(float(row[10]))
    text = "\n".join(" ".join(words) for words in lines.values())
    return text, not scores or sum(scores) / len(scores) < 70
