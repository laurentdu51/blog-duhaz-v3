from django.shortcuts import render, get_object_or_404, redirect
from django.template import loader
from django.urls import reverse
from django.http import HttpResponse, HttpResponsePermanentRedirect
from django.utils.html import strip_tags
from django.core.paginator import Paginator
from django.db.models import Q
import json
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings
from django.contrib.auth import get_user_model
import jwt

from core.views import gen_page_base
from blog.models import Blog, Cat_Blog, Blog_search_Form
from blog.seo_helpers import SEOMetadata


def blog_index(request, bcat):
    """Vue pour la liste des articles du blog"""
    template = loader.get_template('listing.html')
    page = gen_page_base()
    
    # Recherche
    b_search = request.GET.get('b_search')
    if b_search:
        page.blog_search = Blog_search_Form(initial={'b_search': b_search})
        q = Q(b_titre__icontains=b_search) | Q(b_mots_clefs__icontains=b_search) | Q(b_description__icontains=b_search)
    else:
        page.blog_search = Blog_search_Form()
    
    # Filtrage des articles
    category = None
    if bcat == "index":
        if b_search:
            blog_art = Blog.objects.filter(b_publier=True).filter(q).order_by('-b_publdate')[:5]
        else:
            blog_art = Blog.objects.filter(b_publier=True).order_by('-b_publdate')[:5]
        page.blog_cat = Cat_Blog.objects.all()[:15]
    elif bcat == "all":
        blog_art = Blog.objects.filter(b_publier=True).order_by('-b_publdate')
        page.blog_cat = Cat_Blog.objects.all()[:15]
    else:
        category = get_object_or_404(Cat_Blog, cb_titre_slgify=bcat)
        if b_search:
            blog_art = Blog.objects.filter(b_publier=True, b_cat__cb_titre_slgify=bcat).filter(q).order_by('-b_publdate')
        else:
            blog_art = Blog.objects.filter(b_publier=True, b_cat__cb_titre_slgify=bcat).order_by('-b_publdate')
        page.blog_cat = Cat_Blog.objects.filter(cb_titre_slgify=bcat)[:15]
        page.retour = "blog_index"
    
    # Pagination
    paginator = Paginator(blog_art, 15)
    page_number = request.GET.get('page')
    page.blog_art = paginator.get_page(page_number)
    page.blog_art.nbpage = range(page.blog_art.paginator.num_pages)
    
    # Top 10 articles
    page.blog_top10 = Blog.objects.filter(b_publier=True).order_by('-b_reading')[:10]
    
    # SEO Metadata
    seo_helper = SEOMetadata(request)
    seo = seo_helper.get_listing_metadata(category)
    page.seo = seo
    page.seo_json = json.dumps(seo.get('schema', {})) if 'schema' in seo else '{}'
    
    # Configuration page traditionnelle
    page.p_adresse = reverse('blog_index')
    page.p_titre = category.cb_titre if category else "Les articles du Blog"
    page.p_contenu = ""
    page.p_right = f"Retrouvez tous les articles de la catégorie {category.cb_titre}" if category else "Retrouvez tous les articles de mon blog"
    page.p_description = strip_tags(page.p_right)
    page.p_mots_clefs = ""
    
    for cat in page.blog_cat.all():
        page.p_mots_clefs += cat.cb_titre + ', '
    
    # Fil d'Ariane (Breadcrumbs)
    breadcrumbs = [
        {'name': 'Accueil', 'url': reverse('core_index')},
        {'name': 'Blog', 'url': reverse('blog_index')},
    ]
    if category:
        breadcrumbs.append({
            'name': category.cb_titre,
            'url': reverse('blog_tag', args=[category.cb_titre_slgify])
        })
    page.breadcrumbs = breadcrumbs
    
    html = template.render({
        'page': page,
        'user': request.user,
    }, request)
    
    return HttpResponse(html)


