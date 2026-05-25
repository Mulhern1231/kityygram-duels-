from django.conf import settings
from django.db import models
from django.utils import timezone

from cats.models import Cat


class Duel(models.Model):
    STATUS_ACTIVE = 'active'
    STATUS_FINISHED = 'finished'
    STATUS_CANCELLED = 'cancelled'
    STATUS_CHOICES = (
        (STATUS_ACTIVE, 'Активна'),
        (STATUS_FINISHED, 'Завершена'),
        (STATUS_CANCELLED, 'Отменена'),
    )

    first_cat = models.ForeignKey(
        Cat,
        related_name='duels_as_first',
        on_delete=models.CASCADE,
    )
    second_cat = models.ForeignKey(
        Cat,
        related_name='duels_as_second',
        on_delete=models.CASCADE,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name='created_duels',
        on_delete=models.CASCADE,
    )
    status = models.CharField(
        max_length=16,
        choices=STATUS_CHOICES,
        default=STATUS_ACTIVE,
    )
    winner = models.ForeignKey(
        Cat,
        related_name='won_duels',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Дуэль котов'
        verbose_name_plural = 'Дуэли котов'
        constraints = [
            models.CheckConstraint(
                check=~models.Q(first_cat=models.F('second_cat')),
                name='duel_cats_must_be_different',
            ),
        ]

    def __str__(self):
        return f'Дуэль: {self.first_cat} vs {self.second_cat}'

    def first_cat_votes_count(self):
        """Считает голоса за первого кота."""
        return self.votes.filter(cat=self.first_cat).count()

    def second_cat_votes_count(self):
        """Считает голоса за второго кота."""
        return self.votes.filter(cat=self.second_cat).count()

    def total_votes_count(self):
        """Считает общее количество голосов в дуэли."""
        return self.votes.count()

    def calculate_winner(self):
        """Возвращает победителя или None, если голосов нет либо ничья."""
        first_votes = self.first_cat_votes_count()
        second_votes = self.second_cat_votes_count()
        if first_votes > second_votes:
            return self.first_cat
        if second_votes > first_votes:
            return self.second_cat
        return None

    def finish(self):
        """Завершает дуэль, фиксирует победителя и дату завершения."""
        self.winner = self.calculate_winner()
        self.status = self.STATUS_FINISHED
        self.finished_at = timezone.now()
        self.save()
        return self


class DuelVote(models.Model):
    duel = models.ForeignKey(
        Duel,
        related_name='votes',
        on_delete=models.CASCADE,
    )
    cat = models.ForeignKey(
        Cat,
        related_name='duel_votes',
        on_delete=models.CASCADE,
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name='duel_votes',
        on_delete=models.CASCADE,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Голос в дуэли'
        verbose_name_plural = 'Голоса в дуэлях'
        constraints = [
            models.UniqueConstraint(
                fields=['duel', 'user'],
                name='unique_vote_per_user_per_duel',
            ),
        ]

    def __str__(self):
        return f'{self.user} проголосовал за {self.cat} в дуэли {self.duel_id}'
