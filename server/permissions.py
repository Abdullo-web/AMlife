from rest_framework.permissions import BasePermission, SAFE_METHODS


class IsOwnerOrReadOnly(BasePermission):
    """
    Читать могут все.
    Изменять и удалять может только владелец объекта или администратор.

    Поле владельца берётся из view.owner_field (по умолчанию 'owner').
    Например: owner_field = 'author' для Post, owner_field = 'user' для Like.
    """

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True

        if request.user.is_staff:
            return True

        owner_field = getattr(view, 'owner_field', 'owner')
        return getattr(obj, owner_field) == request.user


class IsAdminOrReadOnly(BasePermission):
    """Читать могут все, изменять — только администратор."""

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True

        return request.user.is_authenticated and request.user.is_staff
