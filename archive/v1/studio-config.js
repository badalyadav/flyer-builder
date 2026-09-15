(() => {
  'use strict';

  window.flyerStudioCatalog = Object.freeze({
    themes: {
      maroon: { name: 'Temple maroon & gold', dark: '#561824', deep: '#2e1118', accent: '#c99435', light: '#fff2d2', paper: '#f7e7c3', text: '#3c1720' },
      saffron: { name: 'Saffron sunrise', dark: '#8b2d12', deep: '#46170d', accent: '#f2a331', light: '#fff1c2', paper: '#f8d98b', text: '#4b1e10' },
      royal: { name: 'Royal indigo', dark: '#16234c', deep: '#0a1027', accent: '#d9ae52', light: '#fff2cc', paper: '#e5d4a8', text: '#17203d' },
      emerald: { name: 'Emerald devotion', dark: '#17493d', deep: '#08271f', accent: '#d5aa4c', light: '#f9edc4', paper: '#dce0b4', text: '#12382f' },
      eclipse: { name: 'Midnight notice', dark: '#171a39', deep: '#080b22', accent: '#d1923b', light: '#fff3d0', paper: '#2a1737', text: '#fff4d6' },
    },
    artworks: [
      { id: 'none', label: 'No artwork', url: '' },
      { id: 'ganesha', label: 'Ganesha', url: 'assets/deities/ganesha.png' },
      { id: 'shivling', label: 'Shivling', url: 'assets/deities/shivling.png' },
      { id: 'hanuman', label: 'Hanuman', url: 'assets/deities/hanuman.png' },
      { id: 'durga', label: 'Durga Mata', url: 'assets/deities/durga-mata.png' },
      { id: 'radha-krishna', label: 'Radha Krishna', url: 'assets/deities/radha-krishna.png' },
      { id: 'ram-darbar', label: 'Ram Darbar', url: 'assets/deities/ram-darbar.png' },
    ],
    layouts: [
      {
        id: 'hero-top',
        label: 'Hero top',
        description: 'Artwork leads above centered event details.',
        regions: [
          { x: 7, y: 7, width: 86, height: 37, role: 'image' },
          { x: 14, y: 31, width: 72, height: 20, role: 'title' },
          { x: 12, y: 55, width: 76, height: 24, role: 'details' },
          { x: 7, y: 88, width: 86, height: 7, role: 'footer' },
        ],
      },
      {
        id: 'hero-left',
        label: 'Hero left',
        description: 'Devotional artwork left with structured details right.',
        regions: [
          { x: 5, y: 14, width: 42, height: 70, role: 'image' },
          { x: 51, y: 16, width: 43, height: 24, role: 'title' },
          { x: 51, y: 46, width: 43, height: 35, role: 'details' },
          { x: 5, y: 88, width: 90, height: 7, role: 'footer' },
        ],
      },
      {
        id: 'editorial-center',
        label: 'Editorial center',
        description: 'Strong centered hierarchy for recurring programs.',
        regions: [
          { x: 8, y: 16, width: 84, height: 38, role: 'image' },
          { x: 14, y: 19, width: 72, height: 19, role: 'title' },
          { x: 11, y: 48, width: 78, height: 31, role: 'details' },
          { x: 7, y: 88, width: 86, height: 7, role: 'footer' },
        ],
      },
    ],
    inspirations: [
      {
        id: 'split-devotional',
        label: 'Split devotional',
        url: 'examples/13d06f87-e878-4be3-935d-edd813c78140.jpg',
        direction: 'warm parchment, devotional subject on the left, structured information cards on the right',
      },
      {
        id: 'ceremonial-program',
        label: 'Ceremonial program',
        url: 'examples/WhatsApp Image 2026-09-08 at 12.57.58 PM.jpeg',
        direction: 'deep maroon and antique gold, ornate framing, prominent program panel and devotional hero',
      },
      {
        id: 'festival-hero',
        label: 'Festival hero',
        url: 'examples/WhatsApp Image 2026-09-07 at 8.01.26 AM.jpeg',
        direction: 'bright devotional group portrait above a clean cream information area with floral corners',
      },
      {
        id: 'grand-celebration',
        label: 'Grand celebration',
        url: 'examples/WhatsApp Image 2026-08-25 at 9.30.51 AM.jpeg',
        direction: 'large celebratory hero, strong headline hierarchy, rich flowers, and balanced multi-column schedule',
      },
      {
        id: 'community-event',
        label: 'Community event',
        url: 'examples/WhatsApp Image 2026-08-28 at 9.46.50 AM.jpeg',
        direction: 'emerald and gold evening atmosphere, community photography, restrained floral ornament',
      },
      {
        id: 'airy-split',
        label: 'Airy split',
        url: 'examples/WhatsApp Image 2026-09-01 at 10.18.53 AM.jpeg',
        direction: 'light parchment background, large devotional subject on the left, spacious details on the right',
      },
    ],
  });
})();
