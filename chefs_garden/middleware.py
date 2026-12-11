from django.http import HttpResponsePermanentRedirect


class CanonicalHostMiddleware:
    """301-redirect apex chefsgardenfiji.com to canonical https://www.chefsgardenfiji.com."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        host = request.get_host().split(':')[0].lower()
        if host == 'chefsgardenfiji.com':
            return HttpResponsePermanentRedirect(
                f"https://www.chefsgardenfiji.com{request.get_full_path()}"
            )
        return self.get_response(request)
