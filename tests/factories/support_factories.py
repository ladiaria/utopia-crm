from factory import Sequence, SubFactory
from factory.django import DjangoModelFactory

from support.models import Issue, Seller
from tests.factories.auth_factories import UserFactory
from tests.factories.core_factories import ContactFactory


class SellerFactory(DjangoModelFactory):
    """
    A seller with its own staff user. Pass `user__groups=["Sellers"]` to put that user in a group, or `user=None` for a
    seller without a user.
    """

    class Meta:
        model = Seller

    name = Sequence(lambda n: f"Seller {n}")
    user = SubFactory(UserFactory)


class IssueFactory(DjangoModelFactory):
    """
    An issue for a new contact. Category, subcategory and status are left empty: take them from the catalogue
    (fixtures) when the test needs them.
    """

    class Meta:
        model = Issue

    contact = SubFactory(ContactFactory)
