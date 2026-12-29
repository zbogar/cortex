/* Optional frontend runtime config for split hosting (Vercel / Cloudflare Pages -> Render).
 * Leave apiBaseUrl empty ("") when frontend and backend are served from the same origin.
 * On Vercel / Netlify / Cloudflare Pages, set e.g.:
 *   window.CORTEX_CONFIG = { apiBaseUrl: "https://cortex-backend.onrender.com" };
 */
window.CORTEX_CONFIG = {
  apiBaseUrl: ""
};
