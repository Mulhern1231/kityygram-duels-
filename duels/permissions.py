from rest_framework.permissions import BasePermission, SAFE_METHODS


class IsDuelCreatorOrAdminOrReadOnly(BasePermission):
    """Разрешает изменение дуэли только создателю или администратору."""

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.is_staff:
            return True
        return obj.created_by == request.user
