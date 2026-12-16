from factory import Faker, Sequence
from factory.django import DjangoModelFactory

from logistics.models import Distributor, Route


class DistributorFactory(DjangoModelFactory):
    class Meta:
        model = Distributor

    name = Sequence(lambda n: f"Distributor {n}")
    active = True


class RouteFactory(DjangoModelFactory):
    class Meta:
        model = Route

    number = Faker("random_int", min=1, max=50)
    active = True
