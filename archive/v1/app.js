(() => {
  'use strict';

  const form = document.querySelector('[data-editor]');
  const frame = document.querySelector('[data-flyer-frame]');
  const stage = document.querySelector('[data-preview-stage]');
  const eventSelect = document.querySelector('[data-event-select]');
  const artworkGrid = document.querySelector('[data-artwork-grid]');
  const layoutGrid = document.querySelector('[data-layout-grid]');
  const inspirationGrid = document.querySelector('[data-inspiration-grid]');
  const scheduleList = document.querySelector('[data-schedule-list]');
  const toast = document.querySelector('[data-toast]');
  const storageKey = 'rhtcc-flyer-studio-v1';
  const catalog = window.flyerStudioCatalog;

  const formats = {
    portrait: { width: 1080, height: 1440, label: 'Flyer' },
    instagram: { width: 1080, height: 1350, label: 'Instagram' },
    story: { width: 1080, height: 1920, label: 'Story' },
    landscape: { width: 1200, height: 630, label: 'Social' },
  };

  const themes = catalog.themes;
  const artworks = catalog.artworks;
  const layouts = catalog.layouts;
  const inspirations = catalog.inspirations;

  const defaults = {
    eventId: '',
    template: 'festival',
    layout: 'hero-top',
    format: 'portrait',
    theme: 'maroon',
    title: 'Ganesh Chaturthi',
    subtitle: 'Sri Ganesha Puja & Celebration',
    date: '2026-09-14',
    eyebrow: 'Auspicious celebration',
    description: 'Join us with family and friends for divine blessings, worship and maha prasad.',
    notice: 'Temple will remain closed',
    artwork: 'ganesha',
    artworkData: '',
    inspirationIds: [],
    imagePosition: '50',
    showLogo: true,
    banner: 'All are welcome',
    qrUrl: '',
    qrLabel: 'Scan for details',
    venue: '18210 Redmond Way, Suite 3 · Redmond, WA 98052',
    sponsorLabel: '',
    sponsors: '',
    blessing: 'Ganapati Bappa Morya',
    aiModel: 'gpt-image-2.5-flare',
    aiStyle: 'traditional',
    aiSubject: 'Lord Ganesha with marigolds and diyas',
    aiGuidance: 'Warm maroon and gold palette with calm negative space for event details',
    schedule: [
      { time: '6:00 PM', label: 'Sri Ganesha Puja' },
      { time: '7:30 PM', label: 'Aarti' },
      { time: '7:45 PM', label: 'Maha Prasad' },
    ],
  };

  let state = loadDraft();
  let logoData = '';
  let renderTimer;
  let saveTimer;
  let toastTimer;

  function escapeXml(value = '') {
    return String(value)
      .replaceAll('&', '&amp;')
      .replaceAll('<', '&lt;')
      .replaceAll('>', '&gt;')
      .replaceAll('"', '&quot;')
      .replaceAll("'", '&apos;');
  }

  function loadDraft() {
    try {
      const draft = JSON.parse(localStorage.getItem(storageKey));
      return {
        ...defaults,
        ...draft,
        schedule: Array.isArray(draft?.schedule) ? draft.schedule : defaults.schedule,
        layout: layouts.some((layout) => layout.id === draft?.layout) ? draft.layout : defaults.layout,
        inspirationIds: Array.isArray(draft?.inspirationIds)
          ? draft.inspirationIds.filter((id) => inspirations.some((item) => item.id === id)).slice(0, 3)
          : [],
      };
    } catch {
      return structuredClone(defaults);
    }
  }

  function showToast(message) {
    clearTimeout(toastTimer);
    toast.textContent = message;
    toast.classList.add('visible');
    toastTimer = setTimeout(() => toast.classList.remove('visible'), 2800);
  }

  function formatDate(value) {
    if (!value) return 'DATE TO BE ANNOUNCED';
    const date = new Date(`${value}T12:00:00`);
    if (Number.isNaN(date.getTime())) return value;
    return date.toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' });
  }

  function slugify(value) {
    return String(value || 'rhtcc-event')
      .toLowerCase()
      .normalize('NFKD')
      .replace(/[^\w\s-]/g, '')
      .trim()
      .replace(/[\s_-]+/g, '-');
  }

  function wrapText(text, maxChars, maxLines = 3) {
    const words = String(text || '').trim().split(/\s+/).filter(Boolean);
    if (!words.length) return [];
    const lines = [];
    let line = '';
    words.forEach((word) => {
      const candidate = line ? `${line} ${word}` : word;
      if (candidate.length <= maxChars || !line) {
        line = candidate;
      } else {
        lines.push(line);
        line = word;
      }
    });
    if (line) lines.push(line);
    if (lines.length > maxLines) {
      const result = lines.slice(0, maxLines);
      result[maxLines - 1] = `${result[maxLines - 1].replace(/[.,;:]?$/, '')}…`;
      return result;
    }
    return lines;
  }

  function textBlock(lines, x, y, options = {}) {
    const {
      size = 36, lineHeight = size * 1.15, fill = '#fff', anchor = 'middle',
      family = 'Georgia, serif', weight = '400', letterSpacing = 0, className = '',
    } = options;
    if (!lines.length) return '';
    return `<text x="${x}" y="${y}" text-anchor="${anchor}" fill="${fill}" font-family="${family}" font-size="${size}" font-weight="${weight}" letter-spacing="${letterSpacing}" class="${className}">${lines.map((line, index) => `<tspan x="${x}" dy="${index ? lineHeight : 0}">${escapeXml(line)}</tspan>`).join('')}</text>`;
  }

  function ornamentalBorder(width, height, palette, inset = 24) {
    const inner = inset + 13;
    return `
      <rect width="${width}" height="${height}" fill="${palette.deep}" />
      <rect x="${inset}" y="${inset}" width="${width - inset * 2}" height="${height - inset * 2}" rx="8" fill="none" stroke="${palette.accent}" stroke-width="8" />
      <rect x="${inner}" y="${inner}" width="${width - inner * 2}" height="${height - inner * 2}" rx="5" fill="none" stroke="${palette.accent}" stroke-width="2" opacity=".75" />
      <path d="M${inset} 120 Q120 ${inset} 220 ${inset} M${width - inset} 120 Q${width - 120} ${inset} ${width - 220} ${inset}
        M${inset} ${height - 120} Q120 ${height - inset} 220 ${height - inset} M${width - inset} ${height - 120} Q${width - 120} ${height - inset} ${width - 220} ${height - inset}"
        fill="none" stroke="${palette.accent}" stroke-width="5" />
      <circle cx="${inset}" cy="${inset}" r="12" fill="${palette.accent}" />
      <circle cx="${width - inset}" cy="${inset}" r="12" fill="${palette.accent}" />
      <circle cx="${inset}" cy="${height - inset}" r="12" fill="${palette.accent}" />
      <circle cx="${width - inset}" cy="${height - inset}" r="12" fill="${palette.accent}" />`;
  }

  function imageLayer(data, width, height, x = 38, y = 38, layerWidth = width - 76, layerHeight = height - 76) {
    if (!data) return '';
    const position = Number(state.imagePosition || 50);
    const preserve = position < 34 ? 'xMinYMid slice' : position > 66 ? 'xMaxYMid slice' : 'xMidYMid slice';
    return `
      <defs><linearGradient id="imageFade" x1="0" y1="0" x2="0" y2="1"><stop offset="32%" stop-color="white" stop-opacity=".98"/><stop offset="100%" stop-color="white" stop-opacity=".12"/></linearGradient><mask id="imageMask"><rect x="${x}" y="${y}" width="${layerWidth}" height="${layerHeight}" fill="url(#imageFade)"/></mask></defs>
      <image href="${escapeXml(data)}" x="${x}" y="${y}" width="${layerWidth}" height="${layerHeight}" preserveAspectRatio="${preserve}" mask="url(#imageMask)" />`;
  }

  function logoLayer(width, y = 66, size = 94) {
    if (!state.showLogo || !logoData) return '';
    return `<image href="${escapeXml(logoData)}" x="${width / 2 - size / 2}" y="${y}" width="${size}" height="${size}" preserveAspectRatio="xMidYMid meet" />`;
  }

  function scheduleLayer(x, y, width, palette, compact = false) {
    const items = state.schedule.slice(0, compact ? 3 : 5);
    if (!items.length) return '';
    const rowHeight = compact ? 46 : 58;
    const height = 64 + items.length * rowHeight;
    return `
      <rect x="${x}" y="${y}" width="${width}" height="${height}" rx="18" fill="${palette.light}" fill-opacity=".96" stroke="${palette.accent}" stroke-width="3" />
      <rect x="${x + 80}" y="${y - 20}" width="${width - 160}" height="44" rx="22" fill="${palette.dark}" stroke="${palette.accent}" stroke-width="2" />
      ${textBlock(['PROGRAM SCHEDULE'], x + width / 2, y + 10, { size: 22, weight: '700', letterSpacing: 2 })}
      ${items.map((item, index) => {
        const rowY = y + 58 + index * rowHeight;
        return `<circle cx="${x + 54}" cy="${rowY - 7}" r="17" fill="${palette.dark}" />
          <path d="M${x + 54} ${rowY - 16}v10l7 4" fill="none" stroke="${palette.accent}" stroke-width="3" stroke-linecap="round"/>
          <text x="${x + 90}" y="${rowY}" fill="${palette.text}" font-family="Arial, sans-serif" font-size="${compact ? 23 : 27}" font-weight="700">${escapeXml(item.time || '')}</text>
          <text x="${x + width - 35}" y="${rowY}" text-anchor="end" fill="${palette.text}" font-family="Georgia, serif" font-size="${compact ? 23 : 27}">${escapeXml(item.label || '')}</text>`;
      }).join('')}`;
  }

  function qrLayer(x, y, size, palette) {
    if (!state.qrUrl || typeof qrcode !== 'function') return '';
    try {
      const qr = qrcode(0, 'M');
      qr.addData(state.qrUrl);
      qr.make();
      const count = qr.getModuleCount();
      const cell = size / count;
      const modules = [];
      for (let row = 0; row < count; row += 1) {
        for (let column = 0; column < count; column += 1) {
          if (qr.isDark(row, column)) {
            modules.push(`<rect x="${x + column * cell}" y="${y + row * cell}" width="${cell + 0.25}" height="${cell + 0.25}" fill="${palette.deep}" />`);
          }
        }
      }
      return `<rect x="${x - 12}" y="${y - 12}" width="${size + 24}" height="${size + 24}" rx="8" fill="#fff" />${modules.join('')}
        ${textBlock(wrapText(state.qrLabel || 'Scan for details', 20, 2), x + size / 2, y + size + 40, { size: 19, lineHeight: 22, fill: palette.light, weight: '700', family: 'Arial, sans-serif' })}`;
    } catch {
      return '';
    }
  }

  function footerLayer(width, height, palette, compact = false) {
    const venue = wrapText(state.venue, compact ? 52 : 62, 2);
    const footerY = height - (compact ? 74 : 126);
    return `
      <rect x="38" y="${footerY - 34}" width="${width - 76}" height="${compact ? 72 : 100}" rx="8" fill="${palette.deep}" fill-opacity=".97" stroke="${palette.accent}" stroke-width="2" />
      ${textBlock(venue, width / 2, footerY, { size: compact ? 18 : 22, lineHeight: 26, fill: palette.light, family: 'Arial, sans-serif', weight: '600' })}
      ${compact ? '' : textBlock(['425-766-3352  ·  www.rhtcc.org'], width / 2, footerY + 62, { size: 20, fill: palette.accent, family: 'Arial, sans-serif', weight: '700' })}`;
  }

  function festivalTemplate(width, height, palette, artwork) {
    const landscape = width / height > 1.3;
    if (landscape) return festivalLandscape(width, height, palette, artwork);
    const titleLines = wrapText(state.title, 23, 3);
    const titleSize = titleLines.length > 2 ? 58 : titleLines.length > 1 ? 68 : 82;
    const titleY = Math.round(height * 0.35);
    const scheduleY = 820;
    const compactSchedule = state.schedule.length > 3;
    const scheduleHeight = 64 + Math.min(state.schedule.length, 5) * (compactSchedule ? 46 : 58);
    const bannerY = scheduleY + scheduleHeight + 24;
    const sponsorY = bannerY + (state.banner ? 98 : 35);
    const sponsorLines = state.sponsors ? wrapText(state.sponsors.replace(/\n+/g, ' · '), 55, 2) : [];
    const subtitleY = titleY + titleLines.length * titleSize + 15;
    const descriptionY = subtitleY + (wrapText(state.subtitle, 42, 2).length * 35) + 22;
    return `
      ${ornamentalBorder(width, height, palette)}
      <rect x="38" y="38" width="${width - 76}" height="${height - 76}" fill="${palette.paper}" />
      ${imageLayer(artwork, width, height, 38, 38, width - 76, height * 0.54)}
      <rect x="38" y="${height * 0.25}" width="${width - 76}" height="${height * 0.75 - 38}" fill="url(#festivalShade)" />
      <defs><linearGradient id="festivalShade" x1="0" y1="0" x2="0" y2="1"><stop stop-color="${palette.paper}" stop-opacity="0"/><stop offset=".2" stop-color="${palette.paper}" stop-opacity=".92"/><stop offset=".46" stop-color="${palette.paper}"/><stop offset="1" stop-color="${palette.paper}"/></linearGradient></defs>
      ${logoLayer(width, 62, 82)}
      ${textBlock(['REDMOND HINDU TEMPLE & CULTURAL CENTER'], width / 2, 178, { size: 25, fill: palette.dark, weight: '700', letterSpacing: 1.3 })}
      ${textBlock([state.eyebrow.toUpperCase()], width / 2, titleY - 58, { size: 20, fill: palette.dark, weight: '700', letterSpacing: 4, family: 'Arial, sans-serif' })}
      ${textBlock(titleLines, width / 2, titleY, { size: titleSize, lineHeight: titleSize * 1.02, fill: palette.dark, weight: '700' })}
      ${textBlock(wrapText(state.subtitle, 42, 2), width / 2, subtitleY, { size: 30, lineHeight: 35, fill: palette.text, weight: '600' })}
      ${titleLines.length === 1 ? textBlock(wrapText(state.description, 70, 2), width / 2, descriptionY, { size: 20, lineHeight: 25, fill: palette.text, family: 'Arial, sans-serif' }) : ''}
      <rect x="165" y="${scheduleY - 96}" width="${width - 330}" height="58" rx="29" fill="${palette.dark}" stroke="${palette.accent}" stroke-width="3" />
      ${textBlock([formatDate(state.date).toUpperCase()], width / 2, scheduleY - 57, { size: 24, fill: palette.light, weight: '700', family: 'Arial, sans-serif' })}
      ${scheduleLayer(120, scheduleY, width - 240, palette, compactSchedule)}
      ${state.banner ? `<rect x="265" y="${bannerY}" width="${width - 530}" height="54" rx="27" fill="${palette.dark}" />${textBlock([state.banner.toUpperCase()], width / 2, bannerY + 36, { size: 20, fill: palette.light, weight: '700', letterSpacing: 1.5, family: 'Arial, sans-serif' })}` : ''}
      ${sponsorLines.length ? `${textBlock([state.sponsorLabel || 'SPONSORED BY'], width / 2, sponsorY, { size: 18, fill: palette.dark, weight: '700', letterSpacing: 2, family: 'Arial, sans-serif' })}${textBlock(sponsorLines, width / 2, sponsorY + 35, { size: 23, lineHeight: 27, fill: palette.text })}` : ''}
      ${state.blessing && !sponsorLines.length ? textBlock([state.blessing], width / 2, height - 190, { size: 28, fill: palette.dark, weight: '700' }) : ''}
      ${qrLayer(width - 180, height - 330, 105, palette)}
      ${footerLayer(width, height, palette)}`;
  }

  function festivalLandscape(width, height, palette, artwork) {
    const titleLines = wrapText(state.title, 27, 2);
    return `
      ${ornamentalBorder(width, height, palette, 18)}
      ${artwork ? `<image href="${escapeXml(artwork)}" x="31" y="31" width="510" height="${height - 62}" preserveAspectRatio="xMidYMid slice" />` : ''}
      <defs><linearGradient id="landFade"><stop stop-color="${palette.deep}" stop-opacity=".12"/><stop offset="1" stop-color="${palette.deep}"/></linearGradient></defs>
      <rect x="31" y="31" width="${width - 62}" height="${height - 62}" fill="url(#landFade)" />
      <path d="M480 31h689v568H390q130-145 90-568z" fill="${palette.paper}" opacity=".96"/>
      ${logoLayer(width, 52, 65)}
      ${textBlock(['REDMOND HINDU TEMPLE & CULTURAL CENTER'], 825, 139, { size: 19, fill: palette.dark, weight: '700', letterSpacing: 1 })}
      ${textBlock(titleLines, 830, 230, { size: 56, lineHeight: 60, fill: palette.dark, weight: '700' })}
      ${textBlock([formatDate(state.date).toUpperCase()], 830, 350, { size: 22, fill: palette.dark, weight: '700', family: 'Arial, sans-serif' })}
      ${scheduleLayer(605, 402, 465, palette, true)}
      ${state.banner ? `<rect x="655" y="568" width="365" height="40" rx="20" fill="${palette.dark}"/>${textBlock([state.banner.toUpperCase()], 837, 595, { size: 17, fill: palette.light, weight: '700', family: 'Arial, sans-serif' })}` : ''}
      ${footerLayer(width, height, palette, true)}`;
  }

  function programTemplate(width, height, palette, artwork) {
    if (width / height > 1.3) return festivalLandscape(width, height, palette, artwork);
    const titleLines = wrapText(state.title, 19, 3);
    const sponsorLines = wrapText(state.sponsors.replace(/\n+/g, ' · '), 58, 2);
    return `
      ${ornamentalBorder(width, height, palette)}
      <rect x="38" y="38" width="${width - 76}" height="${height - 76}" fill="${palette.paper}" />
      ${imageLayer(artwork, width, height, 38, 225, width - 76, height * 0.6)}
      <defs><linearGradient id="programFade" x1="0" y1="0" x2="0" y2="1"><stop offset=".25" stop-color="${palette.paper}" stop-opacity="0"/><stop offset=".7" stop-color="${palette.paper}" stop-opacity=".88"/><stop offset="1" stop-color="${palette.paper}"/></linearGradient></defs>
      <rect x="38" y="190" width="${width - 76}" height="${height - 228}" fill="url(#programFade)" />
      ${logoLayer(width, 58, 82)}
      ${textBlock(['REDMOND HINDU TEMPLE & CULTURAL CENTER'], width / 2, 174, { size: 25, fill: palette.dark, weight: '700', letterSpacing: 1 })}
      ${textBlock(titleLines, width / 2, 315, { size: titleLines.length > 2 ? 61 : 76, lineHeight: 75, fill: palette.dark, weight: '700' })}
      <rect x="185" y="520" width="${width - 370}" height="58" rx="29" fill="${palette.dark}" stroke="${palette.accent}" stroke-width="3"/>
      ${textBlock([formatDate(state.date).toUpperCase()], width / 2, 559, { size: 24, fill: palette.light, weight: '700', family: 'Arial, sans-serif' })}
      ${scheduleLayer(118, 650, width - 236, palette)}
      ${state.banner ? `<rect x="245" y="1025" width="${width - 490}" height="55" rx="28" fill="${palette.dark}"/>${textBlock([state.banner.toUpperCase()], width / 2, 1061, { size: 20, fill: palette.light, weight: '700', family: 'Arial, sans-serif' })}` : ''}
      ${sponsorLines.length ? `${textBlock([state.sponsorLabel || 'SPONSORED BY'], width / 2, 1128, { size: 18, fill: palette.dark, weight: '700', letterSpacing: 2, family: 'Arial, sans-serif' })}${textBlock(sponsorLines, width / 2, 1166, { size: 23, lineHeight: 28, fill: palette.text })}` : ''}
      ${qrLayer(82, height - 325, 112, palette)}
      ${state.blessing ? textBlock([state.blessing], width / 2, height - 190, { size: 28, fill: palette.dark, weight: '700' }) : ''}
      ${footerLayer(width, height, palette)}`;
  }

  function heroLeftTemplate(width, height, palette, artwork) {
    if (width / height > 1.3) return festivalLandscape(width, height, palette, artwork);
    const titleLines = wrapText(state.title, 14, 3);
    const secondaryLines = wrapText(state.template === 'notice' ? state.notice : state.subtitle, 28, 2);
    const scheduleItems = state.schedule.slice(0, 4);
    const compactSchedule = scheduleItems.length > 3;
    const sponsorLines = state.sponsors ? wrapText(state.sponsors.replace(/\n+/g, ' · '), 34, 2) : [];
    return `
      ${ornamentalBorder(width, height, palette)}
      <rect x="38" y="38" width="${width - 76}" height="${height - 76}" fill="${palette.paper}" />
      ${imageLayer(artwork, width, height, 38, 190, 455, height - 380)}
      <defs><linearGradient id="splitFade" x1="0" y1="0" x2="1" y2="0"><stop offset=".55" stop-color="${palette.paper}" stop-opacity="0"/><stop offset="1" stop-color="${palette.paper}"/></linearGradient></defs>
      <rect x="250" y="190" width="280" height="${height - 380}" fill="url(#splitFade)" />
      ${logoLayer(width, 58, 80)}
      ${textBlock(['REDMOND HINDU TEMPLE & CULTURAL CENTER'], width / 2, 168, { size: 24, fill: palette.dark, weight: '700', letterSpacing: 1.1 })}
      ${textBlock([state.eyebrow.toUpperCase()], 770, 245, { size: 18, fill: palette.dark, weight: '700', letterSpacing: 2.5, family: 'Arial, sans-serif' })}
      ${textBlock(titleLines, 770, 310, { size: titleLines.length > 2 ? 49 : 55, lineHeight: 57, fill: palette.dark, weight: '700' })}
      ${textBlock(secondaryLines, 770, 505, { size: 27, lineHeight: 32, fill: palette.text, weight: '600' })}
      <rect x="555" y="585" width="430" height="56" rx="28" fill="${palette.dark}" stroke="${palette.accent}" stroke-width="3" />
      ${textBlock([formatDate(state.date).toUpperCase()], 770, 622, { size: 20, fill: palette.light, weight: '700', family: 'Arial, sans-serif' })}
      ${scheduleLayer(540, 700, 460, palette, compactSchedule)}
      ${state.banner ? `<rect x="610" y="1040" width="320" height="52" rx="26" fill="${palette.dark}"/>${textBlock([state.banner.toUpperCase()], 770, 1075, { size: 18, fill: palette.light, weight: '700', family: 'Arial, sans-serif' })}` : ''}
      ${sponsorLines.length ? `${textBlock([state.sponsorLabel || 'SPONSORED BY'], 770, 1135, { size: 16, fill: palette.dark, weight: '700', letterSpacing: 1.5, family: 'Arial, sans-serif' })}${textBlock(sponsorLines, 770, 1168, { size: 21, lineHeight: 25, fill: palette.text })}` : ''}
      ${state.blessing && !sponsorLines.length ? textBlock([state.blessing], 770, 1155, { size: 24, fill: palette.dark, weight: '700' }) : ''}
      ${qrLayer(405, height - 300, 92, palette)}
      ${footerLayer(width, height, palette)}`;
  }

  function noticeTemplate(width, height, palette, artwork) {
    if (width / height > 1.3) return noticeLandscape(width, height, palette, artwork);
    const headline = wrapText(state.title, 24, 2);
    const notice = wrapText(state.notice, 28, 2);
    return `
      ${ornamentalBorder(width, height, palette)}
      ${artwork ? `<image href="${escapeXml(artwork)}" x="38" y="38" width="${width - 76}" height="${height - 76}" preserveAspectRatio="xMidYMid slice" opacity=".25"/>` : ''}
      <rect x="38" y="38" width="${width - 76}" height="${height - 76}" fill="${palette.deep}" fill-opacity=".85"/>
      ${logoLayer(width, 74, 95)}
      ${textBlock(['REDMOND HINDU TEMPLE & CULTURAL CENTER'], width / 2, 205, { size: 25, fill: palette.light, weight: '700', letterSpacing: 1.4 })}
      ${textBlock(headline, width / 2, 335, { size: 62, lineHeight: 68, fill: palette.light, weight: '700' })}
      <rect x="120" y="480" width="${width - 240}" height="72" rx="8" fill="${palette.dark}" stroke="${palette.accent}" stroke-width="3"/>
      ${textBlock([formatDate(state.date).toUpperCase()], width / 2, 526, { size: 26, fill: palette.light, weight: '700', family: 'Arial, sans-serif' })}
      <rect x="105" y="625" width="${width - 210}" height="180" rx="22" fill="${palette.paper}" fill-opacity=".12" stroke="${palette.accent}" stroke-width="4"/>
      ${textBlock(notice.map((line) => line.toUpperCase()), width / 2, 700, { size: 44, lineHeight: 53, fill: palette.light, weight: '700' })}
      ${textBlock(wrapText(state.description, 46, 4), width / 2, 885, { size: 28, lineHeight: 38, fill: palette.light, family: 'Arial, sans-serif' })}
      ${scheduleLayer(135, 1050, width - 270, { ...palette, text: palette.deep, light: '#fff6dd' }, true)}
      ${state.banner ? `<rect x="240" y="${height - 330}" width="${width - 480}" height="62" rx="31" fill="${palette.dark}" stroke="${palette.accent}" stroke-width="2"/>${textBlock([state.banner.toUpperCase()], width / 2, height - 289, { size: 22, fill: palette.light, weight: '700', family: 'Arial, sans-serif' })}` : ''}
      ${footerLayer(width, height, palette)}`;
  }

  function noticeLandscape(width, height, palette, artwork) {
    return `
      ${ornamentalBorder(width, height, palette, 18)}
      ${artwork ? `<image href="${escapeXml(artwork)}" x="31" y="31" width="${width - 62}" height="${height - 62}" preserveAspectRatio="xMidYMid slice" opacity=".2"/>` : ''}
      <rect x="31" y="31" width="${width - 62}" height="${height - 62}" fill="${palette.deep}" fill-opacity=".78"/>
      ${logoLayer(width, 46, 72)}
      ${textBlock(['REDMOND HINDU TEMPLE & CULTURAL CENTER'], width / 2, 142, { size: 21, fill: palette.light, weight: '700', letterSpacing: 1.3 })}
      ${textBlock(wrapText(state.title, 32, 2), width / 2, 225, { size: 52, lineHeight: 57, fill: palette.light, weight: '700' })}
      <rect x="270" y="320" width="${width - 540}" height="58" rx="8" fill="${palette.dark}" stroke="${palette.accent}" stroke-width="3"/>
      ${textBlock([formatDate(state.date).toUpperCase()], width / 2, 358, { size: 22, fill: palette.light, weight: '700', family: 'Arial, sans-serif' })}
      ${textBlock(wrapText(state.notice.toUpperCase(), 36, 2), width / 2, 455, { size: 38, lineHeight: 44, fill: palette.light, weight: '700' })}
      ${textBlock(wrapText(state.description, 75, 2), width / 2, 540, { size: 21, lineHeight: 28, fill: palette.light, family: 'Arial, sans-serif' })}
      ${footerLayer(width, height, palette, true)}`;
  }

  async function fileToDataUrl(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = () => reject(reader.error);
      reader.readAsDataURL(file);
    });
  }

  async function loadAsset(url) {
    if (!url) return '';
    if (url.startsWith('data:')) return url;
    try {
      const response = await fetch(url);
      if (!response.ok) throw new Error(`Could not load ${url}`);
      return await fileToDataUrl(await response.blob());
    } catch (error) {
      console.error(error);
      showToast('Preview loaded, but an image could not be prepared for export.');
      return '';
    }
  }

  function selectedArtwork() {
    if (state.artworkData) return Promise.resolve(state.artworkData);
    const selection = artworks.find((art) => art.id === state.artwork);
    return loadAsset(selection?.url || '');
  }

  async function render() {
    const format = formats[state.format] || formats.portrait;
    const palette = themes[state.theme] || themes.maroon;
    const artwork = await selectedArtwork();
    const landscape = format.width / format.height > 1.3;
    const designWidth = landscape ? 1200 : 1080;
    const designHeight = landscape ? 630 : 1440;
    let body;
    if (state.layout === 'hero-left') body = heroLeftTemplate(designWidth, designHeight, palette, artwork);
    else if (state.template === 'notice') body = noticeTemplate(designWidth, designHeight, palette, artwork);
    else if (state.layout === 'editorial-center') body = programTemplate(designWidth, designHeight, palette, artwork);
    else if (state.template === 'program') body = programTemplate(designWidth, designHeight, palette, artwork);
    else body = festivalTemplate(designWidth, designHeight, palette, artwork);

    const scale = Math.min(format.width / designWidth, format.height / designHeight);
    const offsetX = (format.width - designWidth * scale) / 2;
    const offsetY = (format.height - designHeight * scale) / 2;
    frame.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" width="${format.width}" height="${format.height}" viewBox="0 0 ${format.width} ${format.height}" role="img" aria-label="${escapeXml(state.title)} flyer"><rect width="100%" height="100%" fill="${palette.deep}"/><g transform="translate(${offsetX} ${offsetY}) scale(${scale})">${body}</g></svg>`;
    frame.style.aspectRatio = `${format.width} / ${format.height}`;
    document.querySelector('[data-output-size]').textContent = `${format.width} × ${format.height} PNG`;
    document.querySelectorAll('[data-notice-field]').forEach((element) => {
      element.hidden = state.template !== 'notice';
    });
  }

  function requestRender() {
    clearTimeout(renderTimer);
    renderTimer = setTimeout(render, 40);
    clearTimeout(saveTimer);
    document.querySelector('[data-save-state]').textContent = 'Saving draft…';
    saveTimer = setTimeout(() => {
      try {
        localStorage.setItem(storageKey, JSON.stringify(state));
        document.querySelector('[data-save-state]').textContent = 'Draft saved locally';
      } catch {
        localStorage.setItem(storageKey, JSON.stringify({ ...state, artworkData: '' }));
        document.querySelector('[data-save-state]').textContent = 'Draft saved without image';
      }
    }, 350);
  }

  function setFormValues() {
    [...form.elements].forEach((element) => {
      if (!element.name || element.type === 'file') return;
      if (element.type === 'checkbox') element.checked = Boolean(state[element.name]);
      else if (state[element.name] !== undefined) element.value = state[element.name];
    });
    updateArtworkSelection();
    updateLayoutSelection();
    updateInspirationSelection();
    renderSchedule();
    updateCounts();
    document.querySelector('[data-position-output]').textContent = `${state.imagePosition}%`;
  }

  function updateCounts() {
    document.querySelectorAll('[data-count-for]').forEach((counter) => {
      const input = form.elements[counter.dataset.countFor];
      counter.textContent = `${input.value.length}/${input.maxLength}`;
    });
  }

  function populateEvents() {
    const events = Array.isArray(window.templeCalendarEvents) ? window.templeCalendarEvents : [];
    events.forEach((event) => {
      const option = document.createElement('option');
      option.value = event.id;
      option.textContent = `${event.date} · ${event.title}`;
      eventSelect.append(option);
    });
  }

  function applyEvent(eventId) {
    const event = (window.templeCalendarEvents || []).find((item) => item.id === eventId);
    if (!event) return;
    state = {
      ...state,
      eventId,
      title: event.title,
      subtitle: event.typeLabel || '',
      date: event.date,
      eyebrow: event.category === 'festival' ? 'Auspicious celebration' : event.typeLabel || 'Temple event',
      description: event.description || event.tithi || '',
      venue: event.venue || defaults.venue,
      qrUrl: event.registrationUrl || event.detailUrl || event.websiteUrl || '',
      qrLabel: event.registrationUrl ? 'Scan to register' : 'Scan for details',
      template: event.source === 'temple' ? 'festival' : state.template,
      artwork: suggestArtwork(event),
      artworkData: '',
      aiSubject: event.title,
    };
    setFormValues();
    requestRender();
    showToast(`Loaded ${event.title} from the temple calendar.`);
  }

  function suggestArtwork(event) {
    const text = `${event.title} ${event.category}`.toLowerCase();
    if (/ganesh|ganapati/.test(text)) return 'ganesha';
    if (/shiv|rudra|pradosh|teej/.test(text)) return 'shivling';
    if (/hanuman|sundar|ramayan/.test(text)) return 'hanuman';
    if (/durga|navratri|chandi|mata/.test(text)) return 'durga';
    if (/krishna|radha|janmashtami/.test(text)) return 'radha-krishna';
    if (/ram|diwali|dussehra/.test(text)) return 'ram-darbar';
    return state.artwork;
  }

  function buildArtworkGrid() {
    artworks.forEach((art) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'artwork-option';
      button.dataset.artwork = art.id;
      button.setAttribute('aria-pressed', 'false');
      if (art.url) {
        const image = document.createElement('img');
        image.src = art.url;
        image.alt = '';
        button.append(image);
      }
      const label = document.createElement('span');
      label.textContent = art.label;
      button.append(label);
      button.addEventListener('click', () => {
        state.artwork = art.id;
        state.artworkData = '';
        updateArtworkSelection();
        requestRender();
      });
      artworkGrid.append(button);
    });
  }

  function buildLayoutGrid() {
    layouts.forEach((layout) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'layout-option';
      button.dataset.layout = layout.id;
      button.setAttribute('aria-pressed', 'false');
      const diagram = document.createElement('span');
      diagram.className = 'layout-diagram';
      layout.regions.forEach((region) => {
        const block = document.createElement('i');
        block.className = 'layout-region';
        block.dataset.role = region.role;
        block.style.left = `${region.x}%`;
        block.style.top = `${region.y}%`;
        block.style.width = `${region.width}%`;
        block.style.height = `${region.height}%`;
        diagram.append(block);
      });
      const copy = document.createElement('span');
      copy.className = 'layout-copy';
      const label = document.createElement('strong');
      label.textContent = layout.label;
      const description = document.createElement('small');
      description.textContent = layout.description;
      copy.append(label, description);
      button.append(diagram, copy);
      button.addEventListener('click', () => {
        state.layout = layout.id;
        updateLayoutSelection();
        requestRender();
      });
      layoutGrid.append(button);
    });
  }

  function buildInspirationGrid() {
    inspirations.forEach((inspiration) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'inspiration-option';
      button.dataset.inspiration = inspiration.id;
      button.setAttribute('aria-pressed', 'false');
      const image = document.createElement('img');
      image.src = inspiration.url;
      image.alt = '';
      const label = document.createElement('span');
      label.textContent = inspiration.label;
      button.append(image, label);
      button.addEventListener('click', () => {
        const selected = new Set(state.inspirationIds);
        if (selected.has(inspiration.id)) selected.delete(inspiration.id);
        else if (selected.size < 3) selected.add(inspiration.id);
        else {
          showToast('Select up to three inspiration flyers.');
          return;
        }
        state.inspirationIds = [...selected];
        updateInspirationSelection();
        requestRender();
      });
      inspirationGrid.append(button);
    });
  }

  function updateArtworkSelection() {
    document.querySelectorAll('[data-artwork]').forEach((button) => {
      button.setAttribute('aria-pressed', String(!state.artworkData && button.dataset.artwork === state.artwork));
    });
  }

  function updateLayoutSelection() {
    document.querySelectorAll('[data-layout]').forEach((button) => {
      button.setAttribute('aria-pressed', String(button.dataset.layout === state.layout));
    });
  }

  function updateInspirationSelection() {
    const selected = new Set(state.inspirationIds);
    document.querySelectorAll('[data-inspiration]').forEach((button) => {
      button.setAttribute('aria-pressed', String(selected.has(button.dataset.inspiration)));
    });
  }

  function activeContentBlocks() {
    const blocks = ['branding', 'title', 'date', 'venue'];
    if (state.description) blocks.push('description');
    if (state.schedule.some((item) => item.time || item.label)) blocks.push('schedule');
    if (state.banner || state.qrUrl) blocks.push('cta');
    if (state.sponsors) blocks.push('sponsors');
    if (state.qrUrl) blocks.push('qr-code');
    return blocks;
  }

  function renderSchedule() {
    scheduleList.replaceChildren();
    state.schedule.forEach((item, index) => {
      const row = document.createElement('div');
      row.className = 'repeat-item';
      const time = document.createElement('input');
      time.type = 'text';
      time.value = item.time;
      time.placeholder = '6:00 PM';
      time.setAttribute('aria-label', `Schedule time ${index + 1}`);
      const label = document.createElement('input');
      label.type = 'text';
      label.value = item.label;
      label.placeholder = 'Program name';
      label.setAttribute('aria-label', `Schedule item ${index + 1}`);
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.textContent = '×';
      remove.setAttribute('aria-label', `Remove schedule item ${index + 1}`);
      time.addEventListener('input', () => { state.schedule[index].time = time.value; requestRender(); });
      label.addEventListener('input', () => { state.schedule[index].label = label.value; requestRender(); });
      remove.addEventListener('click', () => {
        state.schedule.splice(index, 1);
        renderSchedule();
        requestRender();
      });
      row.append(time, label, remove);
      scheduleList.append(row);
    });
  }

  async function downloadPng() {
    const titleInput = form.elements.title;
    if (!state.title.trim()) {
      titleInput.focus();
      showToast('Add a flyer title before downloading.');
      return;
    }

    const button = document.querySelector('[data-download]');
    const originalText = button.textContent;
    button.disabled = true;
    button.textContent = 'Preparing…';
    try {
      await render();
      const svg = frame.querySelector('svg');
      const serialized = new XMLSerializer().serializeToString(svg);
      const blob = new Blob([serialized], { type: 'image/svg+xml;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const image = new Image();
      await new Promise((resolve, reject) => {
        image.onload = resolve;
        image.onerror = reject;
        image.src = url;
      });
      const format = formats[state.format];
      const canvas = document.createElement('canvas');
      canvas.width = format.width;
      canvas.height = format.height;
      const context = canvas.getContext('2d');
      context.drawImage(image, 0, 0, format.width, format.height);
      URL.revokeObjectURL(url);
      const pngBlob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png', 1));
      if (!pngBlob) throw new Error('The browser could not create the PNG.');
      const downloadUrl = URL.createObjectURL(pngBlob);
      const link = document.createElement('a');
      link.href = downloadUrl;
      link.download = `${slugify(state.title)}-${state.format}.png`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(downloadUrl), 1000);
      showToast(`Downloaded ${format.width} × ${format.height} PNG.`);
    } catch (error) {
      console.error(error);
      showToast('PNG export failed. Serve the site through the local web server and try again.');
    } finally {
      document.querySelectorAll('[data-download]').forEach((item) => {
        item.disabled = false;
        item.textContent = originalText;
      });
    }
  }

  async function loadServiceStatus() {
    const control = document.querySelector('[data-service-status]');
    const status = document.querySelector('[data-ai-status]');
    try {
      const response = await fetch('/api/health', {
        headers: { Accept: 'application/json' },
      });
      if (!response.ok) throw new Error('The local API is unavailable.');
      const result = await response.json();
      if (result.openAiConfigured) {
        control.textContent = 'Local API ready';
        control.title = 'The OpenAI key is configured in the local server.';
        status.textContent = 'Local API ready. Each generation uses your local OpenAI project key.';
        status.className = 'ai-status success';
      } else {
        control.textContent = 'API key needed';
        control.title = 'Add OPENAI_API_KEY to the local .env file.';
        status.textContent = 'Copy .env.example to .env and add your OpenAI project key.';
        status.className = 'ai-status error';
      }
    } catch {
      control.textContent = 'Start local server';
      control.title = 'Run npm start from the Flyer Studio directory.';
      status.textContent = 'Start this project with npm start to enable AI generation.';
      status.className = 'ai-status error';
    }
  }

  async function generateArtwork() {
    const button = document.querySelector('[data-generate-artwork]');
    const label = document.querySelector('[data-generate-label]');
    const status = document.querySelector('[data-ai-status]');
    const subject = String(state.aiSubject || '').trim();
    if (!subject) {
      form.elements.aiSubject.focus();
      status.textContent = 'Describe the visual subject before generating artwork.';
      status.className = 'ai-status error';
      return;
    }

    button.disabled = true;
    label.textContent = 'Generating artwork…';
    status.textContent = 'OpenAI is creating one text-free background. This may take up to two minutes.';
    status.className = 'ai-status';

    try {
      const response = await fetch('/api/generate-artwork', {
        method: 'POST',
        headers: {
          Accept: 'application/json',
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          model: state.aiModel,
          style: state.aiStyle,
          aspectRatio: state.format === 'landscape' ? 'landscape' : 'portrait',
          title: state.title,
          description: state.description,
          subject,
          guidance: state.aiGuidance,
          palette: state.theme,
          layout: state.layout,
          inspirationIds: state.inspirationIds,
          contentBlocks: activeContentBlocks(),
          scheduleItemCount: state.schedule.filter((item) => item.time || item.label).length,
        }),
      });
      const contentType = response.headers.get('content-type') || '';
      const result = contentType.includes('application/json') ? await response.json() : null;
      if (!response.ok || !result?.imageDataUrl) {
        throw new Error(result?.error || 'The protected artwork service is not available.');
      }

      state.artwork = 'generated';
      state.artworkData = result.imageDataUrl;
      form.elements.customImage.value = '';
      updateArtworkSelection();
      requestRender();
      status.textContent = 'Artwork generated. Review it carefully before using or publishing it.';
      status.className = 'ai-status success';
      showToast('Generated artwork added to the flyer.');
    } catch (error) {
      status.textContent = error.message;
      status.className = 'ai-status error';
      showToast(error.message);
    } finally {
      button.disabled = false;
      label.textContent = 'Generate background';
    }
  }

  form.addEventListener('input', (event) => {
    const element = event.target;
    if (!element.name || element.type === 'file') return;
    state[element.name] = element.type === 'checkbox' ? element.checked : element.value;
    if (element.name === 'imagePosition') document.querySelector('[data-position-output]').textContent = `${element.value}%`;
    updateCounts();
    requestRender();
  });

  eventSelect.addEventListener('change', () => {
    if (eventSelect.value) applyEvent(eventSelect.value);
    else {
      state.eventId = '';
      requestRender();
    }
  });

  form.elements.customImage.addEventListener('change', async () => {
    const [file] = form.elements.customImage.files;
    if (!file) return;
    if (file.size > 8 * 1024 * 1024) {
      showToast('Please select an image smaller than 8 MB.');
      form.elements.customImage.value = '';
      return;
    }
    state.artworkData = await fileToDataUrl(file);
    state.artwork = 'custom';
    updateArtworkSelection();
    requestRender();
    showToast('Custom artwork added to this draft.');
  });

  document.querySelector('[data-clear-image]').addEventListener('click', () => {
    state.artwork = 'none';
    state.artworkData = '';
    form.elements.customImage.value = '';
    updateArtworkSelection();
    requestRender();
  });

  document.querySelector('[data-add-schedule]').addEventListener('click', () => {
    if (state.schedule.length >= 5) {
      showToast('A flyer can show up to five schedule items.');
      return;
    }
    state.schedule.push({ time: '', label: '' });
    renderSchedule();
    scheduleList.lastElementChild?.querySelector('input')?.focus();
    requestRender();
  });

  document.querySelectorAll('[data-tab]').forEach((tab) => {
    tab.addEventListener('click', () => {
      document.querySelectorAll('[data-tab]').forEach((item) => item.setAttribute('aria-selected', String(item === tab)));
      document.querySelectorAll('[data-panel]').forEach((panel) => { panel.hidden = panel.dataset.panel !== tab.dataset.tab; });
    });
  });

  document.querySelector('[data-zoom]').addEventListener('input', (event) => {
    frame.style.width = `${event.target.value}%`;
  });

  document.querySelectorAll('[data-download]').forEach((button) => button.addEventListener('click', downloadPng));
  document.querySelector('[data-generate-artwork]').addEventListener('click', generateArtwork);
  document.querySelector('[data-reset]').addEventListener('click', () => {
    state = structuredClone(defaults);
    localStorage.removeItem(storageKey);
    setFormValues();
    requestRender();
    showToast('Started a new flyer.');
  });

  async function initialize() {
    populateEvents();
    buildLayoutGrid();
    buildArtworkGrid();
    buildInspirationGrid();
    setFormValues();
    logoData = await loadAsset('assets/logo.svg');
    await Promise.all([render(), loadServiceStatus()]);
    const resize = () => {
      if (window.innerWidth <= 820) frame.style.width = '100%';
      else frame.style.width = `${document.querySelector('[data-zoom]').value}%`;
    };
    window.addEventListener('resize', resize);
    resize();
  }

  initialize();
})();
