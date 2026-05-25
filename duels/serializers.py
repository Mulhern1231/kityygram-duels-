from rest_framework import serializers

from cats.models import Cat
from cats.serializers import CatSerializer
from .models import Duel, DuelVote


class DuelVoteShortSerializer(serializers.ModelSerializer):
    cat_name = serializers.CharField(source='cat.name', read_only=True)
    username = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = DuelVote
        fields = ('id', 'cat', 'cat_name', 'user', 'username', 'created_at')


class DuelVoteSerializer(serializers.ModelSerializer):
    cat = serializers.PrimaryKeyRelatedField(queryset=Cat.objects.all())

    class Meta:
        model = DuelVote
        fields = ('id', 'duel', 'cat', 'user', 'created_at')
        read_only_fields = ('id', 'duel', 'user', 'created_at')

    def validate(self, data):
        """Проверяет, что голос относится к активной дуэли и ее участнику."""
        duel = self.context['duel']
        request = self.context['request']
        cat = data['cat']

        if duel.status != Duel.STATUS_ACTIVE:
            raise serializers.ValidationError(
                'Голосование доступно только в активной дуэли.'
            )
        if cat not in (duel.first_cat, duel.second_cat):
            raise serializers.ValidationError(
                'Можно голосовать только за котов, участвующих в дуэли.'
            )
        if DuelVote.objects.filter(duel=duel, user=request.user).exists():
            raise serializers.ValidationError(
                'Вы уже голосовали в этой дуэли.'
            )
        return data

    def create(self, validated_data):
        """Создает голос от имени текущего пользователя."""
        return DuelVote.objects.create(
            duel=self.context['duel'],
            user=self.context['request'].user,
            **validated_data,
        )


class DuelStatsMixin:
    def get_first_cat_votes(self, obj):
        return obj.first_cat_votes_count()

    def get_second_cat_votes(self, obj):
        return obj.second_cat_votes_count()

    def get_total_votes(self, obj):
        return obj.total_votes_count()


class DuelListSerializer(DuelStatsMixin, serializers.ModelSerializer):
    first_cat_votes = serializers.SerializerMethodField()
    second_cat_votes = serializers.SerializerMethodField()
    total_votes = serializers.SerializerMethodField()
    first_cat_name = serializers.CharField(
        source='first_cat.name',
        read_only=True,
    )
    second_cat_name = serializers.CharField(
        source='second_cat.name',
        read_only=True,
    )
    created_by_username = serializers.CharField(
        source='created_by.username',
        read_only=True,
    )
    winner_name = serializers.CharField(
        source='winner.name',
        read_only=True,
        allow_null=True,
        default=None,
    )

    class Meta:
        model = Duel
        fields = (
            'id', 'first_cat', 'first_cat_name', 'second_cat',
            'second_cat_name', 'created_by', 'created_by_username', 'status',
            'winner', 'winner_name', 'first_cat_votes', 'second_cat_votes',
            'total_votes', 'created_at', 'finished_at',
        )


class DuelDetailSerializer(DuelStatsMixin, serializers.ModelSerializer):
    first_cat_votes = serializers.SerializerMethodField()
    second_cat_votes = serializers.SerializerMethodField()
    total_votes = serializers.SerializerMethodField()
    first_cat_detail = CatSerializer(source='first_cat', read_only=True)
    second_cat_detail = CatSerializer(source='second_cat', read_only=True)
    created_by_username = serializers.CharField(
        source='created_by.username',
        read_only=True,
    )
    winner_detail = CatSerializer(read_only=True, allow_null=True)
    votes = DuelVoteShortSerializer(many=True, read_only=True)

    class Meta:
        model = Duel
        fields = (
            'id', 'first_cat', 'first_cat_detail', 'second_cat',
            'second_cat_detail', 'created_by', 'created_by_username',
            'status', 'winner', 'winner_detail', 'first_cat_votes',
            'second_cat_votes', 'total_votes', 'created_at', 'updated_at',
            'finished_at', 'votes',
        )


class DuelCreateSerializer(serializers.ModelSerializer):
    first_cat = serializers.PrimaryKeyRelatedField(queryset=Cat.objects.all())
    second_cat = serializers.PrimaryKeyRelatedField(queryset=Cat.objects.all())

    class Meta:
        model = Duel
        fields = ('id', 'first_cat', 'second_cat')

    def validate(self, data):
        """Запрещает дуэль кота с собой и дубликат активной дуэли."""
        first_cat = data['first_cat']
        second_cat = data['second_cat']

        if first_cat == second_cat:
            raise serializers.ValidationError(
                'Кот не может участвовать в дуэли сам с собой.'
            )
        active_duel_exists = Duel.objects.filter(
            first_cat=first_cat,
            second_cat=second_cat,
            status=Duel.STATUS_ACTIVE,
        ).exists() or Duel.objects.filter(
            first_cat=second_cat,
            second_cat=first_cat,
            status=Duel.STATUS_ACTIVE,
        ).exists()
        if active_duel_exists:
            raise serializers.ValidationError(
                'Активная дуэль между этими котами уже существует.'
            )
        return data

    def create(self, validated_data):
        """Создает дуэль от имени текущего пользователя."""
        created_by = validated_data.pop(
            'created_by',
            self.context['request'].user,
        )
        return Duel.objects.create(created_by=created_by, **validated_data)


class DuelFinishSerializer(DuelStatsMixin, serializers.ModelSerializer):
    first_cat_votes = serializers.SerializerMethodField()
    second_cat_votes = serializers.SerializerMethodField()
    total_votes = serializers.SerializerMethodField()

    class Meta:
        model = Duel
        fields = (
            'id', 'status', 'winner', 'first_cat_votes', 'second_cat_votes',
            'total_votes', 'finished_at',
        )
