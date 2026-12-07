/**
 * TestimonialHub embeddable widget runtime.
 *
 * Framework-free: this bundle must not depend on Angular or any host-page
 * framework. Mount points use <div data-testimonial-widget="PUBLIC_KEY"></div>.
 */

const WIDGET_ATTR = 'data-testimonial-widget';
const DEFAULT_API_BASE = 'http://localhost:8000';

interface WidgetTestimonial {
  id?: string;
  contributorName?: string;
  companyName?: string | null;
  content?: string;
  rating?: number | null;
}

interface WidgetPayload {
  name?: string;
  testimonials?: WidgetTestimonial[];
}

function apiBase(script: HTMLScriptElement | null): string {
  const configured = script?.dataset['apiBase'];
  if (configured) {
    return configured.replace(/\/+$/, '');
  }

  if (script?.src) {
    return new URL(script.src).origin;
  }

  return DEFAULT_API_BASE;
}

function resolveScript(): HTMLScriptElement | null {
  return (
    (document.currentScript as HTMLScriptElement | null) ??
    document.querySelector<HTMLScriptElement>('script[src*="widget"]')
  );
}

function createCard(testimonial: WidgetTestimonial): HTMLElement {
  const card = document.createElement('article');
  card.className = 'th-widget__card';

  const quote = document.createElement('p');
  quote.className = 'th-widget__quote';
  quote.textContent = testimonial.content ?? '';
  card.append(quote);

  if (typeof testimonial.rating === 'number') {
    const rating = document.createElement('p');
    rating.className = 'th-widget__rating';
    rating.setAttribute('aria-label', `Rated ${testimonial.rating} out of 5`);
    rating.textContent = '★'.repeat(Math.max(0, Math.min(5, testimonial.rating)));
    card.append(rating);
  }

  const author = document.createElement('p');
  author.className = 'th-widget__author';
  const name = testimonial.contributorName?.trim() || 'Anonymous';
  author.textContent = testimonial.companyName
    ? `${name} · ${testimonial.companyName}`
    : name;
  card.append(author);

  return card;
}

function injectStyles(): void {
  if (document.getElementById('th-widget-styles')) {
    return;
  }

  const style = document.createElement('style');
  style.id = 'th-widget-styles';
  style.textContent = `
    .th-widget { display: grid; gap: 1rem; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); font-family: inherit; }
    .th-widget__card { border: 1px solid rgba(0, 0, 0, 0.12); border-radius: 12px; padding: 1rem; background: #fff; color: #111; }
    .th-widget__quote { margin: 0 0 0.75rem; line-height: 1.5; }
    .th-widget__rating { margin: 0 0 0.5rem; color: #f59e0b; letter-spacing: 0.1em; }
    .th-widget__author { margin: 0; font-size: 0.875rem; font-weight: 600; }
  `;
  document.head.append(style);
}

async function renderWidget(element: HTMLElement): Promise<void> {
  const key = element.getAttribute(WIDGET_ATTR)?.trim();
  if (!key) {
    return;
  }

  element.setAttribute('data-th-state', 'loading');

  try {
    const response = await fetch(
      `${apiBase(resolveScript())}/api/public/widgets/${encodeURIComponent(key)}`,
      { headers: { Accept: 'application/json' } },
    );

    if (!response.ok) {
      throw new Error(`Widget request failed with status ${response.status}`);
    }

    const payload = (await response.json()) as WidgetPayload;
    const testimonials = payload.testimonials ?? [];
    const root = document.createElement('div');
    root.className = 'th-widget';
    root.setAttribute('role', 'list');

    for (const testimonial of testimonials) {
      const card = createCard(testimonial);
      card.setAttribute('role', 'listitem');
      root.append(card);
    }

    if (testimonials.length === 0) {
      root.textContent = 'No testimonials to display yet.';
    }

    injectStyles();
    element.replaceChildren(root);
    element.setAttribute('data-th-state', 'ready');
  } catch (error) {
    console.error('[TestimonialHub] widget failed to render', error);
    element.setAttribute('data-th-state', 'error');
    element.textContent = 'Testimonials are temporarily unavailable.';
  }
}

function initWidgets(): void {
  document
    .querySelectorAll<HTMLElement>(`[${WIDGET_ATTR}]`)
    .forEach((element) => {
      void renderWidget(element);
    });
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', initWidgets, { once: true });
} else {
  initWidgets();
}
