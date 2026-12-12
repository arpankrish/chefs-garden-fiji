import json
from xml.sax.saxutils import escape as xml_escape

from django.contrib import messages
from django.contrib.auth.decorators import user_passes_test
from django.db.models import Case, IntegerField, Q, Value, When
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from .forms import MicrogreenStudioForm, WholesaleInquiryForm
from .models import Category, Microgreen, WholesaleInquiry

CANONICAL_BASE = 'https://www.chefsgardenfiji.com'

AVAILABILITY_SCHEMA_MAP = {
    Microgreen.Availability.AVAILABLE: 'https://schema.org/InStock',
    Microgreen.Availability.LIMITED: 'https://schema.org/InStock',
    Microgreen.Availability.GROW_TO_ORDER: 'https://schema.org/PreOrder',
    Microgreen.Availability.SEASONAL: 'https://schema.org/OutOfStock',
    Microgreen.Availability.UNAVAILABLE: 'https://schema.org/OutOfStock',
}

HOME_FAQS = [
    {
        'question': 'Where can I buy fresh microgreens in Fiji?',
        'answer': (
            'Chefs Garden Fiji grows gourmet culinary microgreens daily in Nadi and supplies executive chefs, '
            'island resorts, restaurants, cafes, and superyachts across Fiji. Place orders directly on WhatsApp '
            'at +679 231 3512 or via the wholesale inquiry form on our website.'
        ),
    },
    {
        'question': 'Which microgreen varieties are currently available in Fiji?',
        'answer': (
            'Currently ready for daily dawn harvest in 90g chef punnets and live 10×10" trays are Green Micro '
            'Radish, Speckled Pea Tendrils, and Wasabi Mustard Greens. Seasonal batches also include Red Garnet '
            'Amaranth, Black Oil Sunflower Shoots, and Fijian Citrus Micro Coriander.'
        ),
    },
    {
        'question': 'Do you deliver microgreens to Denarau, Mamanuca & Yasawa resorts, Coral Coast, and Suva?',
        'answer': (
            'Yes. We harvest at 5:00 AM daily and run same-day chilled dispatch to Nadi, Port Denarau resorts and '
            'island boat transfers (Mamanucas & Yasawas), the Coral Coast, and scheduled cold-chain routes to Suva '
            'and Pacific Harbour.'
        ),
    },
    {
        'question': 'What packaging sizes and wholesale prices (FJD) are available?',
        'answer': (
            'We offer 90g sealed chef clam-shell punnets (from $12.00 FJD) and living uncut 10×10" chef trays '
            '(from $23.00 FJD) so kitchen brigades can snip fresh greens right at the pass.'
        ),
    },
    {
        'question': 'How long do dawn-harvested microgreens stay fresh in cold storage?',
        'answer': (
            'When stored unwashed in their ventilated chef punnets with bottom moisture pads at 2°C–4°C, our '
            'microgreens hold crisp texture and peak flavor for 8 to 11 days.'
        ),
    },
]


def _safe_json_ld(data):
    """Serialize JSON-LD safely for inline HTML <script> tags."""
    return json.dumps(data, ensure_ascii=False).replace('</', '<\\/')


def _canonical_media_url(path_or_url):
    if not path_or_url:
        return f"{CANONICAL_BASE}/media/site/hero-microgreens.jpg"
    if path_or_url.startswith('http'):
        return path_or_url
    return f"{CANONICAL_BASE}{path_or_url}"


