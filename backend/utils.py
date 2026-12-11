import uuid
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.utils import secure_filename


ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}


def save_food_image(upload, upload_folder):
    original_name = secure_filename(upload.filename or "")
    extension = Path(original_name).suffix.lower().lstrip(".")
    if not extension or extension not in ALLOWED_IMAGE_EXTENSIONS:
        return None, "Choose a JPG, PNG, or WebP image."

    try:
        image = Image.open(upload.stream)
        if image.width > 6000 or image.height > 6000:
            return None, "Images must be no larger than 6000 × 6000 pixels."
        image.verify()
        upload.stream.seek(0)
        image = Image.open(upload.stream)
        image = ImageOps.exif_transpose(image)
        image.load()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError):
        return None, "The uploaded file is not a valid image."

    if image.mode in ("RGBA", "LA") or "transparency" in image.info:
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, "white")
        background.paste(rgba, mask=rgba.getchannel("A"))
        image = background
    else:
        image = image.convert("RGB")

    image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
    filename = f"{uuid.uuid4().hex}.jpg"
    destination = Path(upload_folder) / filename
    image.save(destination, format="JPEG", quality=86, optimize=True)
    return filename, None
