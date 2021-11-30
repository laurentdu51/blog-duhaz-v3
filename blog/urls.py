from django.urls import path, re_path
from django.views.generic import RedirectView, TemplateView

from blog import views

urlpatterns = [

	path('', views.blog_index, {'bcat': "all",}, name='blog_index'),
	#re_path(r'whois/(?P<dom>[a-zA-Z0-9_.,-]+)/$', views.t_ndd_whois, name='t_ndd_whois_with_dom'),
]