def _microgreen_offers_schema(item):
    """Build schema.org Offer entries for a Microgreen punnet and live 10x10 tray."""
    availability = AVAILABILITY_SCHEMA_MAP.get(
        item.availability_status, 'https://schema.org/OutOfStock'
    )
    url = f"{CANONICAL_BASE}/variety/{item.slug}/"
    offers = [
        {
            '@type': 'Offer',
            'name': item.punnet_weight_grams,
            'priceCurrency': 'FJD',
            'price': f"{item.price_punnet_fjd:.2f}",
            'availability': availability,
            'url': url,
        }
    ]
    if item.price_tray_fjd is not None:
        offers.append({
            '@type': 'Offer',
            'name': item.tray_size_label or 'Live 10x10" Chef Tray',
            'priceCurrency': 'FJD',
            'price': f"{item.price_tray_fjd:.2f}",
            'availability': availability,
            'url': url,
        })
    return offers


def is_staff_user(user):
    return user.is_authenticated and user.is_staff


def order_by_availability(queryset):
    """Place currently available varieties first and temporarily unavailable ones at the bottom."""
    return queryset.annotate(
        availability_rank=Case(
            When(availability_status=Microgreen.Availability.AVAILABLE, then=Value(0)),
            When(availability_status=Microgreen.Availability.LIMITED, then=Value(1)),
            When(availability_status=Microgreen.Availability.GROW_TO_ORDER, then=Value(2)),
            When(availability_status=Microgreen.Availability.SEASONAL, then=Value(3)),
            When(availability_status=Microgreen.Availability.UNAVAILABLE, then=Value(4)),
            default=Value(5),
            output_field=IntegerField(),
        )
    ).order_by('availability_rank', 'display_order', '-is_featured', 'name')