def blog_play(request, bart):
    """Vue pour afficher un article de blog"""
    template = loader.get_template('read.html')
    page = gen_page_base()
    
    # Récupération de l'article avec optimisation des requêtes
    article = get_object_or_404(
        Blog.objects.prefetch_related('b_cat'),
        b_titre_slugify=bart,
        b_publier=True
    )
    
    # Incrémenter les lectures
    article.b_reading += 1
    article.save(update_fields=['b_reading'])
    
    # SEO Metadata
    seo_helper = SEOMetadata(request, article)
    seo = seo_helper.get_blog_metadata(article)
    page.seo = seo
    page.seo_json = json.dumps(seo.get('schema', {}))
    
    # Configuration page traditionnelle
    page.p_adresse = reverse('blog_play', args=[bart])
    page.p_titre = article.b_titre
    page.p_contenu = article.b_description
    page.p_description = strip_tags(article.b_description)
    page.p_right = article.b_right if article.b_right else "&nbsp;"
    page.blog_art = [article]
    page.c_card_mp = "True"
    
    # Mots clés
    page.p_mots_clefs = ""
    for cat in article.b_cat.all():
        page.p_mots_clefs += cat.cb_titre + ', '
    
    # Fil d'Ariane (Breadcrumbs)
    breadcrumbs = [
        {'name': 'Accueil', 'url': reverse('core_index')},
        {'name': 'Blog', 'url': reverse('blog_index')},
        {'name': article.b_titre, 'url': reverse('blog_play', args=[bart])}
    ]
    
    # Ajouter les catégories au breadcrumb si présent
    first_category = article.b_cat.first()
    if first_category:
        breadcrumbs.insert(2, {
            'name': first_category.cb_titre,
            'url': reverse('blog_tag', args=[first_category.cb_titre_slgify])
        })
    
    page.breadcrumbs = breadcrumbs
    
    html = template.render({
        'page': page,
        'user': request.user,
    }, request)
    
    return HttpResponse(html)


@csrf_exempt
def blog_create_article(request):
    """
    API Endpoint for creating and optionally publishing a new blog article.
    Expects POST request with form data (including multipart file uploads).
    """
    if request.method != 'POST':
        return HttpResponse("Method not allowed", status=405)

    # --- Authentification ---
    user = getattr(request, 'user', None) or request.user

    auth_header = request.headers.get('Authorization', '')
    bearer_token = None
    if auth_header.startswith('Bearer '):
        bearer_token = auth_header.split(' ')[1]

    # Vérifier le token Bearer
    token_valid = False
    token_user_id = None
    if bearer_token:
        try:
            payload = jwt.decode(bearer_token, settings.SECRET_KEY, algorithms=['HS256'])
            token_valid = True
            token_user_id = int(payload.get('sub', 0))
        except Exception:
            token_valid = False

    if token_valid:
        try:
            user = get_user_model().objects.get(pk=token_user_id, is_staff=True)
        except get_user_model().DoesNotExist:
            return HttpResponse("Unauthorized: Staff user not found.", status=401)
    elif not user.is_staff:
        return HttpResponse("Unauthorized: Staff privileges required.", status=401)

    try:
        # 1. Get form data
        content_type = request.headers.get('Content-Type', '')
        if content_type.startswith('application/json'):
            data = json.loads(request.body)
            b_titre = data.get('b_titre')
            b_description = data.get('b_description')
            b_contenu = data.get('b_contenu')
            b_right = data.get('b_right')
            b_cat_identifiers = data.get('b_cat', [])
        else:
            form_data = request.POST
            # Assume necessary fields: b_titre, b_description, b_contenu, b_cat (or related identifiers)
            b_titre = form_data.get('b_titre')
            b_description = form_data.get('b_description')
            b_contenu = form_data.get('b_contenu')
            b_right = form_data.get('b_right')
            b_cat_identifiers = form_data.get('b_cat', [])
        
        # Categories already handled above.
        
        # 2. Handle image upload (if present - multipart/form-data)
        uploaded_file = request.FILES.get('image_file')
        b_description_img_url = ''
        if uploaded_file:
            # Reuse UploadStorage logic from core/storage/backends.py
            from core.storage.backends import UploadStorage
            storage = UploadStorage()
            b_description_img_url = storage.upload(uploaded_file)
            # Note: Need to ensure storage.upload returns the URL/path correctly.

        # 3. Create Blog instance
        blog_instance = Blog.objects.create(
            b_titre=b_titre,
            b_description=b_description,
            b_contenu=b_contenu,
            b_right=b_right or '',
            b_description_img=b_description_img_url,
            b_publier=False  # Set to True to allow AI to publish immediately
        )

        # 4. Link categories
        if b_cat_identifiers:
            # Assuming b_cat_identifiers are slugified category names or IDs
            # For robustness, we'd query Cat_Blog objects based on identifiers
            # Simplified lookup:
            try:
                categories = Cat_Blog.objects.filter(cb_titre__in=b_cat_identifiers)
                blog_instance.b_cat.set(categories)
            except Cat_Blog.DoesNotExist:
                # Handle case where categories don't exist
                pass

        blog_instance.save()
        return HttpResponse(f"Article '{b_titre}' created and published successfully. ID: {blog_instance.pk}", status=201)

    except Exception as e:
        # Log error properly in a real app
        return HttpResponse(f"Error creating article: {str(e)}", status=400)



