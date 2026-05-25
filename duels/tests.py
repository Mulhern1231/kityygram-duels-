from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from cats.models import Cat
from .models import Duel, DuelVote

User = get_user_model()


class DuelAPITestCase(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='duel_owner',
            password='password',
        )
        self.other_user = User.objects.create_user(
            username='other_user',
            password='password',
        )
        self.voter = User.objects.create_user(
            username='voter',
            password='password',
        )
        self.first_cat = Cat.objects.create(
            name='Барсик',
            color='Black',
            birth_year=2020,
            owner=self.user,
        )
        self.second_cat = Cat.objects.create(
            name='Мурзик',
            color='Ginger',
            birth_year=2021,
            owner=self.other_user,
        )
        self.third_cat = Cat.objects.create(
            name='Снежок',
            color='White',
            birth_year=2022,
            owner=self.other_user,
        )

    def create_duel(self):
        return Duel.objects.create(
            first_cat=self.first_cat,
            second_cat=self.second_cat,
            created_by=self.user,
        )

    def test_guest_can_get_duels_list(self):
        self.create_duel()
        response = self.client.get(reverse('duels-list'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_guest_cannot_create_duel(self):
        response = self.client.post(reverse('duels-list'), {
            'first_cat': self.first_cat.id,
            'second_cat': self.second_cat.id,
        })
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_authenticated_user_can_create_duel(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(reverse('duels-list'), {
            'first_cat': self.first_cat.id,
            'second_cat': self.second_cat.id,
        })
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Duel.objects.count(), 1)

    def test_cannot_create_duel_with_same_cat(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(reverse('duels-list'), {
            'first_cat': self.first_cat.id,
            'second_cat': self.first_cat.id,
        })
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn(
            'Кот не может участвовать в дуэли сам с собой.',
            response.data['non_field_errors'],
        )

    def test_cannot_create_duplicate_active_duel(self):
        self.create_duel()
        self.client.force_authenticate(self.user)
        response = self.client.post(reverse('duels-list'), {
            'first_cat': self.second_cat.id,
            'second_cat': self.first_cat.id,
        })
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn(
            'Активная дуэль между этими котами уже существует.',
            response.data['non_field_errors'],
        )

    def test_authenticated_user_can_vote(self):
        duel = self.create_duel()
        self.client.force_authenticate(self.voter)
        response = self.client.post(reverse('duels-vote', args=[duel.id]), {
            'cat': self.first_cat.id,
        })
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(DuelVote.objects.count(), 1)

    def test_user_cannot_vote_twice_in_same_duel(self):
        duel = self.create_duel()
        DuelVote.objects.create(
            duel=duel,
            cat=self.first_cat,
            user=self.voter,
        )
        self.client.force_authenticate(self.voter)
        response = self.client.post(reverse('duels-vote', args=[duel.id]), {
            'cat': self.second_cat.id,
        })
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn(
            'Вы уже голосовали в этой дуэли.',
            response.data['non_field_errors'],
        )

    def test_user_cannot_vote_for_cat_outside_duel(self):
        duel = self.create_duel()
        self.client.force_authenticate(self.voter)
        response = self.client.post(reverse('duels-vote', args=[duel.id]), {
            'cat': self.third_cat.id,
        })
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn(
            'Можно голосовать только за котов, участвующих в дуэли.',
            response.data['non_field_errors'],
        )

    def test_creator_can_finish_duel(self):
        duel = self.create_duel()
        self.client.force_authenticate(self.user)
        response = self.client.post(reverse('duels-finish', args=[duel.id]))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        duel.refresh_from_db()
        self.assertEqual(duel.status, Duel.STATUS_FINISHED)

    def test_other_user_cannot_finish_duel(self):
        duel = self.create_duel()
        self.client.force_authenticate(self.other_user)
        response = self.client.post(reverse('duels-finish', args=[duel.id]))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_winner_is_calculated_after_finish(self):
        duel = self.create_duel()
        DuelVote.objects.create(
            duel=duel,
            cat=self.first_cat,
            user=self.voter,
        )
        self.client.force_authenticate(self.user)
        response = self.client.post(reverse('duels-finish', args=[duel.id]))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        duel.refresh_from_db()
        self.assertEqual(duel.winner, self.first_cat)

    def test_winner_is_null_when_votes_are_equal(self):
        duel = self.create_duel()
        DuelVote.objects.create(
            duel=duel,
            cat=self.first_cat,
            user=self.voter,
        )
        DuelVote.objects.create(
            duel=duel,
            cat=self.second_cat,
            user=self.other_user,
        )
        self.client.force_authenticate(self.user)
        response = self.client.post(reverse('duels-finish', args=[duel.id]))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        duel.refresh_from_db()
        self.assertIsNone(duel.winner)
