from django.conf import settings


def feature_flags(request):
    return {
        'show_crocodile': settings.SHOW_CROCODILE,
    }
