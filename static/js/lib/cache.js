/** localStorage JSON 读写 */
export const readJsonCache = (key, fallback = null) => {
  try {
    const raw = localStorage.getItem(key);
    if (!raw) return fallback;
    return JSON.parse(raw);
  } catch (e) {
    return fallback;
  }
};

export const writeJsonCache = (key, value) => {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch (e) {}
};

export const buildGamesNavQuery = (nav) => {
  const params = new URLSearchParams();
  const platform = String((nav && nav.platform) || '').trim();
  const media = String((nav && nav.media) || '').trim();
  const sub = String((nav && nav.sub) || '').trim();
  if (platform) params.set('platform', platform);
  if (media) params.set('media', media);
  if (sub) params.set('sub', sub);
  return params.toString();
};
