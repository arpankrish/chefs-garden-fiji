document.addEventListener('DOMContentLoaded', () => {
  const TRAY_STORAGE_KEY = 'cgf_inquiry_tray_v1';
  const WHATSAPP_NUMBER = '6792313512';

  // 1. Mobile Navigation Drawer
  const menuToggleBtn = document.getElementById('mobile-menu-toggle');
  const mobileDrawer = document.getElementById('mobile-nav-drawer');
  if (menuToggleBtn && mobileDrawer) {
    const closeMobileDrawer = () => {
      mobileDrawer.classList.remove('open');
      menuToggleBtn.setAttribute('aria-expanded', 'false');
    };
    menuToggleBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      const isOpen = mobileDrawer.classList.toggle('open');
      menuToggleBtn.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
    });
    mobileDrawer.querySelectorAll('a').forEach((link) => {
      link.addEventListener('click', closeMobileDrawer);
    });
    document.addEventListener('click', (e) => {
      if (
        mobileDrawer.classList.contains('open') &&
        !mobileDrawer.contains(e.target) &&
        !menuToggleBtn.contains(e.target)
      ) {
        closeMobileDrawer();
      }
    });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && mobileDrawer.classList.contains('open')) {
        closeMobileDrawer();
      }
    });
  }

  // 2. Instant Catalog Filtering, Pairing Chips & Sorting
  const filterPills = document.querySelectorAll('[data-filter-category]');
  const searchInput = document.getElementById('catalog-search-input');
  const availabilitySelect = document.getElementById('catalog-availability-select');
  const intensitySelect = document.getElementById('catalog-intensity-select');
  const sortSelect = document.getElementById('catalog-sort-select');
  const pairingChips = document.querySelectorAll('.pairing-chip');
  const catalogGrid = document.getElementById('catalog-grid');
  const cards = catalogGrid ? Array.from(catalogGrid.querySelectorAll('.variety-card')) : [];
  const emptyState = document.getElementById('catalog-empty-state');
  const visibleCountEl = document.getElementById('catalog-visible-count');
  const resetFiltersBtn = document.getElementById('reset-catalog-filters');

  let activeCategory = 'all';

  function syncPairingChipState() {
    if (!searchInput || !pairingChips.length) return;
    const q = searchInput.value.trim().toLowerCase();
    pairingChips.forEach((chip) => {
      const val = (chip.dataset.pairing || '').toLowerCase();
      chip.classList.toggle('active', Boolean(q && q === val));
    });
  }

  function sortCatalogCards() {
    if (!catalogGrid || !cards.length || !sortSelect) return;
    const mode = sortSelect.value || 'default';
    const sorted = [...cards].sort((a, b) => {
      if (mode === 'price-asc') {
        return parseFloat(a.dataset.pricePunnet || '0') - parseFloat(b.dataset.pricePunnet || '0');
      }
      if (mode === 'price-desc') {
        return parseFloat(b.dataset.pricePunnet || '0') - parseFloat(a.dataset.pricePunnet || '0');
      }
      if (mode === 'intensity-desc') {
        return parseInt(b.dataset.intensity || '0', 10) - parseInt(a.dataset.intensity || '0', 10);
      }
      if (mode === 'grow-asc') {
        return parseInt(a.dataset.growDays || '0', 10) - parseInt(b.dataset.growDays || '0', 10);
      }
      if (mode === 'shelf-desc') {
        return parseInt(b.dataset.shelfLife || '0', 10) - parseInt(a.dataset.shelfLife || '0', 10);
      }
      return parseInt(a.dataset.defaultOrder || '0', 10) - parseInt(b.dataset.defaultOrder || '0', 10);
    });
    sorted.forEach((card) => catalogGrid.appendChild(card));
  }

  function filterCatalog() {
    if (!cards.length) return;
    const query = (searchInput ? searchInput.value : '').toLowerCase().trim();
    const avail = availabilitySelect ? availabilitySelect.value : 'all';
    const intensity = intensitySelect ? intensitySelect.value : 'all';

    let visibleCount = 0;

    cards.forEach((card) => {
      const cardCat = card.dataset.category || '';
      const cardAvail = card.dataset.availability || '';
      const cardIntensity = card.dataset.intensity || '';
      const cardSearchText = (card.dataset.search || '').toLowerCase();

      const matchesCat = activeCategory === 'all' || cardCat === activeCategory;
      const matchesAvail = avail === 'all' || cardAvail === avail;
      const matchesIntensity = intensity === 'all' || cardIntensity === intensity;
      const matchesQuery = !query || cardSearchText.includes(query);

      if (matchesCat && matchesAvail && matchesIntensity && matchesQuery) {
        card.style.display = 'flex';
        visibleCount += 1;
      } else {
        card.style.display = 'none';
      }
    });

    if (visibleCountEl) {
      visibleCountEl.textContent = visibleCount;
    }
    if (emptyState) {
      emptyState.style.display = visibleCount === 0 ? 'block' : 'none';
    }
    syncPairingChipState();
  }

  filterPills.forEach((pill) => {
    pill.addEventListener('click', () => {
      filterPills.forEach((p) => p.classList.remove('active'));
      pill.classList.add('active');
      activeCategory = pill.dataset.filterCategory || 'all';
      filterCatalog();
    });
  });

  pairingChips.forEach((chip) => {
    chip.addEventListener('click', () => {
      if (!searchInput) return;
      const val = chip.dataset.pairing || '';
      if (searchInput.value.trim().toLowerCase() === val.toLowerCase()) {
        searchInput.value = '';
      } else {
        searchInput.value = val;
      }
      filterCatalog();
    });
  });

  if (searchInput) searchInput.addEventListener('input', filterCatalog);
  if (availabilitySelect) availabilitySelect.addEventListener('change', filterCatalog);
  if (intensitySelect) intensitySelect.addEventListener('change', filterCatalog);
  if (sortSelect) {
    sortSelect.addEventListener('change', () => {
      sortCatalogCards();
      filterCatalog();
    });
  }

  if (resetFiltersBtn) {
    resetFiltersBtn.addEventListener('click', () => {
      activeCategory = 'all';
      filterPills.forEach((p) => p.classList.toggle('active', p.dataset.filterCategory === 'all'));
      if (searchInput) searchInput.value = '';
      if (availabilitySelect) availabilitySelect.value = 'all';
      if (intensitySelect) intensitySelect.value = 'all';
      if (sortSelect) {
        sortSelect.value = 'default';
        sortCatalogCards();
      }
      filterCatalog();
    });
  }

  // 3. Persistent Interactive Chef's Inquiry Tray (localStorage)
  const trayItems = new Map();
  let trayPopulatedTextarea = false;

  try {
    const savedRaw = localStorage.getItem(TRAY_STORAGE_KEY);
    if (savedRaw) {
      const savedList = JSON.parse(savedRaw);
      if (Array.isArray(savedList)) {
        savedList.forEach((entry) => {
          if (entry && entry.slug && entry.name) {
            trayItems.set(entry.slug, {
              name: entry.name,
              punnetPrice: entry.punnetPrice || '0.00',
              trayPrice: entry.trayPrice || '24.00',
            });
          }
        });
      }
    }
  } catch (err) {
    // Ignore storage access errors in private browsing modes
  }

  const trayBar = document.getElementById('chef-tray-bar');
  const trayCountEl = document.getElementById('tray-count-badge');
  const trayNamesEl = document.getElementById('tray-names-preview');
  const traySubtotalEl = document.getElementById('tray-subtotal-preview');
  const trayClearBtn = document.getElementById('tray-clear-btn');
  const trayWhatsappBtn = document.getElementById('tray-whatsapp-btn');
  const inquiryTextarea = document.getElementById('id_selected_varieties_summary');
  const trayButtons = document.querySelectorAll('.js-toggle-tray');

  let currentModalItem = null;
  const modalTrayBtn = document.getElementById('modal-tray-btn');

  function persistTray() {
    try {
      const serialized = Array.from(trayItems.entries()).map(([slug, item]) => ({
        slug,
        name: item.name,
        punnetPrice: item.punnetPrice,
        trayPrice: item.trayPrice,
      }));
      localStorage.setItem(TRAY_STORAGE_KEY, JSON.stringify(serialized));
    } catch (err) {
      // Ignore storage quota/privacy errors
    }
  }

  function updateModalTrayButton() {
    if (!modalTrayBtn || !currentModalItem) return;
    if (trayItems.has(currentModalItem.slug)) {
      modalTrayBtn.textContent = '✓ In Inquiry Tray';
      modalTrayBtn.classList.remove('btn-emerald');
      modalTrayBtn.classList.add('btn-gold');
    } else {
      modalTrayBtn.textContent = '+ Inquiry Tray';
      modalTrayBtn.classList.add('btn-emerald');
      modalTrayBtn.classList.remove('btn-gold');
    }
  }

  function syncInquiryTray() {
    const count = trayItems.size;
    if (trayCountEl) trayCountEl.textContent = count;

    const entries = Array.from(trayItems.values());
    const names = entries.map((item) => item.name);
    const punnetSubtotal = entries.reduce((sum, item) => sum + (parseFloat(item.punnetPrice) || 0), 0);

    if (trayNamesEl) {
      trayNamesEl.textContent = names.slice(0, 3).join(', ') + (names.length > 3 ? ` +${names.length - 3} more` : '');
    }
    if (traySubtotalEl) {
      traySubtotalEl.textContent = `$${punnetSubtotal.toFixed(2)} FJD (1 punnet ea.)`;
    }

    if (trayBar) {
      trayBar.classList.toggle('visible', count > 0);
      document.body.classList.toggle('has-tray-bar', count > 0);
    }

    if (trayWhatsappBtn) {
      const waLines = entries.map((item) => `• ${item.name} ($${item.punnetPrice} FJD punnet / $${item.trayPrice} FJD tray)`);
      const waMsg = `Bula Chefs Garden Fiji! I would like to inquire about wholesale supply for:\n${waLines.join('\n')}`;
      trayWhatsappBtn.href = `https://wa.me/${WHATSAPP_NUMBER}?text=${encodeURIComponent(waMsg)}`;
    }

    if (inquiryTextarea) {
      if (count > 0) {
        const lines = entries.map(
          (item) => `• ${item.name} — Punnet ($${item.punnetPrice} FJD) / Live 10x10" Tray ($${item.trayPrice} FJD)`
        );
        inquiryTextarea.value = lines.join('\n');
        trayPopulatedTextarea = true;
      } else if (trayPopulatedTextarea) {
        inquiryTextarea.value = '';
        trayPopulatedTextarea = false;
      }
    }

    trayButtons.forEach((btn) => {
      const slug = btn.dataset.slug;
      if (trayItems.has(slug)) {
        btn.textContent = '✓ In Inquiry Tray';
        btn.classList.remove('btn-emerald');
        btn.classList.add('btn-gold');
      } else {
        btn.textContent = '+ Inquiry Tray';
        btn.classList.add('btn-emerald');
        btn.classList.remove('btn-gold');
      }
    });

    updateModalTrayButton();
    persistTray();
  }

  function toggleTrayItem(slug, name, punnetPrice, trayPrice) {
    if (!slug) return;
    if (trayItems.has(slug)) {
      trayItems.delete(slug);
    } else {
      trayItems.set(slug, {
        name: name || slug,
        punnetPrice: punnetPrice || '0.00',
        trayPrice: trayPrice || '24.00',
      });
    }
    syncInquiryTray();
  }

  trayButtons.forEach((btn) => {
    btn.addEventListener('click', () => {
      toggleTrayItem(btn.dataset.slug, btn.dataset.name, btn.dataset.punnet, btn.dataset.tray);
    });
  });

  if (trayClearBtn) {
    trayClearBtn.addEventListener('click', () => {
      trayItems.clear();
      if (inquiryTextarea) inquiryTextarea.value = '';
      trayPopulatedTextarea = false;
      syncInquiryTray();
    });
  }

  // Initial sync from localStorage on page load
  syncInquiryTray();

  // 4. Send Inquiry Form Directly via WhatsApp
  const whatsappInquiryBtn = document.getElementById('btn-whatsapp-inquiry');
  if (whatsappInquiryBtn) {
    whatsappInquiryBtn.addEventListener('click', () => {
      const getVal = (id) => {
        const el = document.getElementById(id);
        return el ? el.value.trim() : '';
      };
      const getSelectText = (id) => {
        const el = document.getElementById(id);
        if (!el || !el.options || el.selectedIndex < 0) return '';
        return el.options[el.selectedIndex].text;
      };

      const chef = getVal('id_chef_name') || 'Chef';
      const role = getVal('id_role_title');
      const est = getVal('id_establishment_name') || 'Our Kitchen';
      const region = getSelectText('id_region');
      const program = getSelectText('id_inquiry_type');
      const varieties = getVal('id_selected_varieties_summary') || 'Signature Tasting Selection';
      const volume = getVal('id_estimated_weekly_volume');
      const days = getVal('id_preferred_delivery_days');
      const notes = getVal('id_culinary_notes');

      const parts = [
        `Bula Chefs Garden Fiji!`,
        `From: ${chef}${role ? ` (${role})` : ''} — ${est}`,
        region ? `Region: ${region}` : '',
        program ? `Program: ${program}` : '',
        `Varieties:\n${varieties}`,
        volume ? `Weekly Volume: ${volume}` : '',
        days ? `Delivery Days: ${days}` : '',
        notes ? `Notes: ${notes}` : '',
      ].filter(Boolean);

      window.open(`https://wa.me/${WHATSAPP_NUMBER}?text=${encodeURIComponent(parts.join('\n'))}`, '_blank', 'noopener');
    });
  }

  // 5. Quick Culinary Spec Sheet Modal
  const modalBackdrop = document.getElementById('spec-modal-backdrop');
  const modalCloseBtn = document.getElementById('spec-modal-close');
  const specTriggers = document.querySelectorAll('.js-open-spec-modal');

  function closeSpecModal() {
    if (!modalBackdrop) return;
    modalBackdrop.classList.remove('open');
    document.body.style.overflow = '';
  }

  specTriggers.forEach((trigger) => {
    trigger.addEventListener('click', () => {
      if (!modalBackdrop) return;
      document.getElementById('modal-img').src = trigger.dataset.image || '';
      document.getElementById('modal-category').textContent = trigger.dataset.categoryName || '';
      document.getElementById('modal-name').textContent = trigger.dataset.name || '';
      document.getElementById('modal-latin').textContent = trigger.dataset.latin || '';
      document.getElementById('modal-description').textContent = trigger.dataset.description || '';
      document.getElementById('modal-flavor').textContent = trigger.dataset.flavor || '';
      document.getElementById('modal-texture').textContent = trigger.dataset.texture || '';
      document.getElementById('modal-pairings').textContent = trigger.dataset.pairings || '';
      document.getElementById('modal-tip').textContent = trigger.dataset.tip || '';
      document.getElementById('modal-harvest').textContent = `${trigger.dataset.growDays} Days Grow Cycle — ${trigger.dataset.leadTime}`;
      document.getElementById('modal-nutrition').textContent = trigger.dataset.nutrition || '';
      document.getElementById('modal-storage').textContent = `${trigger.dataset.storage} (Shelf life: ~${trigger.dataset.shelfLife} days)`;
      document.getElementById('modal-punnet-price').textContent = `$${trigger.dataset.punnetPrice} FJD (${trigger.dataset.punnetWeight})`;
      document.getElementById('modal-tray-price').textContent = `$${trigger.dataset.trayPrice} FJD (${trigger.dataset.trayLabel})`;
      document.getElementById('modal-detail-link').href = trigger.dataset.detailUrl || '#';

      currentModalItem = {
        slug: trigger.dataset.slug || '',
        name: trigger.dataset.name || '',
        punnetPrice: trigger.dataset.punnetPrice || '0.00',
        trayPrice: trigger.dataset.trayPrice || '24.00',
      };
      updateModalTrayButton();

      modalBackdrop.classList.add('open');
      const modalCard = modalBackdrop.querySelector('.modal-card');
      if (modalCard) modalCard.scrollTop = 0;
      document.body.style.overflow = 'hidden';
    });
  });

  if (modalTrayBtn) {
    modalTrayBtn.addEventListener('click', () => {
      if (!currentModalItem) return;
      toggleTrayItem(
        currentModalItem.slug,
        currentModalItem.name,
        currentModalItem.punnetPrice,
        currentModalItem.trayPrice
      );
    });
  }

  if (modalCloseBtn && modalBackdrop) {
    modalCloseBtn.addEventListener('click', closeSpecModal);
    modalBackdrop.addEventListener('click', (e) => {
      if (e.target === modalBackdrop) closeSpecModal();
    });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && modalBackdrop.classList.contains('open')) {
        closeSpecModal();
      }
    });
  }

  // 6. Interactive Detail Gallery Thumbnail Switcher
  const mainDetailImg = document.getElementById('detail-main-image');
  const mainDetailCaption = document.getElementById('detail-image-caption');
  const galleryThumbBtns = document.querySelectorAll('.gallery-thumb-btn');
  if (mainDetailImg && galleryThumbBtns.length) {
    galleryThumbBtns.forEach((btn) => {
      btn.addEventListener('click', () => {
        if (btn.dataset.src) mainDetailImg.src = btn.dataset.src;
        if (mainDetailCaption && btn.dataset.caption) {
          mainDetailCaption.textContent = btn.dataset.caption;
        }
        galleryThumbBtns.forEach((b) => b.classList.remove('active'));
        btn.classList.add('active');
      });
    });
  }

  // 7. Live Image Upload Preview in Studio Form
  const fileInput = document.querySelector('input[type="file"][name="primary_image"]');
  const previewImg = document.getElementById('live-upload-preview');
  if (fileInput && previewImg) {
    fileInput.addEventListener('change', (e) => {
      const file = e.target.files[0];
      if (file) {
        const reader = new FileReader();
        reader.onload = (ev) => {
          previewImg.src = ev.target.result;
          previewImg.style.display = 'block';
        };
        reader.readAsDataURL(file);
      }
    });
  }

  // 8. Subtle Scroll Reveal Animation
  const revealEls = document.querySelectorAll('.reveal-on-scroll');
  if (revealEls.length && 'IntersectionObserver' in window) {
    document.body.classList.add('reveal-ready');
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add('is-visible');
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.08, rootMargin: '0px 0px -20px 0px' }
    );
    revealEls.forEach((el) => observer.observe(el));
  }

  // 9. Google Ads & GA4 Lead Conversion Tracking
  function trackGtagEvent(name, params) {
    if (typeof window.gtag === 'function') {
      window.gtag('event', name, params);
    }
  }

  const pageParams = new URLSearchParams(window.location.search);
  if (pageParams.get('inquiry_sent') === '1') {
    trackGtagEvent('generate_lead', {
      event_category: 'wholesale_inquiry',
      event_label: 'Wholesale Form Submit',
      value: 1,
      currency: 'FJD',
    });
    trackGtagEvent('form_submit', { form_id: 'wholesale-inquiry' });
    pageParams.delete('inquiry_sent');
    const cleanedQuery = pageParams.toString();
    const nextUrl = `${window.location.pathname}${cleanedQuery ? '?' + cleanedQuery : ''}${window.location.hash}`;
    window.history.replaceState({}, '', nextUrl);
  }

  document.addEventListener('click', (e) => {
    const waLink = e.target.closest('a[href*="wa.me/6792313512"], #btn-whatsapp-inquiry');
    if (waLink) {
      trackGtagEvent('whatsapp_click', {
        event_category: 'lead',
        event_label: 'WhatsApp Chef Desk',
      });
      trackGtagEvent('generate_lead', { method: 'whatsapp' });
    }
  });
});
