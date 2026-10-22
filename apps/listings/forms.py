from django import forms
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from .models import FoodListing, ListingImage


class FoodListingForm(forms.ModelForm):
    image = forms.ImageField(
        required=False,
        label=_('Food Photograph'),
        help_text=_('Upload a clear photo of the food. Max 5MB (JPG, PNG, WebP). EXIF location data is automatically stripped.')
    )

    class Meta:
        model = FoodListing
        fields = (
            'title',
            'category',
            'listing_type',
            'original_price',
            'discounted_price',
            'total_quantity',
            'unit',
            'condition_rating',
            'storage_instructions',
            'allergens',
            'bring_your_own_container',
            'collection_address',
            'neighborhood',
            'collection_start',
            'collection_end',
            'description',
        )
        widgets = {
            'collection_start': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}),
            'collection_end': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}),
            'description': forms.Textarea(attrs={'rows': 3, 'class': 'form-control', 'placeholder': 'Describe freshness, packaging, reason for surplus...'}),
            'storage_instructions': forms.Textarea(attrs={'rows': 2, 'class': 'form-control', 'placeholder': 'e.g., Reheat thoroughly before consumption, keep refrigerated'}),
            'collection_address': forms.Textarea(attrs={'rows': 2, 'class': 'form-control', 'placeholder': 'Full address or stall number (only disclosed to confirmed reservees)'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if not isinstance(field.widget, (forms.CheckboxInput, forms.DateTimeInput)):
                field.widget.attrs.update({'class': 'form-control'})
            elif isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.update({'class': 'form-check-input'})

    def clean_image(self):
        image = self.cleaned_data.get('image')
        if image:
            if image.size > 5 * 1024 * 1024:
                raise ValidationError(_('Image file size cannot exceed 5MB.'))
            try:
                from PIL import Image
                Image.MAX_IMAGE_PIXELS = 25_000_000
                with Image.open(image) as img:
                    if img.format not in ('JPEG', 'PNG', 'WEBP'):
                        raise ValidationError(_('Unsupported image format. Only JPG, PNG, and WebP are allowed.'))
                    if img.width > 5000 or img.height > 5000:
                        raise ValidationError(_('Image dimensions exceed maximum safe limit of 5000x5000 pixels.'))
                    img.verify()
                # Image.verify closes or empties the buffer seek position, so reset it
                if hasattr(image, 'seek'):
                    image.seek(0)
            except Image.DecompressionBombError:
                raise ValidationError(_('Image exceeds safe pixel density limits (potential decompression bomb).'))
            except ValidationError:
                raise
            except Exception:
                raise ValidationError(_('Uploaded file is not a valid or readable image.'))
        return image

    def clean(self):
        cleaned_data = super().clean()
        listing_type = cleaned_data.get('listing_type')
        original_price = cleaned_data.get('original_price') or 0
        discounted_price = cleaned_data.get('discounted_price') or 0
        collection_start = cleaned_data.get('collection_start')
        collection_end = cleaned_data.get('collection_end')

        if listing_type == FoodListing.ListingType.DONATION:
            cleaned_data['original_price'] = 0.00
            cleaned_data['discounted_price'] = 0.00
        elif listing_type == FoodListing.ListingType.DISCOUNTED_SALE:
            if discounted_price < 0:
                self.add_error('discounted_price', _('Discounted price cannot be negative.'))
            if original_price <= 0:
                self.add_error('original_price', _('Original retail price must be greater than zero.'))
            if discounted_price > original_price:
                self.add_error('discounted_price', _('Discounted price cannot exceed original retail price.'))

        now = timezone.now()
        if collection_start and collection_end:
            if collection_end <= collection_start:
                self.add_error('collection_end', _('Collection deadline must be after start time.'))
            if collection_end <= now:
                self.add_error('collection_end', _('Collection deadline must be in the future.'))

        if self.instance and self.instance.pk:
            from apps.reservations.models import Reservation
            from django.db.models import Sum
            from decimal import Decimal

            claimed_quantity = Reservation.objects.filter(
                listing=self.instance,
                status__in=[Reservation.Status.PENDING, Reservation.Status.COMPLETED]
            ).aggregate(total=Sum('quantity_reserved'))['total'] or Decimal('0.00')

            new_total_quantity = cleaned_data.get('total_quantity')

            if new_total_quantity is not None and new_total_quantity < claimed_quantity:
                self.add_error(
                    'total_quantity',
                    _(f'Cannot reduce total quantity below {claimed_quantity} {self.instance.get_unit_display()} because units have already been reserved or collected.')
                )

            # Check if active holds exist
            from django.db.models import Max
            active_holds = Reservation.objects.filter(
                listing=self.instance,
                status=Reservation.Status.PENDING
            )
            has_active_holds = active_holds.exists()

            if has_active_holds:
                latest_hold = active_holds.aggregate(latest=Max('expires_at'))['latest']
                if latest_hold and collection_end and collection_end < latest_hold:
                    self.add_error(
                        'collection_end',
                        _(f'Cannot shorten collection deadline earlier than active reservation hold expiration ({latest_hold.strftime("%Y-%m-%d %H:%M:%S")}). Active reservation holds are guaranteed until this time.')
                    )

                new_unit = cleaned_data.get('unit')
                new_type = cleaned_data.get('listing_type')
                if new_unit and new_unit != self.instance.unit:
                    self.add_error(
                        'unit',
                        _('Cannot change measurement unit while active reservations are pending.')
                    )
                if new_type and new_type != self.instance.listing_type:
                    self.add_error(
                        'listing_type',
                        _('Cannot change listing type while active reservations are pending.')
                    )

        return cleaned_data

    def save(self, commit=True):
        listing = super().save(commit=False)
        if self.instance and self.instance.pk:
            from apps.reservations.models import Reservation
            from django.db.models import Sum
            from decimal import Decimal

            claimed_quantity = Reservation.objects.filter(
                listing=listing,
                status__in=[Reservation.Status.PENDING, Reservation.Status.COMPLETED]
            ).aggregate(total=Sum('quantity_reserved'))['total'] or Decimal('0.00')

            listing.available_quantity = listing.total_quantity - claimed_quantity
            now = timezone.now()
            if listing.available_quantity == 0 and listing.status == FoodListing.Status.ACTIVE:
                listing.status = FoodListing.Status.FULLY_RESERVED
            elif listing.available_quantity > 0 and listing.status == FoodListing.Status.FULLY_RESERVED and listing.collection_end > now:
                listing.status = FoodListing.Status.ACTIVE

        if commit:
            listing.save()
            self.save_m2m()
        return listing