def home_view(request):
    categories = Category.objects.all()
    varieties = order_by_availability(
        Microgreen.objects.filter(is_active=True).select_related('category').prefetch_related('gallery_images')
    )

    # Optional server-side filtering if query params are passed
    selected_category = request.GET.get('category', '').strip()
    selected_availability = request.GET.get('availability', '').strip()
    search_query = request.GET.get('q', '').strip()

    if selected_category:
        varieties = varieties.filter(category__slug=selected_category)
    if selected_availability:
        varieties = varieties.filter(availability_status=selected_availability)
    if search_query:
        varieties = varieties.filter(
            Q(name__icontains=search_query) |
            Q(scientific_name__icontains=search_query) |
            Q(tagline__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(flavor_profile__icontains=search_query) |
            Q(culinary_pairings__icontains=search_query)
        )

    featured_varieties = order_by_availability(
        Microgreen.objects.filter(
            is_active=True,
            is_featured=True,
            availability_status=Microgreen.Availability.AVAILABLE,
        ).select_related('category')
    )[:4]

    if request.method == 'POST':
        inquiry_form = WholesaleInquiryForm(request.POST)
        if inquiry_form.is_valid():
            inquiry = inquiry_form.save()
            messages.success(
                request,
                f"Vinaka vakalevu, {inquiry.chef_name}! Your wholesale inquiry for {inquiry.establishment_name} has been received. Our Head Grower will contact you on WhatsApp/Email within 4 hours."
            )
            return redirect('/?inquiry_sent=1#wholesale-inquiry')
        else:
            messages.error(
                request,
                "Please check the highlighted fields in your wholesale inquiry form below."
            )
    else:
        initial_variety = request.GET.get('variety', '')
        initial_data = {}
        if initial_variety:
            initial_data['selected_varieties_summary'] = f"• {initial_variety} (90g Punnet / Live Tray)"
        inquiry_form = WholesaleInquiryForm(initial=initial_data)

    all_active = list(
        order_by_availability(
            Microgreen.objects.filter(is_active=True).select_related('category')
        )
    )
    home_graph = {
        '@context': 'https://schema.org',
        '@graph': [
            {
                '@type': 'LocalBusiness',
                '@id': f"{CANONICAL_BASE}/#business",
                'name': 'Chefs Garden Fiji',
                'description': (
                    'Fiji wholesale culinary microgreens grower in Nadi supplying dawn-harvested '
                    '90g chef punnets and live 10x10" trays across Fiji.'
                ),
                'url': f"{CANONICAL_BASE}/",
                'telephone': '+679-231-3512',
                'email': 'orders@chefsgardenfiji.com',
                'logo': f"{CANONICAL_BASE}/static/images/logo-512x512.png",
                'image': f"{CANONICAL_BASE}/media/site/hero-microgreens.jpg",
                'priceRange': 'FJD $12–$29',
                'address': {
                    '@type': 'PostalAddress',
                    'addressLocality': 'Nadi',
                    'addressRegion': 'Western Division',
                    'addressCountry': 'FJ',
                },
                'areaServed': [
                    'Nadi',
                    'Port Denarau',
                    'Mamanuca Islands',
                    'Yasawa Islands',
                    'Coral Coast',
                    'Suva',
                    'Fiji',
                ],
                'openingHoursSpecification': [
                    {
                        '@type': 'OpeningHoursSpecification',
                        'dayOfWeek': [
                            'Monday', 'Tuesday', 'Wednesday', 'Thursday',
                            'Friday', 'Saturday', 'Sunday',
                        ],
                        'opens': '05:00',
                        'closes': '17:00',
                    }
                ],
            },
            {
                '@type': 'WebSite',
                '@id': f"{CANONICAL_BASE}/#website",
                'url': f"{CANONICAL_BASE}/",
                'name': 'Chefs Garden Fiji',
                'publisher': {'@id': f"{CANONICAL_BASE}/#business"},
                'potentialAction': {
                    '@type': 'SearchAction',
                    'target': f"{CANONICAL_BASE}/?q={{search_term_string}}",
                    'query-input': 'required name=search_term_string',
                },
            },
            {
                '@type': 'ItemList',
                'name': 'Fiji Culinary Microgreens Catalog',
                'itemListElement': [
                    {
                        '@type': 'ListItem',
                        'position': idx,
                        'name': m.name,
                        'url': f"{CANONICAL_BASE}/variety/{m.slug}/",
                    }
                    for idx, m in enumerate(all_active, start=1)
                ],
            },
            {
                '@type': 'FAQPage',
                'mainEntity': [
                    {
                        '@type': 'Question',
                        'name': faq['question'],
                        'acceptedAnswer': {
                            '@type': 'Answer',
                            'text': faq['answer'],
                        },
                    }
                    for faq in HOME_FAQS
                ],
            },
        ],
    }

    context = {
        'categories': categories,
        'varieties': varieties,
        'featured_varieties': featured_varieties,
        'total_varieties_count': len(all_active),
        'selected_category': selected_category,
        'selected_availability': selected_availability,
        'search_query': search_query,
        'inquiry_form': inquiry_form,
        'availability_choices': Microgreen.Availability.choices,
        'faqs': HOME_FAQS,
        'structured_data_json': _safe_json_ld(home_graph),
    }
    return render(request, 'catalog/home.html', context)


def variety_detail_view(request, slug):
    variety = get_object_or_404(
        Microgreen.objects.select_related('category').prefetch_related('gallery_images'),
        slug=slug
    )
    related_varieties = order_by_availability(
        Microgreen.objects.filter(
            is_active=True
        ).exclude(pk=variety.pk).select_related('category')
    )[:3]

    variety_url = f"{CANONICAL_BASE}/variety/{variety.slug}/"
    image_url = _canonical_media_url(
        variety.primary_image.url if variety.primary_image else None
    )
    product_schema = {
        '@type': 'Product',
        'name': variety.name,
        'description': variety.tagline or variety.description,
        'sku': variety.slug,
        'image': [image_url],
        'brand': {'@type': 'Brand', 'name': 'Chefs Garden Fiji'},
        'offers': _microgreen_offers_schema(variety),
        'url': variety_url,
    }
    if variety.scientific_name:
        product_schema['alternateName'] = variety.scientific_name
    if variety.category:
        product_schema['category'] = variety.category.name

    detail_graph = {
        '@context': 'https://schema.org',
        '@graph': [
            {
                '@type': 'BreadcrumbList',
                'itemListElement': [
                    {
                        '@type': 'ListItem',
                        'position': 1,
                        'name': 'Home',
                        'item': f"{CANONICAL_BASE}/",
                    },
                    {
                        '@type': 'ListItem',
                        'position': 2,
                        'name': variety.name,
                        'item': variety_url,
                    },
                ],
            },
            product_schema,
        ],
    }

    context = {
        'variety': variety,
        'related_varieties': related_varieties,
        'canonical_image_url': image_url,
        'structured_data_json': _safe_json_ld(detail_graph),
    }
    return render(request, 'catalog/variety_detail.html', context)


def rate_card_view(request):
    categories = Category.objects.all()
    varieties = order_by_availability(
        Microgreen.objects.filter(is_active=True).select_related('category')
    )
    rate_card_graph = {
        '@context': 'https://schema.org',
        '@graph': [
            {
                '@type': 'BreadcrumbList',
                'itemListElement': [
                    {
                        '@type': 'ListItem',
                        'position': 1,
                        'name': 'Home',
                        'item': f"{CANONICAL_BASE}/",
                    },
                    {
                        '@type': 'ListItem',
                        'position': 2,
                        'name': 'Wholesale Rate Card',
                        'item': f"{CANONICAL_BASE}/rate-card/",
                    },
                ],
            },
            {
                '@type': 'OfferCatalog',
                'name': 'Chefs Garden Fiji Wholesale Microgreens Rate Card (FJD)',
                'url': f"{CANONICAL_BASE}/rate-card/",
                'itemListElement': [
                    {
                        '@type': 'Offer',
                        'itemOffered': {
                            '@type': 'Product',
                            'name': item.name,
                            'url': f"{CANONICAL_BASE}/variety/{item.slug}/",
                        },
                        'priceCurrency': 'FJD',
                        'price': f"{item.price_punnet_fjd:.2f}",
                        'availability': AVAILABILITY_SCHEMA_MAP.get(
                            item.availability_status, 'https://schema.org/OutOfStock'
                        ),
                    }
                    for item in varieties
                ],
            },
        ],
    }
    context = {
        'categories': categories,
        'varieties': varieties,
        'total_varieties_count': varieties.count(),
        'structured_data_json': _safe_json_ld(rate_card_graph),
    }
    return render(request, 'catalog/rate_card.html', context)


def robots_txt_view(request):
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /admin/",
        "Disallow: /manage/",
        "",
        f"Sitemap: {CANONICAL_BASE}/sitemap.xml",
    ]
    response = HttpResponse("\n".join(lines) + "\n", content_type='text/plain; charset=utf-8')
    response['Cache-Control'] = 'public, max-age=86400'
    return response


