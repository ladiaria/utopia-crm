# coding=utf-8
"""
Cola de takeovers: la ficha duplicada no se pierde de vista al aprobar el pedido (CRM-71).

Cuando el takeover se queda con la cuenta de la ficha y absorbe la de otra ficha de la misma persona, esa otra ficha
queda sin cuenta web (`released_contact_id`) y hay que fusionarla en el CRM. La tarjeta del pedido pendiente la
muestra; después de aprobar, sólo la muestra la sección de duplicados sin fusionar, hasta que alguien la fusiona.
"""
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.test.utils import override_settings
from django.urls import reverse
from django.utils import timezone

from core.email_takeover_queue import approved_with_unmerged_duplicate
from core.models import MERGED_AWAY_CONTACT_TAG, EmailTakeoverRequest
from tests.factories import ContactFactory, UserFactory


@override_settings(WEB_UPDATE_USER_ENABLED=False, WEB_CREATE_USER_ENABLED=False)
class TestDuplicadosSinFusionar(TestCase):
    def setUp(self):
        self.queda = ContactFactory()
        self.duplicado = ContactFactory()

    def _pedido(self, status=EmailTakeoverRequest.APPROVED, contact=None, released_contact_id=None):
        return EmailTakeoverRequest.objects.create(
            contact=contact or self.queda,
            requested_email="nuevo@example.com",
            status=status,
            resolved_at=timezone.now() if status != EmailTakeoverRequest.PENDING else None,
            preview_detail={
                "mode": "merge",
                "released_contact_id": released_contact_id or self.duplicado.pk,
            },
        )

    def test_aprobado_con_duplicado_sin_fusionar_aparece(self):
        pedido = self._pedido()

        pendientes = approved_with_unmerged_duplicate()

        self.assertEqual(pendientes, [pedido])
        self.assertEqual(pendientes[0].duplicate_contact, self.duplicado)

    def test_duplicado_fusionado_no_aparece(self):
        self._pedido()
        self.duplicado.tags.add(MERGED_AWAY_CONTACT_TAG)

        self.assertEqual(approved_with_unmerged_duplicate(), [])

    def test_fusionado_al_reves_tampoco_aparece(self):
        """Si se fusionó la ficha del pedido dentro del duplicado, el duplicado es la que queda."""
        self._pedido()
        self.queda.tags.add(MERGED_AWAY_CONTACT_TAG)

        self.assertEqual(approved_with_unmerged_duplicate(), [])

    def test_duplicado_borrado_no_aparece(self):
        self._pedido()
        self.duplicado.delete()

        self.assertEqual(approved_with_unmerged_duplicate(), [])

    def test_pendientes_y_rechazados_no_aparecen(self):
        """El pendiente ya lo muestra su tarjeta; el rechazado no dejó ninguna ficha sin cuenta."""
        self._pedido(status=EmailTakeoverRequest.PENDING)
        self._pedido(status=EmailTakeoverRequest.REJECTED)

        self.assertEqual(approved_with_unmerged_duplicate(), [])

    def test_aprobado_sin_duplicado_no_aparece(self):
        EmailTakeoverRequest.objects.create(
            contact=self.queda,
            requested_email="nuevo@example.com",
            status=EmailTakeoverRequest.APPROVED,
            preview_detail={"mode": "attach_only"},
        )

        self.assertEqual(approved_with_unmerged_duplicate(), [])

    def test_la_cola_muestra_el_duplicado_con_su_link(self):
        self._pedido()
        supervisor = UserFactory()
        supervisor.user_permissions.add(Permission.objects.get(codename="can_takeover_email"))
        self.client.force_login(supervisor)

        response = self.client.get(reverse("email_takeover_queue"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["unmerged_duplicates"]), 1)
        self.assertContains(response, reverse("contact_detail", args=[self.duplicado.pk]))

    def test_sin_duplicados_la_seccion_no_aparece(self):
        supervisor = UserFactory()
        supervisor.user_permissions.add(Permission.objects.get(codename="can_takeover_email"))
        self.client.force_login(supervisor)

        response = self.client.get(reverse("email_takeover_queue"))

        self.assertEqual(response.context["unmerged_duplicates"], [])
        self.assertNotContains(response, "card-warning")
