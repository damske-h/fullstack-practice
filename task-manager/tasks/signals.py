from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import PRIORITY_LEVELS, PriorityChoice, Proposal


@receiver(post_save, sender=Proposal)
def create_priority_choices(sender, instance, created, **kwargs):
    """Cada proposta nasce com as mesmas cinco opções de prioridade."""
    if created:
        PriorityChoice.objects.bulk_create(
            [
                PriorityChoice(proposal=instance, label=label, weight=weight)
                for weight, label in PRIORITY_LEVELS
            ]
        )
