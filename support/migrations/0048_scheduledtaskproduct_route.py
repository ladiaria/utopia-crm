"""
The route of an address change goes from the change (ScheduledTask.route) to each of its products
(ScheduledTaskProduct.route): the products of one change can go to different routes (CRM-3).

ScheduledTask.subscription_products gets an explicit through model on the table Django had already created for it,
as Django's docs explain for "changing a ManyToManyField to use a through model": the table is not touched, only the
migration state. Then the route is added there, the routes already assigned are copied to the paper products of their
change, and ScheduledTask.route is removed.
"""

from django.db import migrations, models
import django.db.models.deletion


def copy_routes_to_products(apps, schema_editor):
    ScheduledTask = apps.get_model("support", "ScheduledTask")
    ScheduledTaskProduct = apps.get_model("support", "ScheduledTaskProduct")
    # Only the paper products: the digital ones never get a route in Route address changes
    for task in ScheduledTask.objects.filter(route__isnull=False):
        ScheduledTaskProduct.objects.filter(
            scheduledtask=task, subscriptionproduct__product__type="S", subscriptionproduct__product__digital=False
        ).update(route_id=task.route_id)


def copy_routes_to_tasks(apps, schema_editor):
    """Going back, a change keeps the route of its first product that has one."""
    ScheduledTask = apps.get_model("support", "ScheduledTask")
    ScheduledTaskProduct = apps.get_model("support", "ScheduledTaskProduct")
    for row in ScheduledTaskProduct.objects.filter(route__isnull=False).order_by("-id"):
        ScheduledTask.objects.filter(pk=row.scheduledtask_id).update(route_id=row.route_id)


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0138_remove_pricerule_replace_one"),
        ("logistics", "0016_routechange_address"),
        ("support", "0047_scheduledtask_issue"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[],
            state_operations=[
                migrations.CreateModel(
                    name="ScheduledTaskProduct",
                    fields=[
                        (
                            "id",
                            models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID"),
                        ),
                        (
                            "scheduledtask",
                            models.ForeignKey(
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="product_rows",
                                to="support.scheduledtask",
                            ),
                        ),
                        (
                            "subscriptionproduct",
                            models.ForeignKey(
                                on_delete=django.db.models.deletion.CASCADE, to="core.subscriptionproduct"
                            ),
                        ),
                    ],
                    options={
                        "verbose_name": "Scheduled task product",
                        "verbose_name_plural": "Scheduled task products",
                        "db_table": "support_scheduledtask_subscription_products",
                        "unique_together": {("scheduledtask", "subscriptionproduct")},
                    },
                ),
                migrations.AlterField(
                    model_name="scheduledtask",
                    name="subscription_products",
                    field=models.ManyToManyField(through="support.ScheduledTaskProduct", to="core.subscriptionproduct"),
                ),
            ],
        ),
        migrations.AddField(
            model_name="scheduledtaskproduct",
            name="route",
            field=models.ForeignKey(
                blank=True,
                help_text=(
                    "Address changes only: the route the product gets when the change runs. The order stays empty."
                ),
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="+",
                to="logistics.route",
                verbose_name="Route",
            ),
        ),
        migrations.RunPython(copy_routes_to_products, copy_routes_to_tasks),
        migrations.RemoveField(
            model_name="historicalscheduledtask",
            name="route",
        ),
        migrations.RemoveField(
            model_name="scheduledtask",
            name="route",
        ),
    ]
