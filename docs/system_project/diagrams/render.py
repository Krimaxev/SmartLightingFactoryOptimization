"""Сборка C4 и UML. python3 render.py /путь/structurizr.sh /путь/plantuml.jar"""
import subprocess
import sys
import xml.etree.ElementTree as ET
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def render(cli, jar):
    with tempfile.TemporaryDirectory() as work:
        source = ROOT / "c4/workspace.dsl"
        subprocess.run([cli, "validate", "-workspace", source], check=True)
        subprocess.run([cli, "export", "-workspace", source, "-format",
                        "plantuml", "-output", work], check=True)
        diagrams = {}
        for view in ("Context", "Containers", "Components"):
            raw = (Path(work) / f"structurizr-{view}.puml").read_text()
            body = "\n".join(line for line in raw.splitlines() if not line.startswith("title "))
            for old, new in [
                ("@startuml", "@startuml\n!pragma layout smetana\nskinparam monochrome true"),
                ("#dddddd", "#ffffff"), ("#9a9a9a", "#222222"), ("#707070", "#222222"),
                ("arrowFontSize 10", "arrowFontSize 13"), ("size:8", "size:11"),
                ("size:10", "size:12"), ("wrapWidth 200", "wrapWidth 230"),
                ("[Person]", "[Роль]"), ("[Software System]", "[Система]"),
                ("[Container:", "[Контейнер:"), ("[Component:", "[Компонент:"),
            ]:
                body = body.replace(old, new)
            diagrams[ROOT / "c4" / view.lower()] = body
        for path in (ROOT / "uml" / "puml").glob("*.puml"):
            diagrams[ROOT / "uml" / path.stem] = path.read_text()
        for target, body in diagrams.items():
            (Path(work) / (target.name + ".puml")).write_text(body)
        subprocess.run(["java", "-Djava.awt.headless=true", "-jar", jar,
                        "-charset", "UTF-8", "-tsvg", "-failfast2", "-nometadata",
                        *[str(Path(work) / (t.name + ".puml")) for t in diagrams]], check=True)
        for target in diagrams:
            svg = (Path(work) / (target.name + ".svg")).read_bytes()
            ns = "http://www.w3.org/2000/svg"
            ET.register_namespace("", ns)
            root = ET.fromstring(svg)
            root.insert(0, ET.Element(f"{{{ns}}}rect", width=root.get("width").rstrip("px"), height=root.get("height").rstrip("px"), fill="white"))
            # Переносим заголовок рамки с линии входящего вызова на левое поле.
            if target.name in ("containers", "components"):
                group = root.find('.//{*}g[@class="cluster"]')
                box = group.find("{*}rect")
                x = float(box.get("x"))
                y = float(box.get("y")) + 145
                box.set("x", str(x-10))
                box.set("width", str(float(box.get("width"))+10))
                for i, label in enumerate(group.findall("{*}text")):
                    label.set("x", str(-float(label.get("textLength"))/2))
                    label.set("y", str(13*i))
                    label.set("transform", f"translate({x+3} {y}) rotate(-90)")
            ET.ElementTree(root).write(target.with_suffix(".svg"), encoding="utf-8")


if __name__ == "__main__":
    render(*sys.argv[1:])
