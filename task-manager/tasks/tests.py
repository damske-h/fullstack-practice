from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import PRIORITY_LEVELS, Proposal, Task, Vote


User = get_user_model()


class ProposalModelTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user(username="author", password="secret")

    def test_new_proposal_creates_five_priority_choices(self):
        proposal = Proposal.objects.create(
            title="Adicionar exportação", description="CSV", created_by=self.author
        )
        self.assertEqual(proposal.priority_choices.count(), len(PRIORITY_LEVELS))

    def test_was_published_recently_rejects_future_and_old_proposals(self):
        future = Proposal.objects.create(
            title="Futura", description="x", created_by=self.author,
            created_at=timezone.now() + timedelta(days=1),
        )
        old = Proposal.objects.create(
            title="Antiga", description="x", created_by=self.author,
            created_at=timezone.now() - timedelta(days=2),
        )
        recent = Proposal.objects.create(
            title="Recente", description="x", created_by=self.author,
            created_at=timezone.now() - timedelta(hours=1),
        )
        self.assertIs(future.was_published_recently(), False)
        self.assertIs(old.was_published_recently(), False)
        self.assertIs(recent.was_published_recently(), True)

    def test_score_weights_votes_by_priority(self):
        proposal = Proposal.objects.create(title="Melhoria", description="x", created_by=self.author)
        critical = proposal.priority_choices.get(weight=5)
        backlog = proposal.priority_choices.get(weight=1)
        critical.votes = 2
        backlog.votes = 3
        critical.save()
        backlog.save()
        self.assertEqual(proposal.score, 13)
        self.assertEqual(proposal.vote_count, 5)


class ProposalViewTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user(username="author", password="secret")
        self.voter = User.objects.create_user(username="voter", password="secret")
        self.staff = User.objects.create_user(username="staff", password="secret", is_staff=True)

    def create_proposal(self, title="Proposta"):
        return Proposal.objects.create(title=title, description="Descrição", created_by=self.author)

    def test_proposal_list_shows_empty_message(self):
        response = self.client.get(reverse("tasks:proposal_list"))
        self.assertContains(response, "Não há propostas abertas.")

    def test_logged_in_user_can_create_proposal(self):
        self.client.force_login(self.author)
        response = self.client.post(reverse("tasks:new_proposal"), {"title": "Nova tarefa", "description": "Detalhes"})
        proposal = Proposal.objects.get(title="Nova tarefa")
        self.assertRedirects(response, reverse("tasks:proposal_detail", args=[proposal.pk]))
        self.assertEqual(proposal.priority_choices.count(), 5)

    def test_vote_requires_a_choice(self):
        proposal = self.create_proposal()
        self.client.force_login(self.voter)
        response = self.client.post(reverse("tasks:vote", args=[proposal.pk]))
        self.assertContains(response, "Selecione uma prioridade", status_code=200)

    def test_voter_can_change_priority_without_counting_twice(self):
        proposal = self.create_proposal()
        high = proposal.priority_choices.get(weight=4)
        low = proposal.priority_choices.get(weight=2)
        self.client.force_login(self.voter)
        self.client.post(reverse("tasks:vote", args=[proposal.pk]), {"choice": high.pk})
        self.client.post(reverse("tasks:vote", args=[proposal.pk]), {"choice": low.pk})
        high.refresh_from_db()
        low.refresh_from_db()
        self.assertEqual(high.votes, 0)
        self.assertEqual(low.votes, 1)
        self.assertEqual(Vote.objects.filter(proposal=proposal, voter=self.voter).count(), 1)

    def test_staff_choose_turns_highest_scored_proposal_into_task(self):
        winner = self.create_proposal("Vencedora")
        loser = self.create_proposal("Descartada")
        choice = winner.priority_choices.get(weight=5)
        choice.votes = 2
        choice.save()
        self.client.force_login(self.staff)
        response = self.client.post(reverse("tasks:choose"))
        self.assertRedirects(response, reverse("tasks:index"))
        task = Task.objects.get(title="Vencedora")
        self.assertEqual(task.priority_score, 10)
        self.assertEqual(task.assignees.count(), 0)
        self.assertFalse(Proposal.objects.filter(pk=loser.pk).exists())
        winner.refresh_from_db()
        self.assertFalse(winner.is_open)

    def test_non_staff_cannot_choose_a_winner(self):
        self.create_proposal()
        self.client.force_login(self.voter)
        response = self.client.post(reverse("tasks:choose"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Task.objects.count(), 0)

    def test_users_can_independently_join_and_leave_a_task(self):
        task = Task.objects.create(title="Tarefa", description="Descrição")
        self.client.force_login(self.author)

        self.client.post(reverse("tasks:join_task", args=[task.pk]))
        self.client.force_login(self.voter)
        self.client.post(reverse("tasks:join_task", args=[task.pk]))
        task.refresh_from_db()
        self.assertEqual(task.assignees.count(), 2)

        self.client.post(reverse("tasks:leave_task", args=[task.pk]))
        self.assertTrue(task.assignees.filter(pk=self.author.pk).exists())
        self.assertFalse(task.assignees.filter(pk=self.voter.pk).exists())
