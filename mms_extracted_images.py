# mms_image_extractor.py

import argparse
import base64
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


APP_NAME = "MMS Image Extractor"


CONTENT_TYPE_EXTENSIONS = {
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/png": "png",
    "image/gif": "gif",
    "image/webp": "webp",
    "image/bmp": "bmp",
}


def sanitize_filename(value: str) -> str:
    """
    Make phone numbers / addresses safe for filenames.
    """
    value = value.strip() or "unknown"
    value = value.replace("+", "")
    value = re.sub(r'[<>:"/\\|?*\x00-\x1F]', "_", value)
    value = re.sub(r"\s+", "_", value)
    return value[:80] or "unknown"


def get_extension(content_type: str) -> str:
    """
    Convert MIME type to file extension.
    Defaults to jpg for unknown image types.
    """
    content_type = content_type.lower().split(";")[0].strip()
    return CONTENT_TYPE_EXTENSIONS.get(content_type, "jpg")


def extract_images_from_xml(xml_path: Path) -> int:
    if not xml_path.exists():
        raise FileNotFoundError(f"File not found: {xml_path}")

    if xml_path.suffix.lower() != ".xml":
        raise ValueError(f"Not an XML file: {xml_path}")

    output_dir = xml_path.parent / f"{xml_path.stem}_extracted_mms_images"
    output_dir.mkdir(exist_ok=True)

    image_count = 0
    failed_count = 0
    current_address = "unknown"

    print(f"\nProcessing:")
    print(f"  {xml_path}")
    print(f"\nSaving images to:")
    print(f"  {output_dir}\n")

    try:
        context = ET.iterparse(xml_path, events=("start", "end"))
        context = iter(context)
        _, root = next(context)

        for event, elem in context:
            if event == "start" and elem.tag == "mms":
                current_address = sanitize_filename(elem.get("address", "unknown"))

            elif event == "end" and elem.tag == "part":
                content_type = elem.get("ct", "")
                data = elem.get("data")

                if data and "image" in content_type.lower():
                    ext = get_extension(content_type)

                    try:
                        image_bytes = base64.b64decode(data, validate=False)

                        image_count += 1
                        filename = f"{current_address}_{image_count:06d}.{ext}"
                        filepath = output_dir / filename

                        with open(filepath, "wb") as f:
                            f.write(image_bytes)

                        if image_count % 100 == 0:
                            print(f"Extracted {image_count} images...")

                    except Exception as e:
                        failed_count += 1
                        print(f"Failed to decode image near count {image_count + 1}: {e}")

                elem.clear()

            if event == "end" and elem.tag == "mms":
                root.clear()

    except ET.ParseError as e:
        raise RuntimeError(f"XML parsing failed: {e}") from e

    print("\nDone.")
    print(f"Images saved: {image_count}")
    print(f"Failed images: {failed_count}")
    print(f"Output folder: {output_dir.resolve()}")

    return image_count


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract Base64-encoded MMS images from large Android SMS Backup XML files."
    )

    parser.add_argument(
        "xml_files",
        nargs="*",
        help="One or more XML files. You can also drag-and-drop XML files onto the executable.",
    )

    parser.add_argument(
        "--no-pause",
        action="store_true",
        help="Do not pause before closing on Windows.",
    )

    return parser.parse_args()


def pause_if_needed(no_pause: bool) -> None:
    if os.name == "nt" and not no_pause:
        input("\nPress Enter to close...")


def main() -> int:
    print(f"{APP_NAME}\n")

    args = parse_args()

    xml_files = args.xml_files

    if not xml_files:
        entered_path = input("Drag an XML file onto this window, or paste the XML file path here:\n> ").strip()
        if not entered_path:
            print("No file provided.")
            pause_if_needed(args.no_pause)
            return 1

        xml_files = [entered_path.strip('"')]

    total_images = 0
    had_error = False

    for xml_file in xml_files:
        try:
            total_images += extract_images_from_xml(Path(xml_file))
        except Exception as e:
            had_error = True
            print(f"\nERROR processing {xml_file}:")
            print(f"  {e}")

    print(f"\nTotal images extracted: {total_images}")

    pause_if_needed(args.no_pause)

    return 1 if had_error else 0


if __name__ == "__main__":
    sys.exit(main())