def _get_staff_user_from_token(request):
    """Retourne (user, error_response). user est staff si le token Bearer est valide."""
    user = getattr(request, 'user', None) or request.user
    auth_header = request.headers.get('Authorization', '')
    bearer_token = None
    if auth_header.startswith('Bearer '):
        bearer_token = auth_header.split(' ')[1]
    token_valid = False
    token_user_id = None
    if bearer_token:
        try:
            payload = jwt.decode(bearer_token, settings.SECRET_KEY, algorithms=['HS256'])
            token_valid = True
            token_user_id = int(payload.get('sub', 0))
        except Exception:
            token_valid = False
    if token_valid:
        try:
            user = get_user_model().objects.get(pk=token_user_id, is_staff=True)
        except get_user_model().DoesNotExist:
            return None, HttpResponse("Unauthorized: Staff user not found.", status=401)
    elif not user.is_staff:
        return None, HttpResponse("Unauthorized: Staff privileges required.", status=401)
    return user, None


def blog_list_articles(request):
    """Liste les articles publiés en JSON."""
    user, error = _get_staff_user_from_token(request)
    if error:
        return error
    articles = Blog.objects.filter(b_publier=True)
    cat_slug = request.GET.get('cat')
    if cat_slug:
        articles = articles.filter(b_cat__cb_titre_slgify=cat_slug)
    articles = articles.distinct().order_by('-b_publdate')[:50]
    data = [
        {
            'id': a.pk,
            'titre': a.b_titre,
            'publier': a.b_publier,
        }
        for a in articles
    ]
    return HttpResponse(json.dumps(data), content_type='application/json', status=200)


def blog_list_categories(request):
    """Liste les catégories du blog en JSON."""
    user, error = _get_staff_user_from_token(request)
    if error:
        return error
    categories = Cat_Blog.objects.all()[:100]
    data = [
        {
            'id': c.pk,
            'titre': c.cb_titre,
            'slug': c.cb_titre_slgify,
        }
        for c in categories
    ]
    return HttpResponse(json.dumps(data), content_type='application/json', status=200)


def blog_get_article(request, pk):
    """Récupère un article par id en JSON."""
    user, error = _get_staff_user_from_token(request)
    if error:
        return error
    try:
        article = Blog.objects.get(pk=pk)
    except Blog.DoesNotExist:
        return HttpResponse(json.dumps({'error': 'Article not found'}), content_type='application/json', status=404)
    data = {
        'id': article.pk,
        'titre': article.b_titre,
        'slug': article.b_titre_slugify,
        'description': article.b_description,
        'contenu': article.b_contenu,
        'b_right': article.b_right or '',
        'image': article.b_description_img,
        'publier': article.b_publier,
    }
    return HttpResponse(json.dumps(data), content_type='application/json', status=200)


@csrf_exempt
def blog_update_article(request, pk):
    """Met à jour un article (PATCH/PUT) via JSON ou form-data."""
    user, error = _get_staff_user_from_token(request)
    if error:
        return error
    if request.method in ('PATCH', 'PUT'):
        content_type = request.headers.get('Content-Type', '')
        if content_type.startswith('application/json'):
            data = json.loads(request.body)
        else:
            data = dict(request.POST)
        try:
            article = Blog.objects.get(pk=pk)
        except Blog.DoesNotExist:
            return HttpResponse(json.dumps({'error': 'Article not found'}), content_type='application/json', status=404)
        if 'b_titre' in data:
            article.b_titre = data.get('b_titre')
        if 'b_description' in data:
            article.b_description = data.get('b_description')
        if 'b_contenu' in data:
            article.b_contenu = data.get('b_contenu')
        if 'b_right' in data:
            article.b_right = data.get('b_right') or ''
        if 'b_description_img' in data:
            article.b_description_img = data.get('b_description_img') or ''
        if 'b_publier' in data:
            article.b_publier = bool(data.get('b_publier'))
        article.save()
        return HttpResponse(json.dumps({'status': 'updated', 'id': article.pk}), content_type='application/json', status=200)
    return HttpResponse("Method not allowed", status=405)


def redirect_old_category_url(request, bcat):
    """
    Redirection 301 permanente des anciennes URLs /category/ vers /cat/
    Utilisé pour corriger les problèmes d'indexation Google
    """
    return HttpResponsePermanentRedirect(reverse('blog_cat', args=[bcat]))


def redirect_tag_trailing_slash(request, bcat):
    """
    Redirection 301 pour normaliser les URLs de tags avec trailing slash
    """
    return HttpResponsePermanentRedirect(reverse('blog_tag', args=[bcat]))


def redirect_article_trailing_slash(request, bart):
    """
    Redirection 301 pour normaliser les URLs d'articles avec trailing slash
    """
    return HttpResponsePermanentRedirect(reverse('blog_play', args=[bart]))
