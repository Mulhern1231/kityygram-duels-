from django.contrib import admin

from .models import Duel, DuelVote


@admin.register(Duel)
class DuelAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'first_cat', 'second_cat', 'created_by', 'status', 'winner',
        'created_at', 'finished_at',
    )
    list_filter = ('status', 'created_at', 'finished_at')
    search_fields = (
        'first_cat__name', 'second_cat__name', 'created_by__username',
        'winner__name',
    )
    readonly_fields = ('created_at', 'updated_at', 'finished_at')


@admin.register(DuelVote)
class DuelVoteAdmin(admin.ModelAdmin):
    list_display = ('id', 'duel', 'cat', 'user', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('cat__name', 'user__username')
    readonly_fields = ('created_at',)
