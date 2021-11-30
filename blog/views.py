from django.shortcuts import render
from django.template import loader
from django.urls import reverse
from django.http import HttpResponse, HttpResponseRedirect
from django.contrib import messages


from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

#from blog.forms import *
from core.views import gen_page_base, gen_page_sys
from blog.models import *

def blog_index(request, bcat):

	template = loader.get_template('page.html')
	page = gen_page_base()
	page.p_adresse = reverse('blog_index')
	page.p_titre = "Bienvenus"
	page.p_contenu = ""
	page.p_right = ""

	page.blog_art = Blog.objects.filter( b_publier = True)[:15]

	html = template.render({
		'page': page,
		'user': request.user,
		}, request)
		
	return HttpResponse(html)