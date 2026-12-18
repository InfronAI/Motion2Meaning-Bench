const content = document.getElementById('m2m-archive');
const archive = content ? JSON.parse(content.textContent) : null;
export const offline = Boolean(archive);
export const media = (path) => {
  if (!offline) return path;
  const key = archive.media[path];
  return key?.startsWith('m2m-content-') ? document.getElementById(key)?.textContent : key;
};
export async function load(url, options = {}) {
  if (offline) {
    const result = archive.json[decodeURIComponent(url.split('?')[0])];
    if (result === undefined) throw new Error('Missing data in archive');
    return result;
  }
  const r = await fetch(url, { cache: 'no-store', ...options });
  if (!r.ok) throw new Error(String(r.status));
  return r.json();
}
