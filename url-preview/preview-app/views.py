import json
import requests
from bs4 import BeautifulSoup
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods


@csrf_exempt
@require_http_methods(["POST"])
def preview(request):
    """Fetch title, description, and favicon from a URL."""
    try:
        data = json.loads(request.body)
        url = data.get('url')
        if not url:
            return JsonResponse({'error': 'URL is required'}, status=400)
        
        # Fetch the page
        headers = {'User-Agent': 'Mozilla/5.0 (compatible; URLPreview/1.0)'}
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Extract title
        title_tag = soup.find('title')
        title = title_tag.get_text().strip() if title_tag else ''
        
        # Extract description
        desc_tag = soup.find('meta', attrs={'name': 'description'}) or \
                   soup.find('meta', attrs={'property': 'og:description'})
        description = desc_tag.get('content', '').strip() if desc_tag else ''
        
        # Extract favicon
        favicon_tag = soup.find('link', rel='icon') or \
                      soup.find('link', rel='shortcut icon') or \
                      soup.find('link', rel='apple-touch-icon')
        favicon = ''
        if favicon_tag and favicon_tag.get('href'):
            favicon = favicon_tag['href']
            # Make absolute
            from urllib.parse import urljoin
            favicon = urljoin(url, favicon)
        
        return JsonResponse({
            'title': title,
            'description': description,
            'favicon': favicon
        })
    
    except requests.RequestException as e:
        return JsonResponse({'error': f'Failed to fetch URL: {str(e)}'}, status=500)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)