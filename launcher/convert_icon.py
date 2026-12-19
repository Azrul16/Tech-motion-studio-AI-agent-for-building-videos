#!/usr/bin/env python3
"""
Convert SVG icon to ICO format for Windows executable
Requires: pip install cairosvg pillow
"""

import sys
from pathlib import Path

def convert_svg_to_ico():
    """Convert SVG to ICO with multiple sizes"""
    try:
        import cairosvg
        from PIL import Image
        import io
    except ImportError:
        print("Installing required packages...")
        import subprocess
        subprocess.run([sys.executable, "-m", "pip", "install", "cairosvg", "pillow"], check=True)
        import cairosvg
        from PIL import Image
        import io

    script_dir = Path(__file__).parent
    svg_path = script_dir / "icon.svg"
    ico_path = script_dir / "icon.ico"

    if not svg_path.exists():
        print(f"SVG not found: {svg_path}")
        return False

    # Sizes for Windows ICO
    sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]

    images = []
    for size in sizes:
        png_data = cairosvg.svg2png(
            url=str(svg_path),
            output_width=size[0],
            output_height=size[1]
        )
        img = Image.open(io.BytesIO(png_data))
        images.append(img)

    # Save as ICO
    images[0].save(
        ico_path,
        format='ICO',
        sizes=[(img.width, img.height) for img in images],
        append_images=images[1:]
    )

    print(f"Created {ico_path} with sizes: {sizes}")
    return True

if __name__ == "__main__":
    convert_svg_to_ico()