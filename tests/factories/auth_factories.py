from django.contrib.auth.models import Group, User

from factory import Sequence, post_generation
from factory.django import DjangoModelFactory, Password


class UserFactory(DjangoModelFactory):
    """
    A staff user, in the groups given by name in `groups`:

        UserFactory(username="finances", password="x", groups=["Finances"])

    Menu tools ask for the menu's group, not only for staff, so a test that opens one must log in with a user in that
    group, as in production. Missing groups are created.
    """

    class Meta:
        model = User
        skip_postgeneration_save = True

    username = Sequence(lambda n: f"user{n}")
    password = Password("x")
    is_staff = True

    @post_generation
    def groups(self, create, extracted, **kwargs):
        if create and extracted:
            self.groups.add(*(Group.objects.get_or_create(name=name)[0] for name in extracted))
