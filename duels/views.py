from django_filters.rest_framework import DjangoFilterBackend
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from .models import Duel
from .permissions import IsDuelCreatorOrAdminOrReadOnly
from .serializers import (
    DuelCreateSerializer,
    DuelDetailSerializer,
    DuelFinishSerializer,
    DuelListSerializer,
    DuelVoteSerializer,
)


class DuelViewSet(viewsets.ModelViewSet):
    """API для создания дуэлей, голосования и фиксации результата."""

    queryset = Duel.objects.select_related(
        'first_cat',
        'second_cat',
        'created_by',
        'winner',
    ).prefetch_related('votes')
    pagination_class = PageNumberPagination
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = [
        'status', 'created_by', 'first_cat', 'second_cat', 'winner',
    ]
    search_fields = [
        'first_cat__name', 'second_cat__name', 'created_by__username',
    ]
    ordering_fields = ['created_at', 'finished_at', 'status']
    ordering = ['-created_at']

    def get_serializer_class(self):
        if self.action == 'list':
            return DuelListSerializer
        if self.action == 'retrieve':
            return DuelDetailSerializer
        if self.action == 'create':
            return DuelCreateSerializer
        if self.action == 'vote':
            return DuelVoteSerializer
        if self.action == 'finish':
            return DuelFinishSerializer
        return DuelDetailSerializer

    def get_permissions(self):
        if self.action in ('list', 'retrieve'):
            permission_classes = [AllowAny]
        elif self.action in ('create', 'vote', 'my'):
            permission_classes = [IsAuthenticated]
        elif self.action == 'finish':
            permission_classes = [IsAuthenticated]
        else:
            permission_classes = [IsDuelCreatorOrAdminOrReadOnly]
        return [permission() for permission in permission_classes]

    @swagger_auto_schema(
        operation_summary='Создать дуэль котов',
        request_body=DuelCreateSerializer,
        responses={
            201: DuelDetailSerializer,
            400: 'Ошибка валидации',
            401: 'Пользователь не авторизован',
        },
    )
    def create(self, request, *args, **kwargs):
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        """Записывает пользователя, создавшего дуэль."""
        serializer.save(created_by=self.request.user)

    @swagger_auto_schema(
        method='get',
        operation_summary='Получить мои дуэли',
        responses={
            200: DuelListSerializer(many=True),
            401: 'Пользователь не авторизован',
        },
    )
    @action(detail=False, methods=['get'])
    def my(self, request):
        """Возвращает дуэли, созданные текущим пользователем."""
        duels = self.filter_queryset(
            self.get_queryset().filter(created_by=request.user)
        )
        page = self.paginate_queryset(duels)
        if page is not None:
            serializer = DuelListSerializer(
                page,
                many=True,
                context=self.get_serializer_context(),
            )
            return self.get_paginated_response(serializer.data)
        serializer = DuelListSerializer(
            duels,
            many=True,
            context=self.get_serializer_context(),
        )
        return Response(serializer.data)

    @swagger_auto_schema(
        method='post',
        operation_summary='Проголосовать в дуэли',
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['cat'],
            properties={
                'cat': openapi.Schema(
                    type=openapi.TYPE_INTEGER,
                    example=1,
                    description='ID кота, за которого отдается голос.',
                ),
            },
        ),
        responses={
            201: DuelDetailSerializer,
            400: 'Ошибка валидации',
            401: 'Пользователь не авторизован',
            403: 'Доступ запрещён',
            404: 'Дуэль не найдена',
        },
    )
    @action(detail=True, methods=['post'])
    def vote(self, request, pk=None):
        """Принимает голос пользователя за одного из участников дуэли."""
        duel = self.get_object()
        serializer = self.get_serializer(
            data=request.data,
            context={'request': request, 'duel': duel},
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        duel.refresh_from_db()
        response_serializer = DuelDetailSerializer(
            duel,
            context=self.get_serializer_context(),
        )
        return Response(
            response_serializer.data,
            status=status.HTTP_201_CREATED,
        )

    @swagger_auto_schema(
        method='post',
        operation_summary='Завершить дуэль',
        responses={
            200: DuelFinishSerializer,
            400: 'Дуэль уже завершена или отменена',
            401: 'Пользователь не авторизован',
            403: 'Завершить может только создатель или админ',
            404: 'Дуэль не найдена',
        },
    )
    @action(detail=True, methods=['post'])
    def finish(self, request, pk=None):
        """Завершает активную дуэль и возвращает итог голосования."""
        duel = self.get_object()
        if not request.user.is_staff and duel.created_by != request.user:
            raise PermissionDenied(
                'Завершить дуэль может только её создатель или администратор.'
            )
        if duel.status != Duel.STATUS_ACTIVE:
            raise ValidationError(
                'Завершить можно только активную дуэль.'
            )
        duel.finish()
        serializer = self.get_serializer(duel)
        return Response(serializer.data)
