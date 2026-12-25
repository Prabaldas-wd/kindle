"""Clean up uploaded photos before saving them."""
import io

from django.core.files.base import ContentFile
from PIL import Image, ImageCms, ImageOps, UnidentifiedImageError

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_SIDE_PX = 1600
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP", "HEIF", "MPO"}

_SRGB = ImageCms.createProfile("sRGB")


class InvalidImage(ValueError):
    pass


def process_photo(uploaded_file) -> ContentFile:
    """
    - rejects files that aren't real images or are too big
    - rotates the photo the right way up (phones store rotation in EXIF)
    - converts colours to sRGB so they look right on every screen
    - shrinks it to at most 1600 px on the longest side
    - re-saves as JPEG WITHOUT EXIF metadata, which can contain the GPS
      location where the photo was taken (important on a dating app)
    """
    if uploaded_file.size > MAX_UPLOAD_BYTES:
        raise InvalidImage("Photo must be 10 MB or smaller.")
    try:
        image = Image.open(uploaded_file)
        image.verify()  # checks the file isn't corrupt or fake
        uploaded_file.seek(0)
        image = Image.open(uploaded_file)
    except (UnidentifiedImageError, OSError, SyntaxError):
        raise InvalidImage("Upload a JPEG, PNG or WEBP photo.")
    if image.format not in ALLOWED_FORMATS:
        raise InvalidImage("Upload a JPEG, PNG or WEBP photo.")

    image = ImageOps.exif_transpose(image)

    icc = image.info.get("icc_profile")
    if image.mode not in ("RGB", "RGBA", "L", "LA", "P"):
        image = image.convert("RGB")
    if icc:
        try:
            source = ImageCms.ImageCmsProfile(io.BytesIO(icc))
            image = ImageCms.profileToProfile(image.convert("RGB"), source, _SRGB, outputMode="RGB")
        except (ImageCms.PyCMSError, OSError):
            pass  # broken colour profile: keep the pixels as they are

    if image.mode in ("RGBA", "LA", "P"):
        image = image.convert("RGBA")
        background = Image.new("RGB", image.size, (255, 255, 255))
        background.paste(image, mask=image.getchannel("A"))
        image = background
    elif image.mode != "RGB":
        image = image.convert("RGB")

    image.thumbnail((MAX_SIDE_PX, MAX_SIDE_PX), Image.Resampling.LANCZOS)

    out = io.BytesIO()
    image.save(out, format="JPEG", quality=85)  # no exif= argument -> metadata dropped
    return ContentFile(out.getvalue(), name="photo.jpg")
