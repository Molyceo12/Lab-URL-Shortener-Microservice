"""
Application factory for short_url_preview.

Creates and configures the Django application based on environment.
"""

import os
from django.conf import settings
from django.core.wsgi import get_wsgi_application


def create_app(env: str = None):
    """
    Create Django application for the given environment.
    
    Args:
        env: Environment name ('dev', 'prod', 'test'). 
             Defaults to DJANGO_SETTINGS_MODULE env var or 'dev'.
    
    Returns:
        Configured WSGI application.
    """
    if env is None:
        env = os.environ.get('DJANGO_ENV', 'dev')
    
    settings_map = {
        'dev': 'short_url_preview.settings.dev',
        'prod': 'short_url_preview.settings.prod',
        'test': 'short_url_preview.settings.dev',
    }
    
    settings_module = settings_map.get(env, 'short_url_preview.settings.dev')
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', settings_module)
    
    # Configure Django settings
    if not settings.configured:
        settings.configure()
    
    return get_wsgi_application()


# For backwards compatibility
def get_wsgi_application_instance():
    """Get WSGI application for production."""
    return create_app('prod')


# Default export
application = create_app()