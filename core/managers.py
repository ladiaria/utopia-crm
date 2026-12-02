from django.db.models import Manager

from .choices import PRODUCT_EDITION_FREQUENCY_ONE_SHOT


class ProductManager(Manager):

    def get_by_natural_key(self, slug):
        return self.get(slug=slug)

    def needs_address(self):
        """The products that need an address, as a queryset: the query version of Product.needs_address."""
        return self.filter(digital=False).exclude(edition_frequency=PRODUCT_EDITION_FREQUENCY_ONE_SHOT)
