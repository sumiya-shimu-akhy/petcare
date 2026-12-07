from django.contrib import admin
from .models import ProviderProfile


@admin.register(ProviderProfile)
class ProviderProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'service_type', 'area', 'fee', 'is_verified')
    list_editable = ('is_verified',)
    list_filter = ('service_type', 'is_verified')
    actions = ['verify_selected', 'unverify_selected']

    @admin.action(description='Mark selected providers as verified')
    def verify_selected(self, request, queryset):
        count = queryset.update(is_verified=True)
        self.message_user(request, '%d provider(s) marked as verified.' % count)

    @admin.action(description='Remove verification from selected providers')
    def unverify_selected(self, request, queryset):
        count = queryset.update(is_verified=False)
        self.message_user(request, '%d provider(s) are no longer verified.' % count)