def sitemap_xml_view(request):
    varieties = order_by_availability(
        Microgreen.objects.filter(is_active=True).select_related('category')
    )
    url_blocks = [
        (
            f"  <url>\n"
            f"    <loc>{CANONICAL_BASE}/</loc>\n"
            f"    <changefreq>daily</changefreq>\n"
            f"    <priority>1.0</priority>\n"
            f"    <image:image>\n"
            f"      <image:loc>{CANONICAL_BASE}/media/site/hero-microgreens.jpg</image:loc>\n"
            f"      <image:title>{xml_escape('Chefs Garden Fiji — Fresh Culinary Microgreens')}</image:title>\n"
            f"    </image:image>\n"
            f"  </url>"
        ),
        (
            f"  <url>\n"
            f"    <loc>{CANONICAL_BASE}/rate-card/</loc>\n"
            f"    <changefreq>weekly</changefreq>\n"
            f"    <priority>0.9</priority>\n"
            f"  </url>"
        ),
    ]
    for item in varieties:
        loc = f"{CANONICAL_BASE}/variety/{xml_escape(item.slug)}/"
        lastmod = item.updated_at.strftime('%Y-%m-%d') if item.updated_at else ''
        image_url = _canonical_media_url(item.primary_image.url if item.primary_image else None)
        parts = [
            "  <url>",
            f"    <loc>{loc}</loc>",
        ]
        if lastmod:
            parts.append(f"    <lastmod>{lastmod}</lastmod>")
        parts.extend([
            "    <changefreq>weekly</changefreq>",
            "    <priority>0.8</priority>",
            "    <image:image>",
            f"      <image:loc>{xml_escape(image_url)}</image:loc>",
            f"      <image:title>{xml_escape(item.name)} — Chefs Garden Fiji</image:title>",
            "    </image:image>",
            "  </url>",
        ])
        url_blocks.append("\n".join(parts))

    xml_body = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"\n'
        '        xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n'
        + "\n".join(url_blocks)
        + "\n</urlset>\n"
    )
    response = HttpResponse(xml_body, content_type='application/xml; charset=utf-8')
    response['Cache-Control'] = 'public, max-age=3600'
    return response


