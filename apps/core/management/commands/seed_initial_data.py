from django.core.management.base import BaseCommand
from django.utils.text import slugify
from apps.listings.models import FoodCategory


INITIAL_CATEGORIES = [
    {
        'name': 'Bakery & Pastries',
        'icon_name': 'cake2',
        'description': 'Surplus loaves of bread, rolls, meat pies, and freshly baked pastries.'
    },
    {
        'name': 'Cooked Meals & Bukka Specials',
        'icon_name': 'egg-fried',
        'description': 'Prepared lunch and dinner portions from local restaurants, eateries, and caterers.'
    },
    {
        'name': 'Fruits & Fresh Vegetables',
        'icon_name': 'apple',
        'description': 'Farm harvest surplus including tomatoes, peppers, onions, greens, and plantains.'
    },
    {
        'name': 'Grains, Cereals & Tubers',
        'icon_name': 'box-seam',
        'description': 'Yam tubers, sweet potatoes, bags of rice, beans, garri, and whole grains.'
    },
    {
        'name': 'Packaged & Canned Groceries',
        'icon_name': 'archive',
        'description': 'Supermarket and grocery pantry items approaching Best-Before manufacturer dates.'
    },
    {
        'name': 'Dairy & Poultry',
        'icon_name': 'cup-hot',
        'description': 'Fresh eggs, cheese, yogurts, and properly stored dairy surplus.'
    },
    {
        'name': 'Other Food Items',
        'icon_name': 'basket',
        'description': 'Miscellaneous wholesome edible food items and culinary ingredients.'
    },
]


class Command(BaseCommand):
    help = 'Seeds initial Food Categories for FoodBridge Ilorin'

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE('Seeding FoodBridge initial categories...'))
        created_count = 0
        for cat_data in INITIAL_CATEGORIES:
            slug = slugify(cat_data['name'])
            category, created = FoodCategory.objects.get_or_create(
                slug=slug,
                defaults={
                    'name': cat_data['name'],
                    'icon_name': cat_data['icon_name'],
                    'description': cat_data['description'],
                    'is_active': True,
                }
            )
            if created:
                created_count += 1
                self.stdout.write(self.style.SUCCESS(f"  + Created Category: {category.name}"))
            else:
                self.stdout.write(f"  = Category already exists: {category.name}")

        self.stdout.write(self.style.SUCCESS(f'Successfully initialized {created_count} food categories.'))

