from django import template

register = template.Library()


@register.filter
def can_delete(report, user):
    """Usage: {% if report|can_delete:user %}"""
    return report.can_delete(user)
