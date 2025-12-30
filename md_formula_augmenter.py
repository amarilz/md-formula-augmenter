import argparse
import logging
import re
from pathlib import Path
from typing import Dict, Optional, Tuple

from pix2text import Pix2Text

# Set logging
logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s",
    force=True,  # Python 3.8+: sovrascrive eventuale config pre-esistente
)
logger = logging.getLogger(__name__)

# Matches Markdown images: ![alt](path) and captures the "path" part.
# It also tolerates optional whitespace and optional angle brackets around the URL/path.
# Example matches:
#   ![](img.jpg)
#   ![a](img.jpg "title")
#   ![a](<path with spaces/img.jpg> "title")
IMG_MD_RE = re.compile(r'!\[[^\]]*\]\(\s*<?([^)>]+?)>?\s*\)')

DEFAULT_MISSING_PLACEHOLDER = "<!-- no formula found for this image -->"


def _normalize_markdown_image_target(raw_target: str) -> str:
    """
    Extract the actual image path from the Markdown target inside (...),
    dealing with cases like:
      - img.jpg "title"
      - <path with spaces/img.jpg> "title"
    """
    target = raw_target.strip().strip("<>").strip()

    # If there is a title after the path, it usually comes after a space.
    # We take the first token if it looks like a file path (has a suffix).
    if " " in target:
        first_part, _rest = target.split(" ", 1)
        if Path(first_part).suffix:
            target = first_part

    return target


def build_formula_map(
        images_folder: str,
        *,
        recursive: bool = False,
        valid_extensions: Tuple[str, ...] = (".jpg", ".jpeg", ".png", ".bmp"),
) -> Dict[str, Optional[str]]:
    """
    Recognize formulas from images using Pix2Text and return a map:
      key -> value
    where:
      - key is the image filename (e.g., "img1.png")
      - value is the LaTeX formula wrapped in $...$ or None if recognition failed.

    Notes:
    - If you have duplicate filenames in different subfolders, consider extending the key
      to include relative paths (see `build_formula_map_with_relpaths` below).
    """
    results: Dict[str, Optional[str]] = {}
    directory = Path(images_folder)

    if not directory.is_dir():
        logger.error("Error: The folder '%s' does not exist.", images_folder)
        return results

    logger.info("Starting analysis in folder: %s", images_folder)

    p2t = Pix2Text.from_config()

    iterator = directory.rglob("*") if recursive else directory.iterdir()
    for file_path in iterator:
        if not file_path.is_file():
            continue

        if file_path.suffix.lower() in valid_extensions:
            try:
                recognized = p2t.recognize_formula(str(file_path))
                results[file_path.name] = f"${recognized}$"
            except Exception as exc:
                logger.exception("Error processing %s: %s", file_path.name, exc)
                results[file_path.name] = None

    return results


def build_formula_map_with_relpaths(
        images_folder: str,
        *,
        recursive: bool = True,
        valid_extensions: Tuple[str, ...] = (".jpg", ".jpeg", ".png", ".bmp"),
) -> Dict[str, Optional[str]]:
    """
    Like `build_formula_map`, but uses keys that include the relative path
    from `images_folder`. Example key: "subdir/img1.png".

    This is useful if you:
    - reference images in Markdown with relative paths
    - have duplicate filenames across subfolders
    """
    results: Dict[str, Optional[str]] = {}
    base = Path(images_folder)

    if not base.is_dir():
        logger.error("Error: The folder '%s' does not exist.", images_folder)
        return results

    logger.info("Starting (recursive) analysis in folder: %s", images_folder)

    p2t = Pix2Text.from_config()

    iterator = base.rglob("*") if recursive else base.iterdir()
    for file_path in iterator:
        if not file_path.is_file():
            continue

        if file_path.suffix.lower() in valid_extensions:
            try:
                recognized = p2t.recognize_formula(str(file_path))
                rel_key = file_path.relative_to(base).as_posix()
                results[rel_key] = f"${recognized}$"
                logger.info("Processed: %s", rel_key)
            except Exception as exc:
                rel_key = file_path.relative_to(base).as_posix()
                logger.exception("Error processing %s: %s", rel_key, exc)
                results[rel_key] = None

    return results


def augment_markdown_with_formulas_inplace(
        md_path: str,
        formulas_map: Dict[str, Optional[str]],
        *,
        add_when_missing: bool = False,
        missing_placeholder: str = DEFAULT_MISSING_PLACEHOLDER,
) -> None:
    """
    Updates a Markdown file in-place by appending the recognized formula
    after each image reference.

    For every Markdown image like:
      ![](img1.png)
    it becomes:
      ![](img1.png) $...$

    Mapping lookup strategy:
    1) Try the filename (img1.png)
    2) Try the normalized relative path as written in Markdown (e.g., sub/img1.png)
    """
    md_file = Path(md_path)
    if not md_file.is_file():
        raise FileNotFoundError(f"Markdown file not found: {md_path}")

    original_lines = md_file.read_text(encoding="utf-8").splitlines()
    new_lines = []

    def replace_image(match: re.Match) -> str:
        full_img_md = match.group(0)  # e.g. ![a](img1.jpg "title")
        raw_target = match.group(1)  # e.g. img1.jpg "title"  OR  path/img1.jpg

        normalized_target = _normalize_markdown_image_target(raw_target)
        img_name = Path(normalized_target).name

        # Try filename-based lookup first (original behavior),
        # then try path-based lookup (useful with nested folders).
        formula = formulas_map.get(img_name)
        if formula is None:
            formula = formulas_map.get(Path(normalized_target).as_posix())

        if formula is not None:
            return f"{full_img_md} {formula}"
        if add_when_missing:
            return f"{full_img_md} {missing_placeholder}"
        return full_img_md

    for line in original_lines:
        new_lines.append(IMG_MD_RE.sub(replace_image, line))

    md_file.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    logger.info("Markdown updated: %s", md_path)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Recognize formulas from images and augment a Markdown file in-place."
    )
    parser.add_argument(
        "images_folder",
        type=str,
        help="Path to the folder containing the images.",
    )
    parser.add_argument(
        "markdown_file",
        type=str,
        help="Path to the Markdown file to be updated.",
    )
    parser.add_argument(
        "--recursive",
        action="store_true",
        help="Scan the images folder recursively.",
    )
    parser.add_argument(
        "--use-relative-paths",
        action="store_true",
        help="Use relative image paths as keys (recommended when Markdown uses subfolders).",
    )

    args = parser.parse_args()

    # cartella_immagini = '/Users/amarildoaliaj/Documents/github/zettelkasten/david_v_widder_advanced_calculus/'
    # markdown_file = '/Users/amarildoaliaj/Documents/github/zettelkasten/libri/david_v_widder_advanced_calculus.md'

    if args.use_relative_paths:
        formulas = build_formula_map_with_relpaths(
            args.images_folder,
            recursive=args.recursive,
        )
    else:
        formulas = build_formula_map(
            args.images_folder,
            recursive=args.recursive,
        )

    logger.info("--- RESULTS MAP ---")
    for key, value in formulas.items():
        logger.info("%s -> %s", key, value)

    augment_markdown_with_formulas_inplace(
        md_path=args.markdown_file,
        formulas_map=formulas,
        add_when_missing=False,
    )


if __name__ == "__main__":
    main()
