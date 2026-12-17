export function getAppBase(): string {
  if (typeof window === 'undefined') return '';
  const match = window.location.pathname.match(/^(\/(?:public_html|public-html)\/black-tiger)(?:\/|$)/);
  return match ? match[1] : '';
}

export function appUrl(path: string): string {
  const clean = path.startsWith('/') ? path : `/${path}`;
  let url = `${getAppBase()}${clean}`;
  if (typeof window === 'undefined') return url;

  const params = new URLSearchParams(window.location.search);
  const extra = new URLSearchParams();

  if (!getAppBase()) {
    const pubHost = params.get('ws_pub_host');
    const wsDomain = params.get('ws_domain');
    if (pubHost && !url.includes('ws_pub_host=')) extra.set('ws_pub_host', pubHost);
    if (wsDomain && !url.includes('ws_domain=')) extra.set('ws_domain', wsDomain);
  }

  let sid = params.get('ws_sid') || '';
  if (sid) {
    try {
      sessionStorage.setItem('ws_sid', sid);
    } catch {
      // ignore storage quota errors
    }
  } else {
    try {
      sid = sessionStorage.getItem('ws_sid') || '';
    } catch {
      sid = '';
    }
  }
  if (sid && !url.includes('ws_sid=')) {
    extra.set('ws_sid', sid);
  }

  const qs = extra.toString();
  if (qs) {
    url += (url.includes('?') ? '&' : '?') + qs;
  }
  return url;
}
