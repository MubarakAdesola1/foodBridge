from decimal import Decimal
from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.accounts.models import CustomUser, UserProfile, IlorinNeighborhood
from apps.listings.models import FoodCategory, FoodListing
from apps.reservations.models import Reservation
from apps.reservations.services import create_reservation_service, confirm_collection_service


class Command(BaseCommand):
    help = 'Populates realistic demo and testing data for FoodBridge Ilorin'

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE('Populating realistic FoodBridge Ilorin demo data...'))

        # 1. Admin account
        admin, _ = CustomUser.objects.get_or_create(
            email='admin@foodbridge.ng',
            defaults={
                'first_name': 'System',
                'last_name': 'Administrator',
                'phone': '08000000000',
                'role': CustomUser.Role.ADMIN,
                'is_staff': True,
                'is_superuser': True,
                'is_verified': True,
                'primary_neighborhood': IlorinNeighborhood.GRA,
            }
        )
        admin.set_password('AdminPass123!')
        admin.save()
        UserProfile.objects.get_or_create(user=admin, defaults={'organization_name': 'FoodBridge Ilorin HQ'})
        self.stdout.write(self.style.SUCCESS('  + Admin account ready: admin@foodbridge.ng / AdminPass123!'))

        # 2. Donor accounts
        baker, _ = CustomUser.objects.get_or_create(
            email='fate.bakery@foodbridge.ng',
            defaults={
                'first_name': 'Idris',
                'last_name': 'Bello',
                'phone': '08023456789',
                'role': CustomUser.Role.DONOR_SELLER,
                'is_verified': True,
                'primary_neighborhood': IlorinNeighborhood.FATE,
            }
        )
        baker.set_password('Password123!')
        baker.save()
        UserProfile.objects.get_or_create(
            user=baker,
            defaults={
                'organization_name': 'Heritage Bread & Confectionery',
                'business_type': UserProfile.BusinessType.BAKERY,
                'address_landmark': 'Beside Fate Roundabout, opposite Zenith Bank',
                'preferred_contact': UserProfile.ContactMethod.WHATSAPP,
            }
        )

        farmer, _ = CustomUser.objects.get_or_create(
            email='mandate.farmer@foodbridge.ng',
            defaults={
                'first_name': 'Kazeem',
                'last_name': 'Agro',
                'phone': '08034567890',
                'role': CustomUser.Role.DONOR_SELLER,
                'is_verified': True,
                'primary_neighborhood': IlorinNeighborhood.MANDATE,
            }
        )
        farmer.set_password('Password123!')
        farmer.save()
        UserProfile.objects.get_or_create(
            user=farmer,
            defaults={
                'organization_name': 'Kwara Agro Wholesalers',
                'business_type': UserProfile.BusinessType.FARM,
                'address_landmark': 'Mandate Market Main Gate 2, Line B Stall 14',
            }
        )

        # 3. Recipient accounts
        student, _ = CustomUser.objects.get_or_create(
            email='student.ali@foodbridge.ng',
            defaults={
                'first_name': 'Ali',
                'last_name': 'Mustapha',
                'phone': '09012345678',
                'role': CustomUser.Role.RECIPIENT_BUYER,
                'primary_neighborhood': IlorinNeighborhood.TANKE,
            }
        )
        student.set_password('Password123!')
        student.save()
        UserProfile.objects.get_or_create(user=student, defaults={'organization_name': 'Unilorin Student'})

        ngo, _ = CustomUser.objects.get_or_create(
            email='hope.orphanage@foodbridge.ng',
            defaults={
                'first_name': 'Grace',
                'last_name': 'Care',
                'phone': '08123456789',
                'role': CustomUser.Role.CHARITY_NGO,
                'is_verified': True,
                'primary_neighborhood': IlorinNeighborhood.POST_OFFICE,
            }
        )
        ngo.set_password('Password123!')
        ngo.save()
        UserProfile.objects.get_or_create(
            user=ngo,
            defaults={
                'organization_name': 'Hope Community Children Home',
                'business_type': UserProfile.BusinessType.NGO,
            }
        )

        self.stdout.write(self.style.SUCCESS('  + Demo users created (Password: Password123!).'))

        # Categories
        cat_bakery = FoodCategory.objects.get(slug='bakery-pastries')
        cat_veg = FoodCategory.objects.get(slug='fruits-fresh-vegetables')
        cat_meals = FoodCategory.objects.get(slug='cooked-meals-bukka-specials')
        cat_grains = FoodCategory.objects.get(slug='grains-cereals-tubers')

        now = timezone.now()

        # Listing 1: Discounted Bread in Fate
        l1, _ = FoodListing.objects.get_or_create(
            owner=baker,
            title='Fresh Sliced Bread (20 Loaves)',
            defaults={
                'category': cat_bakery,
                'description': 'Baked fresh today at 2 PM. Wholesome family-sized sweet bread expiring in 48 hours.',
                'listing_type': FoodListing.ListingType.DISCOUNTED_SALE,
                'original_price': Decimal('1200.00'),
                'discounted_price': Decimal('500.00'),
                'total_quantity': Decimal('20.00'),
                'available_quantity': Decimal('20.00'),
                'unit': FoodListing.MeasurementUnit.LOAVES,
                'condition_rating': FoodListing.ConditionRating.FRESH_SURPLUS,
                'bring_your_own_container': False,
                'collection_address': 'Shop 4, Fate Roundabout Plaza, Ilorin',
                'neighborhood': IlorinNeighborhood.FATE,
                'collection_start': now,
                'collection_end': now + timedelta(hours=6),
                'status': FoodListing.Status.ACTIVE,
            }
        )

        # Listing 2: Free Tomato Crates in Mandate
        l2, _ = FoodListing.objects.get_or_create(
            owner=farmer,
            title='Ripe Beef Tomatoes (6 Crates)',
            defaults={
                'category': cat_veg,
                'description': 'Harvest glut from Moro farm brought to Mandate Market. Wholesome and ripe, ideal for stew/paste.',
                'listing_type': FoodListing.ListingType.DONATION,
                'original_price': Decimal('0.00'),
                'discounted_price': Decimal('0.00'),
                'total_quantity': Decimal('6.00'),
                'available_quantity': Decimal('6.00'),
                'unit': FoodListing.MeasurementUnit.CRATES,
                'condition_rating': FoodListing.ConditionRating.COSMETIC_IMPERFECTION,
                'bring_your_own_container': True,
                'collection_address': 'Mandate Market Gate 2, Wholesale Vegetable Line, Stall 14',
                'neighborhood': IlorinNeighborhood.MANDATE,
                'collection_start': now,
                'collection_end': now + timedelta(hours=8),
                'status': FoodListing.Status.ACTIVE,
            }
        )

        # Listing 3: Cooked Dinner Portions in GRA
        l3, _ = FoodListing.objects.get_or_create(
            owner=baker,
            title='Jollof Rice & Fried Plantain (12 Plates)',
            defaults={
                'category': cat_meals,
                'description': 'Prepared for event catering this afternoon. Clean, hygienic, packaged in foil containers.',
                'listing_type': FoodListing.ListingType.DISCOUNTED_SALE,
                'original_price': Decimal('2500.00'),
                'discounted_price': Decimal('1000.00'),
                'total_quantity': Decimal('12.00'),
                'available_quantity': Decimal('12.00'),
                'unit': FoodListing.MeasurementUnit.PORTIONS,
                'condition_rating': FoodListing.ConditionRating.DAY_END_SURPLUS,
                'storage_instructions': 'Reheat thoroughly before consumption. Keep refrigerated if not eating immediately.',
                'bring_your_own_container': False,
                'collection_address': '18 Ahmadu Bello Way, GRA, Ilorin',
                'neighborhood': IlorinNeighborhood.GRA,
                'collection_start': now,
                'collection_end': now + timedelta(hours=4),
                'status': FoodListing.Status.ACTIVE,
            }
        )

        # Listing 4: Yam Tubers in Ipata
        l4, _ = FoodListing.objects.get_or_create(
            owner=farmer,
            title='Sweet Yam Tubers (10 Tubers)',
            defaults={
                'category': cat_grains,
                'description': 'Surplus yam tubers from Kaiama harvest. Good wholesome eating yams.',
                'listing_type': FoodListing.ListingType.DISCOUNTED_SALE,
                'original_price': Decimal('2000.00'),
                'discounted_price': Decimal('900.00'),
                'total_quantity': Decimal('10.00'),
                'available_quantity': Decimal('10.00'),
                'unit': FoodListing.MeasurementUnit.TUBERS,
                'condition_rating': FoodListing.ConditionRating.FRESH_SURPLUS,
                'bring_your_own_container': True,
                'collection_address': 'Ipata Market, Gambari section, Shed 8',
                'neighborhood': IlorinNeighborhood.IPATA,
                'collection_start': now,
                'collection_end': now + timedelta(hours=10),
                'status': FoodListing.Status.ACTIVE,
            }
        )

        self.stdout.write(self.style.SUCCESS('  + Sample listings created across Fate, Mandate, GRA, Ipata.'))

        # 4. Create sample completed transaction (so impact metrics showcase real rescued food)
        if not Reservation.objects.filter(listing=l1, recipient=student).exists():
            res_done = create_reservation_service(student, l1.id, Decimal('4.00'))
            confirm_collection_service(baker, res_done.id, res_done.verification_code)
            self.stdout.write(self.style.SUCCESS(f'  + Simulated completed handshake: 4 loaves collected by student (PIN: {res_done.verification_code}).'))

        # 5. Create 1 pending active reservation
        if not Reservation.objects.filter(listing=l2, recipient=ngo).exists():
            res_pending = create_reservation_service(ngo, l2.id, Decimal('2.00'))
            self.stdout.write(self.style.SUCCESS(f'  + Active pending reservation created for Hope Orphanage (PIN: {res_pending.verification_code}).'))

        self.stdout.write(self.style.SUCCESS('FoodBridge Ilorin demo data successfully populated!'))

