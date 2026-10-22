from django.db import models
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.utils.translation import gettext_lazy as _


class CustomUserManager(BaseUserManager):
    """Custom user manager where email is the unique identifier for auth."""
    
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError(_('The Email field must be set.'))
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('role', CustomUser.Role.ADMIN)

        if extra_fields.get('is_staff') is not True:
            raise ValueError(_('Superuser must have is_staff=True.'))
        if extra_fields.get('is_superuser') is not True:
            raise ValueError(_('Superuser must have is_superuser=True.'))

        return self.create_user(email, password, **extra_fields)


class IlorinNeighborhood(models.TextChoices):
    TANKE = 'TANKE', 'Tanke (University Axis / Tipper Garage)'
    FATE = 'FATE', 'Fate / Basin'
    GRA = 'GRA', 'GRA (Government Reserved Area)'
    TAIWO = 'TAIWO', 'Taiwo / Taiwo Isale'
    MANDATE = 'MANDATE', 'Mandate / Adewole'
    IPATA = 'IPATA', 'Ipata / Gambari / Oja Oba'
    POST_OFFICE = 'POST_OFFICE', 'Post Office / Challenge / Unity'
    KULENDE = 'KULENDE', 'Kulende / Sango / Maraba'
    GANMO = 'GANMO', 'Ganmo / Amoyo'
    OLOJE = 'OLOJE', 'Oloje / Ogidi'
    IREWOLEDE = 'IREWOLEDE', 'Irewolede'
    AIRPORT = 'AIRPORT', 'Airport / Eyenkorin Axis'


class CustomUser(AbstractUser):
    class Role(models.TextChoices):
        DONOR_SELLER = 'DONOR_SELLER', 'Donor / Seller (Business/Household/Farm)'
        RECIPIENT_BUYER = 'RECIPIENT_BUYER', 'Recipient / Buyer (Individual/Student)'
        CHARITY_NGO = 'CHARITY_NGO', 'Charity / NGO / Community Pantry'
        ADMIN = 'ADMIN', 'Platform Administrator'

    username = None  # Remove username field
    email = models.EmailField(_('email address'), unique=True)
    phone = models.CharField(max_length=20, verbose_name=_('Phone Number'))
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.RECIPIENT_BUYER,
        verbose_name=_('Role')
    )
    primary_neighborhood = models.CharField(
        max_length=50,
        choices=IlorinNeighborhood.choices,
        default=IlorinNeighborhood.TANKE,
        verbose_name=_('Primary Neighborhood')
    )
    is_verified = models.BooleanField(
        default=False,
        verbose_name=_('Verified Account'),
        help_text=_('Designates whether this seller or NGO has verified documentation.')
    )

    objects = CustomUserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['first_name', 'last_name', 'phone']

    class Meta:
        verbose_name = _('User')
        verbose_name_plural = _('Users')
        ordering = ['-date_joined']

    def __str__(self):
        full = self.get_full_name()
        return f"{full} ({self.email})" if full else self.email

    @property
    def is_donor(self):
        return self.role == self.Role.DONOR_SELLER

    @property
    def is_ngo(self):
        return self.role == self.Role.CHARITY_NGO

    @property
    def is_verified_ngo(self):
        return self.role == self.Role.CHARITY_NGO and self.is_verified

    def deactivate_and_anonymize(self):
        """
        Complies with Nigeria Data Protection Act (NDPA 2023) Right to Erasure.
        Anonymizes personal identifying data (PII) and deactivates login while preserving
        referential database integrity for historic transactions and impact metrics.

        Raises ValidationError if the user has active commitments (active food listings
        or pending reservations) that must be resolved first.
        """
        from django.core.exceptions import ValidationError
        from apps.reservations.models import Reservation
        from apps.listings.models import FoodListing

        # Guard against active reservations as recipient
        if Reservation.objects.filter(recipient=self, status=Reservation.Status.PENDING).exists():
            raise ValidationError(
                _("Cannot deactivate account while you have active pending reservations. Please cancel or complete them first.")
            )

        # Guard against active listings as donor
        if FoodListing.objects.filter(owner=self, status__in=[FoodListing.Status.ACTIVE, FoodListing.Status.FULLY_RESERVED]).exists():
            raise ValidationError(
                _("Cannot deactivate account while you have active food listings. Please withdraw them or complete all collections first.")
            )

        # Guard against pending reservations on donor's listings
        if Reservation.objects.filter(listing__owner=self, status=Reservation.Status.PENDING).exists():
            raise ValidationError(
                _("Cannot deactivate account while there are reservations pending collection on your listings.")
            )

        self.is_active = False
        self.set_unusable_password()
        self.first_name = "Former"
        self.last_name = "User"
        self.phone = f"0800000{self.id:04d}"
        self.email = f"anonymized_{self.id}@privacy.foodbridge.ng"
        if hasattr(self, 'profile'):
            self.profile.organization_name = ""
            self.profile.bio = ""
            self.profile.address_landmark = ""
            self.profile.save()
        self.save(update_fields=['is_active', 'password', 'first_name', 'last_name', 'phone', 'email'])


class UserProfile(models.Model):
    class BusinessType(models.TextChoices):
        BAKERY = 'BAKERY', 'Bakery'
        RESTAURANT = 'RESTAURANT', 'Restaurant / Eatery / Bukka'
        SUPERMARKET = 'SUPERMARKET', 'Supermarket / Grocery Store'
        FARM = 'FARM', 'Farm / Market Wholesaler'
        NGO = 'NGO', 'Charity / Non-Profit / Orphanage'
        HOUSEHOLD = 'HOUSEHOLD', 'Household / Private Individual'
        OTHER = 'OTHER', 'Other Food Vendor'

    class ContactMethod(models.TextChoices):
        PHONE_CALL = 'PHONE_CALL', 'Direct Phone Call'
        WHATSAPP = 'WHATSAPP', 'WhatsApp Message'
        EMAIL = 'EMAIL', 'Email'

    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name='profile')
    organization_name = models.CharField(max_length=200, blank=True, verbose_name=_('Business / Organization Name'))
    business_type = models.CharField(
        max_length=50,
        choices=BusinessType.choices,
        default=BusinessType.HOUSEHOLD,
        verbose_name=_('Business Type')
    )
    address_landmark = models.TextField(
        blank=True,
        verbose_name=_('Address Landmark'),
        help_text=_('Public landmark guide (e.g., Near Tanke Junction police post).')
    )
    preferred_contact = models.CharField(
        max_length=20,
        choices=ContactMethod.choices,
        default=ContactMethod.PHONE_CALL,
        verbose_name=_('Preferred Contact Method')
    )
    bio = models.TextField(blank=True, verbose_name=_('Bio / Mission'))

    def __str__(self):
        return self.organization_name or str(self.user)

