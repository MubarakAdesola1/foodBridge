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

        return cleaned_data
