import io
from PIL import Image
from django.core.files.uploadedfile import InMemoryUploadedFile
from django.core.exceptions import PermissionDenied
from .models import FoodListing, ListingImage


def compress_image(uploaded_image, max_size=(1000, 1000), quality=80):
    """
    Strips EXIF metadata to protect donor privacy, downsamples, and compresses JPEG/PNG.
    """
    img = Image.open(uploaded_image)

    # Convert to RGB if PNG with transparency or CMYK
    if img.mode in ('RGBA', 'P', 'CMYK'):
        img = img.convert('RGB')

    # Downsample maintaining aspect ratio
    img.thumbnail(max_size, Image.Resampling.LANCZOS)

    output = io.BytesIO()
    # Save as JPEG with 80% quality (no EXIF metadata included)
    img.save(output, format='JPEG', quality=quality, optimize=True)
    output.seek(0)

    filename = f"{uploaded_image.name.rsplit('.', 1)[0]}.jpg"
    return InMemoryUploadedFile(
        output,
        'ImageField',
        filename,
        'image/jpeg',
        output.getbuffer().nbytes,
        None
    )


def save_listing_image(listing, image_file, is_primary=True):
    """Processes and attaches an image to a FoodListing."""
    if not image_file:
        return None
    processed_image = compress_image(image_file)
    return ListingImage.objects.create(
        listing=listing,
        image=processed_image,
        is_primary=is_primary
    )


def withdraw_listing_by_owner(listing, user):
    """Withdraws an active listing, preventing further reservations."""
    if listing.owner != user:
        raise PermissionDenied("You do not have permission to withdraw this listing.")

    listing.status = FoodListing.Status.WITHDRAWN
    listing.save(update_fields=['status', 'updated_at'])
    return listing
