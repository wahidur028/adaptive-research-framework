#!/usr/bin/env python3
"""Copy the kernel into the plugin so the plugin folder works by itself.

Usage: python3 tools/build_plugin.py
The copy in plugin/lib is generated. Edit src/arf_kernel, then run this again.
"""

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC, DST = ROOT / "src" / "arf_kernel", ROOT / "plugin" / "lib" / "arf_kernel"
TEMPLATES = ROOT / "plugin" / "skills" / "research" / "assets" / "templates"


def main() -> None:
    if DST.exists():
        shutil.rmtree(DST)
    shutil.copytree(SRC, DST, ignore=shutil.ignore_patterns("__pycache__"))
    print(f"copied {len(list(DST.glob('*.py')))} files to {DST.relative_to(ROOT)}")
    # The templates of the kinds that the kernel checks are the kernel's own. The skill folder gets a copy,
    # so that the folder is complete for an agent that reads it directly.
    sys.path.insert(0, str(ROOT / "src"))
    from arf_kernel import guides

    for kind, name in guides.CHECKED.items():
        (TEMPLATES / name).write_text(guides.kernel_template(kind) + "\n", encoding="utf-8")
    print(f"wrote {len(guides.CHECKED)} kernel templates to {TEMPLATES.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
