"""Generate a project-owned icon and bundle independent license notices."""
import importlib.metadata as metadata
from pathlib import Path
import shutil
import sys
from PIL import Image, ImageDraw

def main():
    out=Path("build_assets"); out.mkdir(exist_ok=True)
    image=Image.new("RGBA",(256,256),"#0B1220")
    d=ImageDraw.Draw(image)
    d.ellipse((18,18,238,238),outline="#66DBF8",width=9)
    d.ellipse((42,42,214,214),outline="#2F8DCA",width=8)
    d.line([(151,70),(151,152),(119,184),(87,165)],fill="#E7F1FA",width=17,joint="curve")
    image.save(out/"jarvis.ico",sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])
    notices=out/"licenses"; notices.mkdir(exist_ok=True)
    shutil.copy("../LICENSE",notices/"Project-AGPL-3.0.txt")
    for file in (Path(sys.base_prefix)/"LICENSE.txt",Path(sys.base_prefix)/"tcl"/"tcl8.6"/"license.terms",Path(sys.base_prefix)/"tcl"/"tk8.6"/"license.terms"):
        if file.exists(): shutil.copy(file,notices/(file.parent.name+"-"+file.name))
    for package in ("Pillow","pystray","six","PyInstaller","pyinstaller-hooks-contrib"):
        dist=metadata.distribution(package)
        for entry in dist.files or []:
            basename=Path(str(entry)).name
            if "LICENSE" in basename.upper() or "COPYING" in basename.upper():
                source=dist.locate_file(entry)
                if source.is_file(): shutil.copy(source,notices/(package+"-"+basename))
    (notices/"README.txt").write_text("JARVIS source and build scripts: https://github.com/zkairichards-prog/Jarvis (jarvis branch, standalone directory).\nPython, Tcl/Tk, Pillow, pystray, six, PyInstaller and NSIS are independent components. Windows and Ollama are separately supplied.\n",encoding="utf-8")

if __name__=="__main__": main()