@user_passes_test(is_staff_user, login_url='/admin/login/')
def studio_dashboard_view(request):
    varieties = order_by_availability(Microgreen.objects.select_related('category').all())
    categories = Category.objects.all()
    inquiries = WholesaleInquiry.objects.all()[:25]
    form = MicrogreenStudioForm()

    context = {
        'varieties': varieties,
        'categories': categories,
        'inquiries': inquiries,
        'form': form,
        'active_count': varieties.filter(is_active=True).count(),
        'featured_count': varieties.filter(is_featured=True).count(),
        'new_inquiries_count': WholesaleInquiry.objects.filter(status=WholesaleInquiry.Status.NEW).count(),
    }
    return render(request, 'catalog/studio_dashboard.html', context)


@user_passes_test(is_staff_user, login_url='/admin/login/')
def studio_create_view(request):
    if request.method == 'POST':
        form = MicrogreenStudioForm(request.POST, request.FILES)
        if form.is_valid():
            variety = form.save()
            messages.success(
                request,
                f"Added '{variety.name}' to the Chefs Garden Fiji catalog!"
            )
            return redirect('catalog:studio_dashboard')
    else:
        form = MicrogreenStudioForm()

    return render(request, 'catalog/studio_form.html', {
        'form': form,
        'is_edit': False,
    })


@user_passes_test(is_staff_user, login_url='/admin/login/')
def studio_edit_view(request, slug):
    variety = get_object_or_404(Microgreen, slug=slug)
    if request.method == 'POST':
        form = MicrogreenStudioForm(request.POST, request.FILES, instance=variety)
        if form.is_valid():
            variety = form.save()
            messages.success(
                request,
                f"Updated '{variety.name}' successfully!"
            )
            return redirect('catalog:studio_dashboard')
    else:
        form = MicrogreenStudioForm(instance=variety)

    return render(request, 'catalog/studio_form.html', {
        'form': form,
        'variety': variety,
        'is_edit': True,
    })


@user_passes_test(is_staff_user, login_url='/admin/login/')
def studio_delete_view(request, slug):
    variety = get_object_or_404(Microgreen, slug=slug)
    if request.method == 'POST':
        name = variety.name
        variety.delete()
        messages.success(request, f"Removed '{name}' from the catalog.")
    return redirect('catalog:studio_dashboard')


@user_passes_test(is_staff_user, login_url='/admin/login/')
def studio_inquiry_status_view(request, pk):
    inquiry = get_object_or_404(WholesaleInquiry, pk=pk)
    if request.method == 'POST':
        new_status = request.POST.get('status')
        if new_status in dict(WholesaleInquiry.Status.choices):
            inquiry.status = new_status
            inquiry.save(update_fields=['status'])
            messages.success(
                request,
                f"Updated status for {inquiry.establishment_name} to '{inquiry.get_status_display()}'."
            )
    return redirect('catalog:studio_dashboard')
